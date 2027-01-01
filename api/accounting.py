from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

import psycopg
from fastapi import APIRouter, Header, HTTPException
from psycopg.rows import dict_row
from pydantic import BaseModel, ConfigDict, Field, model_validator

from api.main import _division_connection, current_user
from api.workflows import (
    OWNER_SENSITIVE_CLAIMS,
    VERIFIED_CLAIMS,
    _audit,
    _idempotency,
    _save_idempotency,
    _write_context,
)

router = APIRouter(prefix="/v1/{division}", tags=["native-accounting"])


class AccountingStrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class JournalLineInput(AccountingStrictModel):
    account_id: UUID
    debit: Decimal = Field(default=Decimal("0"), ge=0, max_digits=18, decimal_places=4)
    credit: Decimal = Field(default=Decimal("0"), ge=0, max_digits=18, decimal_places=4)
    description: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def exactly_one_side(self):
        if (self.debit > 0) == (self.credit > 0):
            raise ValueError("Each journal line must contain exactly one positive debit or credit")
        return self


class JournalCreate(AccountingStrictModel):
    journal_number: str = Field(min_length=1, max_length=80)
    entry_date: date
    period_id: UUID
    description: str | None = Field(default=None, max_length=2000)
    lines: list[JournalLineInput] = Field(min_length=2, max_length=500)


class OpeningBalanceCreate(AccountingStrictModel):
    journal_number: str = Field(min_length=1, max_length=80)
    period_id: UUID
    description: str = Field(min_length=1, max_length=2000)
    lines: list[JournalLineInput] = Field(min_length=2, max_length=500)


class JournalReverse(AccountingStrictModel):
    reversal_number: str = Field(min_length=1, max_length=80)
    reversal_date: date
    description: str = Field(min_length=1, max_length=2000)


class FiscalPeriodReopen(AccountingStrictModel):
    reason: str = Field(min_length=20, max_length=2000)


def _period(conn, division: str, period_id: UUID, lock: bool = False):
    suffix = " FOR UPDATE" if lock else ""
    row = conn.execute(
        """
        SELECT fp.id,fp.start_date,fp.end_date,fp.is_closed,fp.legal_entity_id
        FROM finance.fiscal_periods fp
        WHERE fp.division_id=(SELECT id FROM core.divisions WHERE code=%s)
          AND fp.id=%s
        """
        + suffix,
        (division, str(period_id)),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Fiscal period not found")
    return row


def _insert_journal(
    conn,
    division: str,
    subject: str,
    journal_number: str,
    entry_date: date,
    period_id: UUID,
    description: str | None,
    lines: list[JournalLineInput],
    idempotency_key: str,
    entry_kind: str = "general",
    reversal_of: UUID | None = None,
):
    period = _period(conn, division, period_id, lock=True)
    if period["is_closed"]:
        raise HTTPException(status_code=409, detail="Fiscal period is closed")
    if not period["start_date"] <= entry_date <= period["end_date"]:
        raise HTTPException(
            status_code=422, detail="Journal date is outside the selected fiscal period"
        )
    division_id = conn.execute(
        "SELECT id FROM core.divisions WHERE code=%s", (division,)
    ).fetchone()["id"]
    legal_entity_id = period["legal_entity_id"]
    journal = conn.execute(
        """
        INSERT INTO finance.journal_entries
          (division_id,legal_entity_id,journal_number,entry_date,period_id,description,
           status,idempotency_key,created_by_subject,entry_kind,reversal_of)
        VALUES (%s,%s,%s,%s,%s,%s,'draft',%s,%s,%s,%s)
        RETURNING id,journal_number,entry_date,status,entry_kind
        """,
        (
            division_id,
            legal_entity_id,
            journal_number,
            entry_date,
            period_id,
            description,
            idempotency_key,
            subject,
            entry_kind,
            reversal_of,
        ),
    ).fetchone()
    for line in lines:
        conn.execute(
            """
            INSERT INTO finance.journal_lines
              (journal_entry_id,division_id,legal_entity_id,account_id,debit,credit,description)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
            """,
            (
                journal["id"],
                division_id,
                legal_entity_id,
                line.account_id,
                line.debit,
                line.credit,
                line.description,
            ),
        )
    return journal


@router.post("/accounting/journals", status_code=201)
def create_journal(
    division: str,
    request: JournalCreate,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> dict[str, Any]:
    user, dsn, role = _write_context(division, claims, division)
    body = request.model_dump(mode="json")
    operation = "accounting:journal:create"
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            journal = _insert_journal(
                conn,
                division,
                user["subject"],
                request.journal_number,
                request.entry_date,
                request.period_id,
                request.description,
                request.lines,
                idempotency_key,
            )
            response = {"division": division, "journal": {**journal, "id": str(journal["id"])}}
            _audit(
                conn,
                division,
                user["user_id"],
                "accounting.journal.draft_created",
                "finance.journal_entries",
                str(journal["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.errors.UniqueViolation as exc:
        raise HTTPException(
            status_code=409, detail="Journal number, idempotency key or account line already exists"
        ) from exc
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=422, detail="Journal draft rejected by accounting constraints"
        ) from exc


@router.post("/accounting/opening-balances", status_code=201)
def create_opening_balance(
    division: str,
    request: OpeningBalanceCreate,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> dict[str, Any]:
    user, dsn, role = _write_context(division, claims, division)
    body = request.model_dump(mode="json")
    operation = "accounting:opening-balance:create"
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            period = _period(conn, division, request.period_id, lock=True)
            journal = _insert_journal(
                conn,
                division,
                user["subject"],
                request.journal_number,
                period["start_date"],
                request.period_id,
                request.description,
                request.lines,
                idempotency_key,
                entry_kind="opening_balance",
            )
            response = {
                "division": division,
                "opening_balance": {**journal, "id": str(journal["id"])},
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "accounting.opening_balance.draft_created",
                "finance.journal_entries",
                str(journal["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.errors.UniqueViolation as exc:
        raise HTTPException(
            status_code=409, detail="An opening balance already exists for this fiscal period"
        ) from exc
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=422, detail="Opening balance draft rejected by accounting constraints"
        ) from exc


@router.post("/accounting/journals/{journal_id}/post")
def post_journal(
    division: str,
    journal_id: UUID,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> dict[str, Any]:
    user, dsn, role = _write_context(division, claims, division)
    operation = "accounting:journal:post"
    body = {"journal_id": str(journal_id)}
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            row = conn.execute(
                """
                SELECT id,status,period_id,entry_date
                FROM finance.journal_entries
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s)
                  AND id=%s
                FOR UPDATE
                """,
                (division, journal_id),
            ).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Journal not found")
            if row["status"] != "draft":
                raise HTTPException(status_code=409, detail="Only draft journals can be posted")
            totals = conn.execute(
                """
                SELECT count(*) AS line_count,coalesce(sum(debit),0) AS debit,
                       coalesce(sum(credit),0) AS credit
                FROM finance.journal_lines
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s)
                  AND journal_entry_id=%s
                """,
                (division, journal_id),
            ).fetchone()
            if (
                totals["line_count"] < 2
                or totals["debit"] <= 0
                or totals["debit"] != totals["credit"]
            ):
                raise HTTPException(
                    status_code=422, detail="Journal must have at least two balanced lines"
                )
            period = _period(conn, division, row["period_id"], lock=True)
            if (
                period["is_closed"]
                or not period["start_date"] <= row["entry_date"] <= period["end_date"]
            ):
                raise HTTPException(
                    status_code=409, detail="Journal fiscal period is closed or invalid"
                )
            posted = conn.execute(
                """
                UPDATE finance.journal_entries
                SET status='posted',posted_at=now(),posted_by_subject=%s
                WHERE id=%s AND division_id=(SELECT id FROM core.divisions WHERE code=%s)
                RETURNING id,journal_number,status,posted_at
                """,
                (user["subject"], journal_id, division),
            ).fetchone()
            response = {"division": division, "journal": {**posted, "id": str(posted["id"])}}
            _audit(
                conn,
                division,
                user["user_id"],
                "accounting.journal.posted",
                "finance.journal_entries",
                str(journal_id),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=409, detail="Journal posting rejected by database constraints"
        ) from exc


@router.post("/accounting/journals/{journal_id}/reverse")
def reverse_journal(
    division: str,
    journal_id: UUID,
    request: JournalReverse,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> dict[str, Any]:
    user, dsn, role = _write_context(division, claims, division)
    operation = "accounting:journal:reverse"
    body = {"journal_id": str(journal_id), **request.model_dump(mode="json")}
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            source = conn.execute(
                """
                SELECT id,legal_entity_id,period_id,entry_date,status,entry_kind
                FROM finance.journal_entries
                WHERE id=%s AND division_id=(SELECT id FROM core.divisions WHERE code=%s)
                FOR UPDATE
                """,
                (journal_id, division),
            ).fetchone()
            if source is None:
                raise HTTPException(status_code=404, detail="Journal not found")
            if source["status"] != "posted":
                raise HTTPException(status_code=409, detail="Only posted journals can be reversed")
            # Journals owned by subledger documents and payments carry allocation
            # and reconciliation state; they are reversed through the finance
            # endpoints only.
            if source["entry_kind"] in ("subledger_document", "payment"):
                raise HTTPException(
                    status_code=409,
                    detail="Subledger-linked journals are reversed through the finance endpoint of their document or payment",
                )
            period = _period(conn, division, source["period_id"], lock=True)
            if period["is_closed"]:
                raise HTTPException(
                    status_code=409, detail="Cannot reverse a journal in a closed period"
                )
            if not period["start_date"] <= request.reversal_date <= period["end_date"]:
                raise HTTPException(
                    status_code=422, detail="Reversal date is outside the fiscal period"
                )
            source_lines = conn.execute(
                """
                SELECT account_id,debit,credit,description
                FROM finance.journal_lines
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s)
                  AND journal_entry_id=%s
                ORDER BY id
                """,
                (division, journal_id),
            ).fetchall()
            if len(source_lines) < 2:
                raise HTTPException(status_code=409, detail="Posted journal has incomplete lines")
            reversal = conn.execute(
                """
                INSERT INTO finance.journal_entries
                  (division_id,legal_entity_id,journal_number,entry_date,period_id,description,
                   status,idempotency_key,created_by_subject,entry_kind,reversal_of)
                VALUES ((SELECT id FROM core.divisions WHERE code=%s),%s,%s,%s,%s,%s,
                        'draft',%s,%s,'general',%s)
                RETURNING id,journal_number,entry_date,status
                """,
                (
                    division,
                    source["legal_entity_id"],
                    request.reversal_number,
                    request.reversal_date,
                    source["period_id"],
                    request.description,
                    idempotency_key,
                    user["subject"],
                    journal_id,
                ),
            ).fetchone()
            for line in source_lines:
                conn.execute(
                    """
                    INSERT INTO finance.journal_lines
                      (journal_entry_id,division_id,legal_entity_id,account_id,debit,credit,description)
                    VALUES (%s,(SELECT id FROM core.divisions WHERE code=%s),%s,%s,%s,%s,%s)
                    """,
                    (
                        reversal["id"],
                        division,
                        source["legal_entity_id"],
                        line["account_id"],
                        line["credit"],
                        line["debit"],
                        line["description"],
                    ),
                )
            conn.execute(
                """
                UPDATE finance.journal_entries
                SET status='reversed',reversed_by=%s
                WHERE id=%s AND division_id=(SELECT id FROM core.divisions WHERE code=%s)
                """,
                (reversal["id"], journal_id, division),
            )
            posted = conn.execute(
                """
                UPDATE finance.journal_entries
                SET status='posted',posted_at=now(),posted_by_subject=%s
                WHERE id=%s
                RETURNING id,journal_number,status,posted_at
                """,
                (user["subject"], reversal["id"]),
            ).fetchone()
            response = {
                "division": division,
                "original_journal_id": str(journal_id),
                "reversal": {**posted, "id": str(posted["id"])},
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "accounting.journal.reversed",
                "finance.journal_entries",
                str(journal_id),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.errors.UniqueViolation as exc:
        raise HTTPException(
            status_code=409,
            detail="Journal has already been reversed or reversal number is duplicated",
        ) from exc
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=409, detail="Journal reversal rejected by accounting constraints"
        ) from exc


class JournalVoid(AccountingStrictModel):
    reason: str = Field(min_length=5, max_length=2000)


@router.post("/accounting/journals/{journal_id}/void")
def void_journal(
    division: str,
    journal_id: UUID,
    request: JournalVoid,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> dict[str, Any]:
    """Void a draft journal so an abandoned draft no longer blocks a period close.

    Posted journals are immutable: they are corrected by a linked reversal, never
    voided. Journals owned by subledger records are voided through the finance
    endpoints.
    """
    user, dsn, role = _write_context(division, claims, division)
    operation = "accounting:journal:void"
    body = {"journal_id": str(journal_id), **request.model_dump(mode="json")}
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            row = conn.execute(
                """
                SELECT status,entry_kind,journal_number FROM finance.journal_entries
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s
                FOR UPDATE
                """,
                (division, journal_id),
            ).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Journal not found")
            if row["status"] != "draft":
                raise HTTPException(
                    status_code=409,
                    detail="Only draft journals can be voided; posted journals need a reversal",
                )
            if row["entry_kind"] in ("subledger_document", "payment"):
                raise HTTPException(
                    status_code=409,
                    detail="Subledger-linked journals are voided through the finance endpoint of their document or payment",
                )
            voided = conn.execute(
                """
                UPDATE finance.journal_entries SET status='voided'
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s AND status='draft'
                RETURNING id,journal_number,status
                """,
                (division, journal_id),
            ).fetchone()
            response = {"division": division, "journal": {**voided, "id": str(voided["id"])}}
            _audit(
                conn,
                division,
                user["user_id"],
                "accounting.journal.voided",
                "finance.journal_entries",
                str(journal_id),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=409, detail="Journal void rejected by database constraints"
        ) from exc


@router.post("/accounting/periods/{period_id}/close")
def close_fiscal_period(
    division: str,
    period_id: UUID,
    claims: dict[str, Any] = OWNER_SENSITIVE_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> dict[str, Any]:
    user = current_user(division, claims)
    if user["role"] != "owner":
        raise HTTPException(
            status_code=403, detail="Owner step-up is required to close a fiscal period"
        )
    dsn, role, _ = _division_connection(division)
    operation = "accounting:period:close"
    body = {"period_id": str(period_id)}
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            period = _period(conn, division, period_id, lock=True)
            if period["is_closed"]:
                raise HTTPException(status_code=409, detail="Fiscal period is already closed")
            drafts = conn.execute(
                """
                SELECT count(*) FROM finance.journal_entries
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s)
                  AND period_id=%s AND status='draft'
                """,
                (division, period_id),
            ).fetchone()["count"]
            totals = conn.execute(
                """
                SELECT coalesce(sum(jl.debit),0) AS debit,coalesce(sum(jl.credit),0) AS credit
                FROM finance.journal_entries je
                JOIN finance.journal_lines jl ON jl.division_id=je.division_id AND jl.journal_entry_id=je.id
                WHERE je.division_id=(SELECT id FROM core.divisions WHERE code=%s)
                  AND je.period_id=%s AND je.status IN ('posted','reversed')
                """,
                (division, period_id),
            ).fetchone()
            if drafts:
                raise HTTPException(
                    status_code=409, detail="Fiscal period has unposted journal drafts"
                )
            if totals["debit"] != totals["credit"]:
                raise HTTPException(
                    status_code=409, detail="Fiscal period trial balance is not balanced"
                )
            updated = conn.execute(
                """
                UPDATE finance.fiscal_periods
                SET is_closed=true,closed_at=now(),closed_by_subject=%s,close_reason='Owner-approved period close'
                WHERE id=%s AND division_id=(SELECT id FROM core.divisions WHERE code=%s)
                RETURNING id,period_code,is_closed,closed_at
                """,
                (user["subject"], period_id, division),
            ).fetchone()
            response = {"division": division, "period": {**updated, "id": str(updated["id"])}}
            _audit(
                conn,
                division,
                user["user_id"],
                "accounting.period.closed",
                "finance.fiscal_periods",
                str(period_id),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(status_code=409, detail="Fiscal period close rejected") from exc


@router.post("/accounting/periods/{period_id}/reopen")
def reopen_fiscal_period(
    division: str,
    period_id: UUID,
    request: FiscalPeriodReopen,
    claims: dict[str, Any] = OWNER_SENSITIVE_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> dict[str, Any]:
    user = current_user(division, claims)
    if user["role"] != "owner":
        raise HTTPException(
            status_code=403, detail="Owner step-up is required to reopen a fiscal period"
        )
    dsn, role, _ = _division_connection(division)
    operation = "accounting:period:reopen"
    body = {"period_id": str(period_id), **request.model_dump(mode="json")}
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            period = _period(conn, division, period_id, lock=True)
            if not period["is_closed"]:
                raise HTTPException(
                    status_code=409, detail="Only a closed fiscal period can be reopened"
                )
            updated = conn.execute(
                """
                UPDATE finance.fiscal_periods
                SET is_closed=false,closed_at=NULL,closed_by_subject=NULL,close_reason=NULL,
                    reopened_at=now(),reopened_by_subject=%s,reopen_reason=%s
                WHERE id=%s AND division_id=(SELECT id FROM core.divisions WHERE code=%s)
                RETURNING id,period_code,is_closed,reopened_at,reopen_reason
                """,
                (user["subject"], request.reason.strip(), period_id, division),
            ).fetchone()
            response = {"division": division, "period": {**updated, "id": str(updated["id"])}}
            _audit(
                conn,
                division,
                user["user_id"],
                "accounting.period.reopened",
                "finance.fiscal_periods",
                str(period_id),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(status_code=409, detail="Fiscal period reopen rejected") from exc


@router.get("/accounting/reconciliation")
def accounting_reconciliation(
    division: str,
    period_id: UUID | None = None,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
) -> dict[str, Any]:
    current_user(division, claims)
    dsn, role, _ = _division_connection(division)
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            if period_id:
                period = _period(conn, division, period_id)
                start_date, end_date = period["start_date"], period["end_date"]
            else:
                dates = conn.execute(
                    """
                    SELECT coalesce(min(entry_date),CURRENT_DATE) AS start_date,
                           coalesce(max(entry_date),CURRENT_DATE) AS end_date
                    FROM finance.journal_entries
                    WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s)
                      AND status IN ('posted','reversed')
                    """,
                    (division,),
                ).fetchone()
                start_date, end_date = dates["start_date"], dates["end_date"]
            totals = conn.execute(
                """
                SELECT coalesce(sum(jl.debit),0) AS debit,coalesce(sum(jl.credit),0) AS credit
                FROM finance.journal_entries je
                JOIN finance.journal_lines jl ON jl.division_id=je.division_id AND jl.journal_entry_id=je.id
                WHERE je.division_id=(SELECT id FROM core.divisions WHERE code=%s)
                  AND je.status IN ('posted','reversed') AND je.entry_date<=%s
                """,
                (division, end_date),
            ).fetchone()
            bs = conn.execute(
                """
                SELECT a.type,
                  coalesce(sum(CASE WHEN je.id IS NOT NULL THEN
                    CASE WHEN a.normal_side='debit' THEN jl.debit-jl.credit
                         ELSE jl.credit-jl.debit END ELSE 0 END),0) AS balance
                FROM finance.accounts a
                LEFT JOIN finance.journal_lines jl ON jl.division_id=a.division_id AND jl.account_id=a.id
                LEFT JOIN finance.journal_entries je ON je.id=jl.journal_entry_id
                  AND je.division_id=jl.division_id AND je.status IN ('posted','reversed') AND je.entry_date<=%s
                WHERE a.division_id=(SELECT id FROM core.divisions WHERE code=%s)
                  AND a.is_active AND a.type IN ('asset','liability','equity')
                GROUP BY a.type
                """,
                (end_date, division),
            ).fetchall()
            pl = conn.execute(
                """
                SELECT a.type,
                  coalesce(sum(CASE WHEN je.id IS NOT NULL THEN
                    CASE WHEN a.normal_side='credit' THEN jl.credit-jl.debit
                         ELSE jl.debit-jl.credit END ELSE 0 END),0) AS amount
                FROM finance.accounts a
                LEFT JOIN finance.journal_lines jl ON jl.division_id=a.division_id AND jl.account_id=a.id
                LEFT JOIN finance.journal_entries je ON je.id=jl.journal_entry_id
                  AND je.division_id=jl.division_id AND je.status IN ('posted','reversed')
                  AND je.entry_date BETWEEN %s AND %s
                WHERE a.division_id=(SELECT id FROM core.divisions WHERE code=%s)
                  AND a.is_active AND a.type IN ('revenue','expense')
                GROUP BY a.type
                """,
                (start_date, end_date, division),
            ).fetchall()
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=503, detail="Accounting reconciliation query failed"
        ) from exc
    balances = {row["type"]: row["balance"] for row in bs}
    pnl = {row["type"]: row["amount"] for row in pl}
    assets = balances.get("asset", Decimal("0"))
    liabilities = balances.get("liability", Decimal("0"))
    equity = balances.get("equity", Decimal("0"))
    net_income = pnl.get("revenue", Decimal("0")) - pnl.get("expense", Decimal("0"))
    return {
        "division": division,
        "period_start": start_date.isoformat(),
        "period_end": end_date.isoformat(),
        "trial_balance": {
            "debit": str(totals["debit"]),
            "credit": str(totals["credit"]),
            "balanced": totals["debit"] == totals["credit"],
        },
        "balance_sheet": {
            "assets": str(assets),
            "liabilities": str(liabilities),
            "equity": str(equity),
            "current_period_net_income": str(net_income),
            "balanced_including_current_period_result": assets == liabilities + equity + net_income,
        },
        "profit_loss": {
            "revenue": str(pnl.get("revenue", Decimal("0"))),
            "expense": str(pnl.get("expense", Decimal("0"))),
            "net_income": str(net_income),
        },
        "cash_flow": {
            "status": "NOT_CONFIGURED",
            "reason": "Owner-approved cash/bank COA classification is required",
        },
    }
