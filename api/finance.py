"""AP/AR subledger, payments, allocations and bank reconciliation (native finance).

Every financial record belongs to exactly one division and one legal entity. The
entity is derived server-side from the division and bound by composite foreign
keys and FORCED row-level security. No chart of accounts, tax rate, legal
identity or opening balance is ever created here: the division admin configures
account mappings and cash/bank accounts against the Owner-supplied chart of
accounts. Journals produced from subledger records stay drafts until an explicit
audited posting action.
"""

from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from uuid import UUID, uuid4

import psycopg
from fastapi import APIRouter, Header, HTTPException
from psycopg.rows import dict_row
from pydantic import BaseModel, ConfigDict, Field, model_validator

from api.accounting import JournalLineInput, _insert_journal, _period
from api.workflows import (
    VERIFIED_CLAIMS,
    _audit,
    _context,
    _idempotency,
    _save_idempotency,
    _write_context,
)

router = APIRouter(prefix="/v1/{division}", tags=["finance-subledger"])

CENT = Decimal("0.01")
MAPPING_KEYS = ("receivable_control", "payable_control", "input_tax", "output_tax")
DIRECTION_KEY = {"receipt": "receivable_control", "payment": "payable_control"}
MATCHED_SOURCES = ("purchase_order", "grn", "sales_order", "delivery_run")
PARTY_TABLES = {
    "supplier": ("alkes.suppliers", "legal_name"),
    "customer": ("alkes.customers", "legal_name"),
    "student": ("cadas.students", "full_name"),
}


def money(value: Decimal) -> Decimal:
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


class FinanceModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MappingUpdate(FinanceModel):
    mapping_key: str = Field(pattern=r"^(receivable_control|payable_control|input_tax|output_tax)$")
    account_id: UUID


class BankAccountCreate(FinanceModel):
    bank_account_code: str = Field(min_length=1, max_length=40)
    bank_name: str = Field(min_length=1, max_length=200)
    # Masked form only; the full account number is never stored by this API.
    account_number_masked: str = Field(min_length=4, max_length=40)
    currency_code: str = Field(default="IDR", pattern=r"^[A-Z]{3}$")
    gl_account_id: UUID


class DocumentLineInput(FinanceModel):
    line_no: int = Field(ge=1, le=200)
    description: str = Field(min_length=1, max_length=500)
    quantity: Decimal = Field(gt=0, max_digits=18, decimal_places=4)
    unit_price: Decimal = Field(ge=0, max_digits=18, decimal_places=4)
    tax_amount: Decimal = Field(default=Decimal("0"), ge=0, max_digits=18, decimal_places=2)
    source_line_id: UUID | None = None
    account_id: UUID


class DocumentCreate(FinanceModel):
    document_number: str = Field(min_length=1, max_length=40)
    direction: str = Field(pattern=r"^(payable|receivable)$")
    kind: str = Field(pattern=r"^(invoice|credit_note)$")
    party_kind: str = Field(pattern=r"^(supplier|customer|student)$")
    party_id: UUID
    source_type: str = Field(
        pattern=r"^(purchase_order|grn|sales_order|delivery_run|enrollment|manual)$"
    )
    source_id: UUID | None = None
    issue_date: date
    due_date: date
    currency_code: str = Field(default="IDR", pattern=r"^[A-Z]{3}$")
    notes: str | None = Field(default=None, max_length=2000)
    lines: list[DocumentLineInput] = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def consistent(self):
        if (self.source_type == "manual") != (self.source_id is None):
            raise ValueError("source_id is required unless source_type is manual")
        if self.due_date < self.issue_date:
            raise ValueError("due_date cannot precede issue_date")
        if self.direction == "payable" and self.party_kind == "student":
            raise ValueError("Payable documents cannot be issued to students")
        numbers = [line.line_no for line in self.lines]
        if len(numbers) != len(set(numbers)):
            raise ValueError("line_no must be unique within a document")
        if self.source_type in MATCHED_SOURCES and any(
            line.source_line_id is None for line in self.lines
        ):
            raise ValueError("Every line needs source_line_id for a matched source document")
        return self


class DocumentLinesReplace(FinanceModel):
    lines: list[DocumentLineInput] = Field(min_length=1, max_length=200)


class DocumentIssue(FinanceModel):
    period_id: UUID


class ReversalRequest(FinanceModel):
    reversal_number: str = Field(min_length=1, max_length=80)
    reversal_date: date
    description: str = Field(min_length=1, max_length=2000)


class PaymentCreate(FinanceModel):
    payment_number: str = Field(min_length=1, max_length=40)
    direction: str = Field(pattern=r"^(receipt|payment)$")
    party_kind: str = Field(pattern=r"^(supplier|customer|student)$")
    party_id: UUID
    payment_date: date
    amount: Decimal = Field(gt=0, max_digits=18, decimal_places=2)
    method: str = Field(pattern=r"^(bank_transfer|cash|cheque|other)$")
    bank_account_id: UUID
    reference_number: str | None = Field(default=None, max_length=120)
    period_id: UUID
    notes: str | None = Field(default=None, max_length=2000)


class AllocationCreate(FinanceModel):
    payment_id: UUID
    document_id: UUID
    amount: Decimal = Field(gt=0, max_digits=18, decimal_places=2)


class StatementLineCreate(FinanceModel):
    bank_account_id: UUID
    statement_date: date
    amount: Decimal = Field(max_digits=18, decimal_places=2)
    reference_number: str = Field(min_length=1, max_length=120)
    memo: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def non_zero(self):
        if self.amount == 0:
            raise ValueError("Statement line amount cannot be zero")
        return self


class ReconcileMatch(FinanceModel):
    statement_line_id: UUID
    payment_id: UUID


class ReconcileUnmatch(FinanceModel):
    statement_line_id: UUID


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _mappings(conn, division: str, keys: tuple[str, ...]) -> dict[str, UUID]:
    rows = conn.execute(
        """
        SELECT mapping_key,account_id FROM finance.accounting_mappings
        WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND mapping_key=ANY(%s)
        """,
        (division, list(keys)),
    ).fetchall()
    found = {row["mapping_key"]: row["account_id"] for row in rows}
    missing = [key for key in keys if key not in found]
    if missing:
        raise HTTPException(
            status_code=409,
            detail=(
                "NOT_CONFIGURED: account mapping "
                + ", ".join(missing)
                + " must be configured by the division admin against the Owner-approved chart of accounts"
            ),
        )
    return found


def _party_name(conn, division: str, party_kind: str, party_id: UUID) -> str:
    table, name = PARTY_TABLES[party_kind]
    home = "cadas" if party_kind == "student" else "supplier_alkes"
    if division != home:
        raise HTTPException(
            status_code=422, detail=f"{party_kind} parties belong to another division"
        )
    row = conn.execute(
        f"SELECT {name} AS name FROM {table} "
        "WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s AND is_active",
        (division, str(party_id)),
    ).fetchone()
    if row is None:
        raise HTTPException(
            status_code=422, detail=f"{party_kind} not found or inactive in this division"
        )
    return row["name"]


def _source_rules(conn, division: str, request: DocumentCreate) -> dict[str, Any]:
    """Validate the operational source and return the party that must be billed."""
    source_id = request.source_id
    if request.source_type == "manual":
        return {"party_id": None, "agreed_price": None}
    if request.source_type in ("purchase_order", "grn"):
        join = (
            "JOIN alkes.purchase_orders po ON po.division_id=src.division_id AND po.id=src.purchase_order_id"
            if request.source_type == "grn"
            else "JOIN alkes.purchase_orders po ON po.division_id=src.division_id AND po.id=src.id"
        )
        table = "alkes.grn_staging" if request.source_type == "grn" else "alkes.purchase_orders"
        allowed = "('submitted')" if request.source_type == "grn" else "('draft','submitted')"
        row = conn.execute(
            f"""
            SELECT po.supplier_id AS party_id FROM {table} src {join}
            WHERE src.division_id=(SELECT id FROM core.divisions WHERE code=%s) AND src.id=%s
              AND src.status IN {allowed}
            """,
            (division, str(source_id)),
        ).fetchone()
        if row is None:
            raise HTTPException(
                status_code=422,
                detail="Purchase order or GRN source is not in an invoiceable state",
            )
        return {"party_id": row["party_id"], "agreed_price": None}
    if request.source_type in ("sales_order", "delivery_run"):
        if request.source_type == "sales_order":
            row = conn.execute(
                """
                SELECT customer_id AS party_id FROM alkes.sales_orders
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s
                  AND status IN ('confirmed','dispatched','delivered')
                """,
                (division, str(source_id)),
            ).fetchone()
            if row is None:
                raise HTTPException(
                    status_code=422, detail="Sales order source is not in an invoiceable state"
                )
            return {"party_id": row["party_id"], "agreed_price": None}
        row = conn.execute(
            """
            SELECT count(DISTINCT so.id) AS order_count,
                   bool_and(so.customer_id IS NOT NULL) AS all_known,
                   min(so.customer_id::text) AS first_customer,
                   max(so.customer_id::text) AS last_customer
            FROM alkes.delivery_runs dr
            JOIN alkes.delivery_run_orders dro
              ON dro.division_id=dr.division_id AND dro.delivery_run_id=dr.id
            JOIN alkes.sales_orders so ON so.division_id=dro.division_id AND so.id=dro.sales_order_id
            WHERE dr.division_id=(SELECT id FROM core.divisions WHERE code=%s) AND dr.id=%s
              AND dr.status='completed'
            """,
            (division, str(source_id)),
        ).fetchone()
        if row is None or not row["order_count"]:
            raise HTTPException(
                status_code=422, detail="Delivery run source must be completed before invoicing"
            )
        same_customer = row["all_known"] and row["first_customer"] == row["last_customer"]
        return {
            "party_id": row["first_customer"] if same_customer else None,
            "agreed_price": None,
        }
    row = conn.execute(
        """
        SELECT student_id AS party_id, agreed_price FROM cadas.student_enrollments
        WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s
          AND status IN ('active','completed','paused')
        """,
        (division, str(source_id)),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=422, detail="Enrollment source is not in a billable state")
    return {"party_id": row["party_id"], "agreed_price": row["agreed_price"]}


def _ceiling(conn, division: str, request: DocumentCreate, line: DocumentLineInput) -> dict | None:
    """Open quantity and agreed unit price a line may be billed against."""
    source_id = str(request.source_id)
    line_id = str(line.source_line_id)
    division_scope = "(SELECT id FROM core.divisions WHERE code=%s)"
    if request.source_type in ("purchase_order", "grn"):
        row = conn.execute(
            f"""
            SELECT LEAST(pol.ordered_qty, coalesce((
                       SELECT sum(gl.received_qty) FROM alkes.grn_staging_lines gl
                       JOIN alkes.grn_staging gs ON gs.division_id=gl.division_id
                         AND gs.id=gl.grn_staging_id
                       WHERE gl.division_id=pol.division_id
                         AND gl.purchase_order_line_id=pol.id AND gs.status<>'cancelled'),0)
                   ) AS open_qty,
                   pol.unit_price
            FROM alkes.purchase_order_lines pol
            JOIN alkes.purchase_orders po ON po.division_id=pol.division_id AND po.id=pol.purchase_order_id
            WHERE pol.division_id={division_scope} AND pol.id=%s
            """,
            (division, line_id),
        ).fetchone()
    elif request.source_type in ("sales_order", "delivery_run"):
        link = (
            "AND sol.sales_order_id=%s"
            if request.source_type == "sales_order"
            else """
              AND EXISTS (SELECT 1 FROM alkes.delivery_run_orders dro
                          JOIN alkes.delivery_runs dr ON dr.division_id=dro.division_id
                            AND dr.id=dro.delivery_run_id
                          WHERE dro.division_id=sol.division_id AND dro.sales_order_id=sol.sales_order_id
                            AND dr.id=%s)"""
        )
        row = conn.execute(
            f"""
            SELECT sol.ordered_qty AS open_qty, sol.unit_price
            FROM alkes.sales_order_lines sol
            WHERE sol.division_id={division_scope} AND sol.id=%s {link}
            """,
            (division, line_id, source_id),
        ).fetchone()
    else:
        return None
    if row is None:
        raise HTTPException(
            status_code=422, detail="source_line_id does not belong to the source document"
        )
    return {"open_qty": row["open_qty"], "unit_price": row["unit_price"]}


def _already_billed(
    conn, division: str, request: DocumentCreate, line: DocumentLineInput, exclude: UUID | None
) -> Decimal:
    """Quantity of the same source line already on other non-cancelled documents."""
    if line.source_line_id is None or request.source_type == "manual":
        return Decimal("0")
    row = conn.execute(
        """
        SELECT coalesce(sum(sl.quantity),0) AS billed
        FROM finance.subledger_lines sl
        JOIN finance.subledger_documents d
          ON d.division_id=sl.division_id AND d.legal_entity_id=sl.legal_entity_id AND d.id=sl.document_id
        WHERE d.division_id=(SELECT id FROM core.divisions WHERE code=%s)
          AND d.direction=%s AND d.source_type=%s AND d.source_id=%s
          AND sl.source_line_id=%s AND d.status<>'cancelled' AND d.id IS DISTINCT FROM %s
        """,
        (
            division,
            request.direction,
            request.source_type,
            request.source_id,
            line.source_line_id,
            exclude,
        ),
    ).fetchone()
    return row["billed"]


def _validated_lines(
    conn, division: str, request: DocumentCreate, exclude: UUID | None
) -> list[dict[str, Any]]:
    rules = _source_rules(conn, division, request)
    if rules["party_id"] is not None and str(rules["party_id"]) != str(request.party_id):
        raise HTTPException(
            status_code=422, detail="Document party must match the party of its operational source"
        )
    values = []
    for line in request.lines:
        amount = money(line.quantity * line.unit_price)
        if amount <= 0:
            raise HTTPException(status_code=422, detail="Document line amount must be positive")
        if line.source_line_id is not None or request.source_type == "enrollment":
            limit = _ceiling(conn, division, request, line)
            if limit is not None:
                open_qty = limit["open_qty"] - _already_billed(
                    conn, division, request, line, exclude
                )
                if line.quantity > open_qty:
                    raise HTTPException(
                        status_code=422,
                        detail="Line quantity exceeds the open quantity of its source line",
                    )
                if limit["unit_price"] is not None and line.unit_price > limit["unit_price"]:
                    raise HTTPException(
                        status_code=422,
                        detail="Line price exceeds the agreed price of its source line",
                    )
            if rules["agreed_price"] is not None and line.unit_price > rules["agreed_price"]:
                raise HTTPException(
                    status_code=422, detail="Line price exceeds the enrollment agreed price"
                )
        values.append(
            {
                "line_no": line.line_no,
                "description": line.description,
                "quantity": line.quantity,
                "unit_price": line.unit_price,
                "line_amount": amount,
                "tax_amount": money(line.tax_amount),
                "source_line_id": line.source_line_id,
                "account_id": line.account_id,
            }
        )
    return values


def _write_lines(conn, division: str, document_id: UUID, lines: list[dict[str, Any]]):
    for values in lines:
        conn.execute(
            """
            INSERT INTO finance.subledger_lines
              (division_id,legal_entity_id,document_id,line_no,description,quantity,unit_price,
               line_amount,tax_amount,source_line_id,account_id)
            SELECT (SELECT id FROM core.divisions WHERE code=%s),
                   (SELECT id FROM core.legal_entities WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND is_active),
                   %s,%s,%s,%s,%s,%s,%s,%s,%s
            """,
            (
                division,
                division,
                str(document_id),
                values["line_no"],
                values["description"],
                values["quantity"],
                values["unit_price"],
                values["line_amount"],
                values["tax_amount"],
                values["source_line_id"],
                values["account_id"],
            ),
        )


def _document(conn, division: str, document_id: UUID, lock: bool = False) -> dict[str, Any]:
    row = conn.execute(
        """
        SELECT d.*,
               coalesce((SELECT sum(amount) FROM finance.payment_allocations a
                         WHERE a.division_id=d.division_id AND a.document_id=d.id),0) AS allocated,
               d.total_amount - coalesce((SELECT sum(amount) FROM finance.payment_allocations a
                         WHERE a.division_id=d.division_id AND a.document_id=d.id),0) AS open_amount,
               j.status AS journal_status
        FROM finance.subledger_documents d
        LEFT JOIN finance.journal_entries j ON j.division_id=d.division_id AND j.id=d.journal_entry_id
        WHERE d.division_id=(SELECT id FROM core.divisions WHERE code=%s) AND d.id=%s
        """
        + (" FOR UPDATE OF d" if lock else ""),
        (division, str(document_id)),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Subledger document not found")
    return row


def _payment(conn, division: str, payment_id: UUID, lock: bool = False) -> dict[str, Any]:
    row = conn.execute(
        """
        SELECT p.*, j.status AS journal_status,
               coalesce((SELECT sum(amount) FROM finance.payment_allocations a
                         WHERE a.division_id=p.division_id AND a.payment_id=p.id),0) AS allocated
        FROM finance.payments p
        JOIN finance.journal_entries j ON j.division_id=p.division_id AND j.id=p.journal_entry_id
        WHERE p.division_id=(SELECT id FROM core.divisions WHERE code=%s) AND p.id=%s
        """
        + (" FOR UPDATE OF p" if lock else ""),
        (division, str(payment_id)),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Payment not found")
    return row


def _statement_line(conn, division: str, line_id: UUID, lock: bool = False) -> dict[str, Any]:
    row = conn.execute(
        """
        SELECT * FROM finance.bank_statement_lines
        WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s
        """
        + (" FOR UPDATE" if lock else ""),
        (division, str(line_id)),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Bank statement line not found")
    return row


def _bank_account(conn, division: str, bank_account_id: UUID) -> dict[str, Any]:
    row = conn.execute(
        """
        SELECT * FROM finance.bank_accounts
        WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s AND is_active
        """,
        (division, str(bank_account_id)),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Cash/bank account not found or inactive")
    return row


def _plain(value):
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value) if isinstance(value, Decimal) else value


def _json(row: dict[str, Any], keys: tuple[str, ...]) -> dict[str, Any]:
    return {
        key: (str(row[key]) if isinstance(row[key], UUID) else _plain(row[key]))
        for key in keys
        if key in row
    }


DOCUMENT_KEYS = (
    "id",
    "document_number",
    "direction",
    "kind",
    "party_kind",
    "party_id",
    "party_name",
    "source_type",
    "source_id",
    "issue_date",
    "due_date",
    "currency_code",
    "subtotal_amount",
    "tax_amount",
    "total_amount",
    "status",
    "journal_entry_id",
    "allocated",
    "open_amount",
    "journal_status",
    "created_at",
)
PAYMENT_KEYS = (
    "id",
    "payment_number",
    "direction",
    "party_kind",
    "party_id",
    "party_name",
    "payment_date",
    "amount",
    "method",
    "bank_account_id",
    "reference_number",
    "period_id",
    "journal_entry_id",
    "status",
    "allocated",
    "journal_status",
    "reconciled_at",
    "created_at",
)
STATEMENT_KEYS = (
    "id",
    "bank_account_id",
    "statement_date",
    "amount",
    "reference_number",
    "memo",
    "reconciled_payment_id",
    "reconciled_at",
    "created_at",
)


def _issue_journal(
    conn,
    division: str,
    subject: str,
    document: dict[str, Any],
    lines: list[dict[str, Any]],
    period_id: UUID,
    idempotency_key: str,
):
    control_key = (
        "receivable_control" if document["direction"] == "receivable" else "payable_control"
    )
    tax_key = "output_tax" if document["direction"] == "receivable" else "input_tax"
    tax_total = sum((line["tax_amount"] for line in lines), Decimal("0"))
    mappings = _mappings(
        conn, division, (control_key, tax_key) if tax_total > 0 else (control_key,)
    )
    control = mappings[control_key]
    tax_account = mappings.get(tax_key)
    reserved = {control} | ({tax_account} if tax_account else set())
    debit_control = (document["direction"] == "receivable") == (document["kind"] == "invoice")

    sides: dict[UUID, Decimal] = {}
    for line in lines:
        if line["account_id"] in reserved:
            raise HTTPException(
                status_code=422,
                detail="Document lines cannot post to the control or tax account",
            )
        sides[line["account_id"]] = (
            sides.get(line["account_id"], Decimal("0")) + line["line_amount"]
        )
    if tax_account is not None and tax_total > 0:
        sides[tax_account] = sides.get(tax_account, Decimal("0")) + tax_total

    journal_lines = [
        JournalLineInput(account_id=control, debit=document["total_amount"], credit=Decimal("0"))
        if debit_control
        else JournalLineInput(
            account_id=control, debit=Decimal("0"), credit=document["total_amount"]
        )
    ]
    for account_id, amount in sides.items():
        journal_lines.append(
            JournalLineInput(account_id=account_id, debit=Decimal("0"), credit=amount)
            if debit_control
            else JournalLineInput(account_id=account_id, debit=amount, credit=Decimal("0"))
        )
    journal = _insert_journal(
        conn,
        division,
        subject,
        f"SL-{document['document_number']}-GL-{uuid4().hex[:8]}"[:80],
        document["issue_date"],
        period_id,
        f"Subledger {document['kind']} {document['document_number']}",
        journal_lines,
        idempotency_key,
        entry_kind="subledger_document",
    )
    return journal


def _reverse_linked_journal(
    conn,
    division: str,
    subject: str,
    journal_id: UUID,
    request: ReversalRequest,
    idempotency_key: str,
    entry_kind: str,
) -> dict[str, Any]:
    """Reverse the posted journal linked to a subledger record."""
    source = conn.execute(
        """
        SELECT legal_entity_id,period_id,status FROM finance.journal_entries
        WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s FOR UPDATE
        """,
        (division, str(journal_id)),
    ).fetchone()
    if source is None:
        raise HTTPException(status_code=404, detail="Journal not found")
    if source["status"] != "posted":
        raise HTTPException(status_code=409, detail="Only a posted journal can be reversed")
    period = _period(conn, division, source["period_id"], lock=True)
    if period["is_closed"]:
        raise HTTPException(status_code=409, detail="Cannot reverse a journal in a closed period")
    if not period["start_date"] <= request.reversal_date <= period["end_date"]:
        raise HTTPException(status_code=422, detail="Reversal date is outside the fiscal period")
    lines = conn.execute(
        "SELECT account_id,debit,credit,description FROM finance.journal_lines "
        "WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND journal_entry_id=%s ORDER BY id",
        (division, str(journal_id)),
    ).fetchall()
    if len(lines) < 2:
        raise HTTPException(status_code=409, detail="Posted journal has incomplete lines")
    conn.execute("SELECT set_config('lumivara.subledger_flow','on',true)")
    reversal = conn.execute(
        """
        INSERT INTO finance.journal_entries
          (division_id,legal_entity_id,journal_number,entry_date,period_id,description,status,
           idempotency_key,created_by_subject,entry_kind,reversal_of)
        VALUES ((SELECT id FROM core.divisions WHERE code=%s),%s,%s,%s,%s,%s,'draft',%s,%s,%s,%s)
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
            subject,
            entry_kind,
            journal_id,
        ),
    ).fetchone()
    for line in lines:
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
        "UPDATE finance.journal_entries SET status='reversed',reversed_by=%s "
        "WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s",
        (reversal["id"], division, str(journal_id)),
    )
    posted = conn.execute(
        """
        UPDATE finance.journal_entries
        SET status='posted',posted_at=now(),posted_by_subject=%s
        WHERE id=%s AND status='draft'
        RETURNING id,journal_number,status,posted_at
        """,
        (subject, reversal["id"]),
    ).fetchone()
    return {**posted, "id": str(posted["id"])}


def _void_linked_journal(conn, division: str, journal_id: UUID):
    conn.execute("SELECT set_config('lumivara.subledger_flow','on',true)")
    row = conn.execute(
        """
        UPDATE finance.journal_entries SET status='voided'
        WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s AND status='draft'
        RETURNING id
        """,
        (division, str(journal_id)),
    ).fetchone()
    if row is None:
        raise HTTPException(
            status_code=409,
            detail="Only a draft journal can be voided; reverse a posted journal instead",
        )


def _rejected(exc: psycopg.Error) -> HTTPException:
    if isinstance(exc, psycopg.errors.CheckViolation):
        message = str(exc.diag.message_primary)
        if "same legal entity" in message:
            return HTTPException(
                status_code=422,
                detail="Record references an account of another division or legal entity",
            )
        return HTTPException(status_code=409, detail="Rejected by finance controls: " + message)
    if isinstance(exc, psycopg.errors.UniqueViolation):
        return HTTPException(
            status_code=409, detail="Number, idempotency key or reference already exists"
        )
    if isinstance(exc, psycopg.errors.ForeignKeyViolation):
        return HTTPException(
            status_code=422,
            detail="Record references an account or entity outside this legal entity",
        )
    return HTTPException(
        status_code=409, detail="Finance operation rejected by database constraints"
    )


# ---------------------------------------------------------------------------
# Account mappings and cash/bank accounts
# ---------------------------------------------------------------------------


@router.put("/finance/mappings")
def upsert_mapping(
    division: str,
    request: MappingUpdate,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, division)
    operation = "finance:mapping:upsert"
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(
                conn, division, idempotency_key, operation, request.model_dump(mode="json")
            )
            if isinstance(digest, dict):
                return digest
            row = conn.execute(
                """
                INSERT INTO finance.accounting_mappings
                  (division_id,legal_entity_id,mapping_key,account_id,updated_by_subject)
                VALUES ((SELECT id FROM core.divisions WHERE code=%s),
                        (SELECT id FROM core.legal_entities WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND is_active),
                        %s,%s,%s)
                ON CONFLICT (division_id,mapping_key) DO UPDATE
                  SET account_id=EXCLUDED.account_id,updated_by_subject=EXCLUDED.updated_by_subject,
                      updated_at=now()
                RETURNING mapping_key,account_id,updated_at
                """,
                (division, division, request.mapping_key, str(request.account_id), user["subject"]),
            ).fetchone()
            response = {
                "division": division,
                "mapping": {
                    "mapping_key": row["mapping_key"],
                    "account_id": str(row["account_id"]),
                    "updated_at": row["updated_at"].isoformat(),
                },
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "finance.mapping.updated",
                "finance.accounting_mappings",
                request.mapping_key,
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise _rejected(exc) from exc


@router.get("/finance/mappings")
def list_mappings(division: str, claims: dict[str, Any] = VERIFIED_CLAIMS):
    _, dsn, role = _context(division, claims, division)
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            rows = conn.execute(
                """
                SELECT m.mapping_key,m.account_id,a.code AS account_code,a.type,a.normal_side,m.updated_at
                FROM finance.accounting_mappings m
                JOIN finance.accounts a ON a.division_id=m.division_id AND a.id=m.account_id
                WHERE m.division_id=(SELECT id FROM core.divisions WHERE code=%s) ORDER BY m.mapping_key
                """,
                (division,),
            ).fetchall()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Account mapping lookup failed") from exc
    return {
        "division": division,
        "configured": [row["mapping_key"] for row in rows],
        "missing": [key for key in MAPPING_KEYS if key not in {row["mapping_key"] for row in rows}],
        "items": [
            {
                "mapping_key": row["mapping_key"],
                "account_id": str(row["account_id"]),
                "account_code": row["account_code"],
                "account_type": row["type"],
                "normal_side": row["normal_side"],
                "updated_at": row["updated_at"].isoformat(),
            }
            for row in rows
        ],
    }


@router.post("/finance/bank-accounts", status_code=201)
def create_bank_account(
    division: str,
    request: BankAccountCreate,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, division)
    operation = "finance:bank-account:create"
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(
                conn, division, idempotency_key, operation, request.model_dump(mode="json")
            )
            if isinstance(digest, dict):
                return digest
            row = conn.execute(
                """
                INSERT INTO finance.bank_accounts
                  (division_id,legal_entity_id,bank_account_code,bank_name,account_number_masked,
                   currency_code,gl_account_id)
                VALUES ((SELECT id FROM core.divisions WHERE code=%s),
                        (SELECT id FROM core.legal_entities WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND is_active),
                        %s,%s,%s,%s,%s)
                RETURNING id,bank_account_code,bank_name,account_number_masked,currency_code,gl_account_id,is_active
                """,
                (
                    division,
                    division,
                    request.bank_account_code,
                    request.bank_name,
                    request.account_number_masked,
                    request.currency_code,
                    str(request.gl_account_id),
                ),
            ).fetchone()
            response = {"division": division, "bank_account": _json(row, tuple(row.keys()))}
            _audit(
                conn,
                division,
                user["user_id"],
                "finance.bank_account.created",
                "finance.bank_accounts",
                str(row["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise _rejected(exc) from exc


@router.get("/finance/bank-accounts")
def list_bank_accounts(division: str, claims: dict[str, Any] = VERIFIED_CLAIMS):
    _, dsn, role = _context(division, claims, division)
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            rows = conn.execute(
                """
                SELECT b.id,b.bank_account_code,b.bank_name,b.account_number_masked,b.currency_code,
                       b.gl_account_id,b.is_active,a.code AS gl_account_code
                FROM finance.bank_accounts b
                JOIN finance.accounts a ON a.division_id=b.division_id AND a.id=b.gl_account_id
                WHERE b.division_id=(SELECT id FROM core.divisions WHERE code=%s) ORDER BY b.bank_account_code
                """,
                (division,),
            ).fetchall()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Cash/bank account lookup failed") from exc
    return {
        "division": division,
        "items": [
            {key: (str(value) if isinstance(value, UUID) else value) for key, value in row.items()}
            for row in rows
        ],
    }


# ---------------------------------------------------------------------------
# Subledger documents (supplier invoices/bills, customer invoices, credit notes,
# CADAS tuition invoices)
# ---------------------------------------------------------------------------


@router.post("/finance/documents", status_code=201)
def create_document(
    division: str,
    request: DocumentCreate,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, division)
    operation = "finance:document:create"
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(
                conn, division, idempotency_key, operation, request.model_dump(mode="json")
            )
            if isinstance(digest, dict):
                return digest
            party_name = _party_name(conn, division, request.party_kind, request.party_id)
            lines = _validated_lines(conn, division, request, None)
            subtotal = sum((line["line_amount"] for line in lines), Decimal("0"))
            tax_total = sum((line["tax_amount"] for line in lines), Decimal("0"))
            row = conn.execute(
                """
                INSERT INTO finance.subledger_documents
                  (division_id,legal_entity_id,document_number,direction,kind,party_kind,party_id,
                   party_name,source_type,source_id,issue_date,due_date,currency_code,subtotal_amount,
                   tax_amount,total_amount,status,idempotency_key,notes,created_by_subject)
                VALUES ((SELECT id FROM core.divisions WHERE code=%s),
                        (SELECT id FROM core.legal_entities WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND is_active),
                        %s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'draft',%s,%s,%s)
                RETURNING id
                """,
                (
                    division,
                    division,
                    request.document_number,
                    request.direction,
                    request.kind,
                    request.party_kind,
                    str(request.party_id),
                    party_name,
                    request.source_type,
                    str(request.source_id) if request.source_id else None,
                    request.issue_date,
                    request.due_date,
                    request.currency_code,
                    subtotal,
                    tax_total,
                    subtotal + tax_total,
                    idempotency_key,
                    request.notes,
                    user["subject"],
                ),
            ).fetchone()
            _write_lines(conn, division, row["id"], lines)
            document = _document(conn, division, row["id"])
            response = {"division": division, "document": _json(document, DOCUMENT_KEYS)}
            _audit(
                conn,
                division,
                user["user_id"],
                "finance.document.draft_created",
                "finance.subledger_documents",
                str(row["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise _rejected(exc) from exc


@router.put("/finance/documents/{document_id}/lines")
def replace_document_lines(
    division: str,
    document_id: UUID,
    request: DocumentLinesReplace,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, division)
    operation = "finance:document:lines"
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            document = _document(conn, division, document_id, lock=True)
            digest = _idempotency(
                conn,
                division,
                idempotency_key,
                operation,
                {"document_id": str(document_id), **request.model_dump(mode="json")},
            )
            if isinstance(digest, dict):
                return digest
            if document["status"] != "draft":
                raise HTTPException(status_code=409, detail="Only draft documents can be edited")
            numbers = [line.line_no for line in request.lines]
            if len(numbers) != len(set(numbers)):
                raise HTTPException(
                    status_code=422, detail="line_no must be unique within a document"
                )
            draft = DocumentCreate(
                document_number=document["document_number"],
                direction=document["direction"],
                kind=document["kind"],
                party_kind=document["party_kind"],
                party_id=document["party_id"],
                source_type=document["source_type"],
                source_id=document["source_id"],
                issue_date=document["issue_date"],
                due_date=document["due_date"],
                lines=request.lines,
            )
            lines = _validated_lines(conn, division, draft, document_id)
            subtotal = sum((line["line_amount"] for line in lines), Decimal("0"))
            tax_total = sum((line["tax_amount"] for line in lines), Decimal("0"))
            # Draft lines may be replaced; the immutability trigger only allows
            # this while the parent document is a draft.
            conn.execute(
                "DELETE FROM finance.subledger_lines WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND document_id=%s",
                (division, str(document_id)),
            )
            conn.execute(
                "UPDATE finance.subledger_documents SET subtotal_amount=%s,tax_amount=%s,total_amount=%s "
                "WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s AND status='draft'",
                (subtotal, tax_total, subtotal + tax_total, division, str(document_id)),
            )
            _write_lines(conn, division, document_id, lines)
            response = {
                "division": division,
                "document": _json(_document(conn, division, document_id), DOCUMENT_KEYS),
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "finance.document.lines_replaced",
                "finance.subledger_documents",
                str(document_id),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise _rejected(exc) from exc


@router.post("/finance/documents/{document_id}/issue")
def issue_document(
    division: str,
    document_id: UUID,
    request: DocumentIssue,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, division)
    operation = "finance:document:issue"
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(
                conn,
                division,
                idempotency_key,
                operation,
                {"document_id": str(document_id), **request.model_dump(mode="json")},
            )
            if isinstance(digest, dict):
                return digest
            document = _document(conn, division, document_id, lock=True)
            if document["status"] != "draft":
                raise HTTPException(status_code=409, detail="Only draft documents can be issued")
            period = _period(conn, division, request.period_id, lock=True)
            if not period["start_date"] <= document["issue_date"] <= period["end_date"]:
                raise HTTPException(
                    status_code=422, detail="Document date is outside the selected fiscal period"
                )
            lines = conn.execute(
                "SELECT line_no,description,quantity,unit_price,line_amount,tax_amount,source_line_id,account_id "
                "FROM finance.subledger_lines WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) "
                "AND document_id=%s ORDER BY line_no",
                (division, str(document_id)),
            ).fetchall()
            journal = _issue_journal(
                conn,
                division,
                user["subject"],
                document,
                lines,
                request.period_id,
                f"subledger:document:{document_id}:{uuid4().hex[:8]}",
            )
            updated = conn.execute(
                """
                UPDATE finance.subledger_documents SET status='issued',journal_entry_id=%s
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s AND status='draft'
                RETURNING id
                """,
                (str(journal["id"]), division, str(document_id)),
            ).fetchone()
            if updated is None:
                raise HTTPException(status_code=409, detail="Document could not be issued")
            response = {
                "division": division,
                "document": _json(_document(conn, division, document_id), DOCUMENT_KEYS),
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "finance.document.issued",
                "finance.subledger_documents",
                str(document_id),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise _rejected(exc) from exc


@router.post("/finance/documents/{document_id}/cancel")
def cancel_document(
    division: str,
    document_id: UUID,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, division)
    operation = "finance:document:cancel"
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(
                conn, division, idempotency_key, operation, {"document_id": str(document_id)}
            )
            if isinstance(digest, dict):
                return digest
            document = _document(conn, division, document_id, lock=True)
            if document["status"] != "draft" or document["journal_entry_id"] is not None:
                raise HTTPException(
                    status_code=409,
                    detail="Only a draft document can be cancelled; reverse an issued document instead",
                )
            conn.execute(
                "UPDATE finance.subledger_documents SET status='cancelled' "
                "WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s",
                (division, str(document_id)),
            )
            response = {
                "division": division,
                "document": _json(_document(conn, division, document_id), DOCUMENT_KEYS),
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "finance.document.cancelled",
                "finance.subledger_documents",
                str(document_id),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise _rejected(exc) from exc


@router.post("/finance/documents/{document_id}/void-issue")
def void_document_issue(
    division: str,
    document_id: UUID,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    """Return an issued document to draft after voiding its unposted journal."""
    user, dsn, role = _write_context(division, claims, division)
    operation = "finance:document:void-issue"
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(
                conn, division, idempotency_key, operation, {"document_id": str(document_id)}
            )
            if isinstance(digest, dict):
                return digest
            document = _document(conn, division, document_id, lock=True)
            if document["status"] != "issued" or document["journal_status"] != "draft":
                raise HTTPException(
                    status_code=409,
                    detail="Only an issued document whose journal is still a draft can be voided",
                )
            _void_linked_journal(conn, division, document["journal_entry_id"])
            conn.execute(
                "UPDATE finance.subledger_documents SET status='draft',journal_entry_id=NULL "
                "WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s",
                (division, str(document_id)),
            )
            response = {
                "division": division,
                "document": _json(_document(conn, division, document_id), DOCUMENT_KEYS),
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "finance.document.issue_voided",
                "finance.subledger_documents",
                str(document_id),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise _rejected(exc) from exc


@router.post("/finance/documents/{document_id}/reverse")
def reverse_document(
    division: str,
    document_id: UUID,
    request: ReversalRequest,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, division)
    operation = "finance:document:reverse"
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(
                conn,
                division,
                idempotency_key,
                operation,
                {"document_id": str(document_id), **request.model_dump(mode="json")},
            )
            if isinstance(digest, dict):
                return digest
            document = _document(conn, division, document_id, lock=True)
            if document["status"] != "issued" or document["journal_status"] != "posted":
                raise HTTPException(
                    status_code=409, detail="Only an issued, posted document can be reversed"
                )
            if document["allocated"] > 0:
                raise HTTPException(
                    status_code=409,
                    detail="Remove the allocations of this document before reversing it",
                )
            reversal = _reverse_linked_journal(
                conn,
                division,
                user["subject"],
                document["journal_entry_id"],
                request,
                idempotency_key,
                "subledger_document",
            )
            conn.execute(
                "UPDATE finance.subledger_documents SET status='cancelled' "
                "WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s",
                (division, str(document_id)),
            )
            response = {
                "division": division,
                "document_id": str(document_id),
                "document": _json(_document(conn, division, document_id), DOCUMENT_KEYS),
                "reversal": {**reversal, "posted_at": reversal["posted_at"].isoformat()},
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "finance.document.reversed",
                "finance.subledger_documents",
                str(document_id),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise _rejected(exc) from exc


@router.get("/finance/documents/{document_id}")
def read_document(division: str, document_id: UUID, claims: dict[str, Any] = VERIFIED_CLAIMS):
    _, dsn, role = _context(division, claims, division)
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            document = _document(conn, division, document_id)
            lines = conn.execute(
                "SELECT line_no,description,quantity,unit_price,line_amount,tax_amount,source_line_id,account_id "
                "FROM finance.subledger_lines WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) "
                "AND document_id=%s ORDER BY line_no",
                (division, str(document_id)),
            ).fetchall()
            allocations = conn.execute(
                """
                SELECT a.id,a.payment_id,a.amount,a.allocated_at,p.payment_number
                FROM finance.payment_allocations a
                JOIN finance.payments p ON p.division_id=a.division_id AND p.id=a.payment_id
                WHERE a.division_id=(SELECT id FROM core.divisions WHERE code=%s) AND a.document_id=%s
                ORDER BY a.allocated_at
                """,
                (division, str(document_id)),
            ).fetchall()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Subledger document lookup failed") from exc
    document = _json(document, DOCUMENT_KEYS)
    return {
        "division": division,
        "document": document,
        "lines": [
            {
                key: (str(value) if isinstance(value, UUID) else _plain(value))
                for key, value in line.items()
            }
            for line in lines
        ],
        "allocations": [
            {
                key: (str(value) if isinstance(value, UUID) else _plain(value))
                for key, value in a.items()
            }
            for a in allocations
        ],
    }


@router.get("/finance/documents")
def list_documents(
    division: str,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    direction: str | None = None,
    status: str | None = None,
    limit: int = 100,
    offset: int = 0,
):
    _, dsn, role = _context(division, claims, division)
    if limit < 1 or limit > 200 or offset < 0:
        raise HTTPException(status_code=422, detail="Invalid pagination")
    if direction not in (None, "payable", "receivable") or status not in (
        None,
        "draft",
        "issued",
        "cancelled",
    ):
        raise HTTPException(status_code=422, detail="Invalid filter")
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            rows = conn.execute(
                """
                SELECT d.id,d.document_number,d.direction,d.kind,d.party_kind,d.party_id,d.party_name,
                       d.source_type,d.source_id,d.issue_date,d.due_date,d.total_amount,d.status,
                       d.journal_entry_id,j.status AS journal_status,
                       coalesce((SELECT sum(amount) FROM finance.payment_allocations a
                                 WHERE a.division_id=d.division_id AND a.document_id=d.id),0) AS allocated,
                       d.total_amount - coalesce((SELECT sum(amount) FROM finance.payment_allocations a
                                 WHERE a.division_id=d.division_id AND a.document_id=d.id),0) AS open_amount,
                       d.created_at
                FROM finance.subledger_documents d
                LEFT JOIN finance.journal_entries j ON j.division_id=d.division_id AND j.id=d.journal_entry_id
                WHERE d.division_id=(SELECT id FROM core.divisions WHERE code=%s)
                  AND (%s::text IS NULL OR d.direction=%s)
                  AND (%s::text IS NULL OR d.status=%s)
                ORDER BY d.created_at DESC,d.id LIMIT %s OFFSET %s
                """,
                (division, direction, direction, status, status, limit, offset),
            ).fetchall()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Subledger document list failed") from exc
    return {
        "division": division,
        "items": [
            _json(row, DOCUMENT_KEYS) | {"open_amount": str(row["open_amount"])} for row in rows
        ],
        "limit": limit,
        "offset": offset,
        "count": len(rows),
    }


# ---------------------------------------------------------------------------
# Payments and allocations
# ---------------------------------------------------------------------------


@router.post("/finance/payments", status_code=201)
def create_payment(
    division: str,
    request: PaymentCreate,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, division)
    operation = "finance:payment:create"
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(
                conn, division, idempotency_key, operation, request.model_dump(mode="json")
            )
            if isinstance(digest, dict):
                return digest
            if request.direction == "payment" and request.party_kind == "student":
                raise HTTPException(
                    status_code=422, detail="Outgoing payments cannot be made to students"
                )
            party_name = _party_name(conn, division, request.party_kind, request.party_id)
            bank = _bank_account(conn, division, request.bank_account_id)
            control = _mappings(conn, division, (DIRECTION_KEY[request.direction],))[
                DIRECTION_KEY[request.direction]
            ]
            amount = money(request.amount)
            journal_lines = (
                [
                    JournalLineInput(
                        account_id=bank["gl_account_id"], debit=amount, credit=Decimal("0")
                    ),
                    JournalLineInput(account_id=control, debit=Decimal("0"), credit=amount),
                ]
                if request.direction == "receipt"
                else [
                    JournalLineInput(account_id=control, debit=amount, credit=Decimal("0")),
                    JournalLineInput(
                        account_id=bank["gl_account_id"], debit=Decimal("0"), credit=amount
                    ),
                ]
            )
            journal = _insert_journal(
                conn,
                division,
                user["subject"],
                f"PMT-{request.payment_number}-{uuid4().hex[:8]}"[:80],
                request.payment_date,
                request.period_id,
                f"{request.direction.title()} {request.payment_number}",
                journal_lines,
                f"payment:{idempotency_key}",
                entry_kind="payment",
            )
            row = conn.execute(
                """
                INSERT INTO finance.payments
                  (division_id,legal_entity_id,payment_number,direction,party_kind,party_id,party_name,
                   payment_date,amount,method,bank_account_id,reference_number,period_id,journal_entry_id,
                   idempotency_key,notes,created_by_subject)
                VALUES ((SELECT id FROM core.divisions WHERE code=%s),
                        (SELECT id FROM core.legal_entities WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND is_active),
                        %s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                RETURNING id
                """,
                (
                    division,
                    division,
                    request.payment_number,
                    request.direction,
                    request.party_kind,
                    str(request.party_id),
                    party_name,
                    request.payment_date,
                    amount,
                    request.method,
                    str(bank["id"]),
                    request.reference_number,
                    str(request.period_id),
                    str(journal["id"]),
                    idempotency_key,
                    request.notes,
                    user["subject"],
                ),
            ).fetchone()
            response = {
                "division": division,
                "payment": _json(_payment(conn, division, row["id"]), PAYMENT_KEYS),
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "finance.payment.created",
                "finance.payments",
                str(row["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise _rejected(exc) from exc


@router.post("/finance/payments/{payment_id}/reverse")
def reverse_payment(
    division: str,
    payment_id: UUID,
    request: ReversalRequest,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, division)
    operation = "finance:payment:reverse"
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(
                conn,
                division,
                idempotency_key,
                operation,
                {"payment_id": str(payment_id), **request.model_dump(mode="json")},
            )
            if isinstance(digest, dict):
                return digest
            payment = _payment(conn, division, payment_id, lock=True)
            if payment["status"] != "recorded":
                raise HTTPException(status_code=409, detail="Payment is already reversed")
            if payment["allocated"] > 0 or payment["reconciled_at"] is not None:
                raise HTTPException(
                    status_code=409,
                    detail="Remove allocations and unreconcile the payment before reversing it",
                )
            if payment["journal_status"] == "draft":
                _void_linked_journal(conn, division, payment["journal_entry_id"])
                reversal = None
            elif payment["journal_status"] == "posted":
                reversal = _reverse_linked_journal(
                    conn,
                    division,
                    user["subject"],
                    payment["journal_entry_id"],
                    request,
                    idempotency_key,
                    "payment",
                )
            else:
                raise HTTPException(status_code=409, detail="Payment journal cannot be reversed")
            conn.execute(
                "UPDATE finance.payments SET status='reversed' "
                "WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s",
                (division, str(payment_id)),
            )
            response = {
                "division": division,
                "payment_id": str(payment_id),
                "payment": _json(_payment(conn, division, payment_id), PAYMENT_KEYS),
                "reversal": {**reversal, "posted_at": reversal["posted_at"].isoformat()}
                if reversal
                else None,
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "finance.payment.reversed",
                "finance.payments",
                str(payment_id),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise _rejected(exc) from exc


@router.get("/finance/payments")
def list_payments(
    division: str,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    direction: str | None = None,
    limit: int = 100,
    offset: int = 0,
):
    _, dsn, role = _context(division, claims, division)
    if limit < 1 or limit > 200 or offset < 0:
        raise HTTPException(status_code=422, detail="Invalid pagination")
    if direction not in (None, "receipt", "payment"):
        raise HTTPException(status_code=422, detail="Invalid filter")
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            rows = conn.execute(
                """
                SELECT p.id,p.payment_number,p.direction,p.party_kind,p.party_id,p.party_name,p.payment_date,
                       p.amount,p.method,p.bank_account_id,p.reference_number,p.journal_entry_id,p.status,
                       p.reconciled_at,p.created_at,j.status AS journal_status,
                       coalesce((SELECT sum(amount) FROM finance.payment_allocations a
                                 WHERE a.division_id=p.division_id AND a.payment_id=p.id),0) AS allocated
                FROM finance.payments p
                JOIN finance.journal_entries j ON j.division_id=p.division_id AND j.id=p.journal_entry_id
                WHERE p.division_id=(SELECT id FROM core.divisions WHERE code=%s)
                  AND (%s::text IS NULL OR p.direction=%s)
                ORDER BY p.created_at DESC,p.id LIMIT %s OFFSET %s
                """,
                (division, direction, direction, limit, offset),
            ).fetchall()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Payment list failed") from exc
    return {
        "division": division,
        "items": [
            _json(row, PAYMENT_KEYS) | {"unallocated_amount": str(row["amount"] - row["allocated"])}
            for row in rows
        ],
        "limit": limit,
        "offset": offset,
        "count": len(rows),
    }


@router.post("/finance/allocations", status_code=201)
def create_allocation(
    division: str,
    request: AllocationCreate,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, division)
    operation = "finance:allocation:create"
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(
                conn, division, idempotency_key, operation, request.model_dump(mode="json")
            )
            if isinstance(digest, dict):
                return digest
            row = conn.execute(
                """
                INSERT INTO finance.payment_allocations
                  (division_id,legal_entity_id,payment_id,document_id,amount,allocated_by_subject)
                VALUES ((SELECT id FROM core.divisions WHERE code=%s),
                        (SELECT id FROM core.legal_entities WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND is_active),
                        %s,%s,%s,%s)
                RETURNING id,payment_id,document_id,amount,allocated_at
                """,
                (
                    division,
                    division,
                    str(request.payment_id),
                    str(request.document_id),
                    request.amount,
                    user["subject"],
                ),
            ).fetchone()
            response = {
                "division": division,
                "allocation": {
                    key: (str(value) if isinstance(value, UUID) else _plain(value))
                    for key, value in row.items()
                },
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "finance.allocation.created",
                "finance.payment_allocations",
                str(row["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise _rejected(exc) from exc


@router.delete("/finance/allocations/{allocation_id}")
def delete_allocation(
    division: str,
    allocation_id: UUID,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, division)
    operation = "finance:allocation:delete"
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(
                conn, division, idempotency_key, operation, {"allocation_id": str(allocation_id)}
            )
            if isinstance(digest, dict):
                return digest
            row = conn.execute(
                """
                DELETE FROM finance.payment_allocations
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s
                RETURNING id,payment_id,document_id,amount
                """,
                (division, str(allocation_id)),
            ).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Allocation not found")
            response = {
                "division": division,
                "allocation": {
                    key: (str(value) if isinstance(value, UUID) else value)
                    for key, value in row.items()
                },
                "deleted": True,
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "finance.allocation.removed",
                "finance.payment_allocations",
                str(allocation_id),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise _rejected(exc) from exc


# ---------------------------------------------------------------------------
# Bank statement lines and reconciliation
# ---------------------------------------------------------------------------


@router.post("/finance/bank-statement-lines", status_code=201)
def create_statement_line(
    division: str,
    request: StatementLineCreate,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, division)
    operation = "finance:statement-line:create"
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(
                conn, division, idempotency_key, operation, request.model_dump(mode="json")
            )
            if isinstance(digest, dict):
                return digest
            _bank_account(conn, division, request.bank_account_id)
            row = conn.execute(
                """
                INSERT INTO finance.bank_statement_lines
                  (division_id,legal_entity_id,bank_account_id,statement_date,amount,reference_number,memo)
                VALUES ((SELECT id FROM core.divisions WHERE code=%s),
                        (SELECT id FROM core.legal_entities WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND is_active),
                        %s,%s,%s,%s,%s)
                RETURNING id,bank_account_id,statement_date,amount,reference_number,memo,created_at
                """,
                (
                    division,
                    division,
                    str(request.bank_account_id),
                    request.statement_date,
                    request.amount,
                    request.reference_number,
                    request.memo,
                ),
            ).fetchone()
            response = {"division": division, "statement_line": _json(row, STATEMENT_KEYS)}
            _audit(
                conn,
                division,
                user["user_id"],
                "finance.statement_line.created",
                "finance.bank_statement_lines",
                str(row["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise _rejected(exc) from exc


@router.get("/finance/bank-statement-lines")
def list_statement_lines(
    division: str,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    bank_account_id: UUID | None = None,
    unreconciled: bool = False,
    limit: int = 100,
    offset: int = 0,
):
    _, dsn, role = _context(division, claims, division)
    if limit < 1 or limit > 200 or offset < 0:
        raise HTTPException(status_code=422, detail="Invalid pagination")
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            rows = conn.execute(
                """
                SELECT s.*, p.payment_number, b.bank_account_code
                FROM finance.bank_statement_lines s
                LEFT JOIN finance.payments p ON p.division_id=s.division_id AND p.id=s.reconciled_payment_id
                JOIN finance.bank_accounts b ON b.division_id=s.division_id AND b.id=s.bank_account_id
                WHERE s.division_id=(SELECT id FROM core.divisions WHERE code=%s)
                  AND (%s::uuid IS NULL OR s.bank_account_id=%s)
                  AND (NOT %s OR s.reconciled_payment_id IS NULL)
                ORDER BY s.statement_date DESC,s.created_at DESC LIMIT %s OFFSET %s
                """,
                (
                    division,
                    str(bank_account_id) if bank_account_id else None,
                    str(bank_account_id) if bank_account_id else None,
                    unreconciled,
                    limit,
                    offset,
                ),
            ).fetchall()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Bank statement line list failed") from exc
    return {
        "division": division,
        "items": [
            _json(row, STATEMENT_KEYS + ("payment_number", "bank_account_code")) for row in rows
        ],
        "limit": limit,
        "offset": offset,
        "count": len(rows),
    }


@router.post("/finance/bank-reconciliation/match")
def reconcile_match(
    division: str,
    request: ReconcileMatch,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, division)
    operation = "finance:reconciliation:match"
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(
                conn, division, idempotency_key, operation, request.model_dump(mode="json")
            )
            if isinstance(digest, dict):
                return digest
            line = _statement_line(conn, division, request.statement_line_id, lock=True)
            payment = _payment(conn, division, request.payment_id, lock=True)
            if line["reconciled_payment_id"] is not None:
                raise HTTPException(status_code=409, detail="Statement line is already reconciled")
            if payment["reconciled_at"] is not None:
                raise HTTPException(status_code=409, detail="Payment is already reconciled")
            conn.execute(
                """
                UPDATE finance.bank_statement_lines
                SET reconciled_payment_id=%s,reconciled_at=now(),reconciled_by_subject=%s
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s
                """,
                (
                    str(request.payment_id),
                    user["subject"],
                    division,
                    str(request.statement_line_id),
                ),
            )
            conn.execute(
                "UPDATE finance.payments SET reconciled_at=now(),reconciled_by_subject=%s "
                "WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s",
                (user["subject"], division, str(request.payment_id)),
            )
            response = {
                "division": division,
                "statement_line_id": str(request.statement_line_id),
                "payment_id": str(request.payment_id),
                "reconciled_at": conn.execute("SELECT now() AS at").fetchone()["at"].isoformat(),
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "finance.reconciliation.matched",
                "finance.bank_statement_lines",
                str(request.statement_line_id),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise _rejected(exc) from exc


@router.post("/finance/bank-reconciliation/unmatch")
def reconcile_unmatch(
    division: str,
    request: ReconcileUnmatch,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, division)
    operation = "finance:reconciliation:unmatch"
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(
                conn, division, idempotency_key, operation, request.model_dump(mode="json")
            )
            if isinstance(digest, dict):
                return digest
            line = _statement_line(conn, division, request.statement_line_id, lock=True)
            if line["reconciled_payment_id"] is None:
                raise HTTPException(status_code=409, detail="Statement line is not reconciled")
            payment = _payment(conn, division, line["reconciled_payment_id"], lock=True)
            conn.execute(
                "UPDATE finance.bank_statement_lines SET reconciled_payment_id=NULL,reconciled_at=NULL,"
                "reconciled_by_subject=NULL WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s",
                (division, str(request.statement_line_id)),
            )
            conn.execute(
                "UPDATE finance.payments SET reconciled_at=NULL,reconciled_by_subject=NULL "
                "WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s",
                (division, str(payment["id"])),
            )
            response = {
                "division": division,
                "statement_line_id": str(request.statement_line_id),
                "payment_id": str(payment["id"]),
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "finance.reconciliation.unmatched",
                "finance.bank_statement_lines",
                str(request.statement_line_id),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise _rejected(exc) from exc


@router.get("/finance/reconciliation")
def bank_reconciliation(
    division: str,
    bank_account_id: UUID,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    as_of: date | None = None,
):
    """Book balance (posted GL) versus bank statement balance for one account."""
    _, dsn, role = _context(division, claims, division)
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            bank = _bank_account(conn, division, bank_account_id)
            end = as_of or date.today()
            book = conn.execute(
                """
                SELECT coalesce(sum(jl.debit-jl.credit),0) AS balance
                FROM finance.journal_lines jl
                JOIN finance.journal_entries j ON j.division_id=jl.division_id AND j.id=jl.journal_entry_id
                WHERE jl.division_id=(SELECT id FROM core.divisions WHERE code=%s)
                  AND jl.account_id=%s AND j.status IN ('posted','reversed') AND j.entry_date<=%s
                """,
                (division, str(bank["gl_account_id"]), end),
            ).fetchone()["balance"]
            rows = conn.execute(
                """
                SELECT coalesce(sum(amount) FILTER (WHERE statement_date<=%s),0) AS statement_balance,
                       count(*) FILTER (WHERE statement_date<=%s AND reconciled_payment_id IS NULL) AS open_lines
                FROM finance.bank_statement_lines
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND bank_account_id=%s
                """,
                (end, end, division, str(bank_account_id)),
            ).fetchone()
            open_statement = conn.execute(
                """
                SELECT s.id,s.statement_date,s.amount,s.reference_number,s.memo
                FROM finance.bank_statement_lines s
                WHERE s.division_id=(SELECT id FROM core.divisions WHERE code=%s) AND s.bank_account_id=%s
                  AND s.statement_date<=%s AND s.reconciled_payment_id IS NULL
                ORDER BY s.statement_date,s.created_at
                """,
                (division, str(bank_account_id), end),
            ).fetchall()
            open_payments = conn.execute(
                """
                SELECT p.id,p.payment_number,p.payment_date,p.direction,p.amount,p.reference_number,
                       j.status AS journal_status
                FROM finance.payments p
                JOIN finance.journal_entries j ON j.division_id=p.division_id AND j.id=p.journal_entry_id
                WHERE p.division_id=(SELECT id FROM core.divisions WHERE code=%s) AND p.bank_account_id=%s
                  AND p.status='recorded' AND p.payment_date<=%s AND p.reconciled_at IS NULL
                ORDER BY p.payment_date,p.created_at
                """,
                (division, str(bank_account_id), end),
            ).fetchall()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Bank reconciliation failed") from exc
    book = money(book)
    statement_balance = money(rows["statement_balance"])
    difference = book - statement_balance
    return {
        "division": division,
        "bank_account_id": str(bank_account_id),
        "bank_account_code": bank["bank_account_code"],
        "as_of": end.isoformat(),
        "book_balance": str(book),
        "statement_balance": str(statement_balance),
        "difference": str(difference),
        "difference_is_zero": difference == 0,
        "unreconciled_statement_lines": [
            _json(row, ("id", "statement_date", "amount", "reference_number", "memo"))
            for row in open_statement
        ],
        "unreconciled_payments": [
            _json(
                row,
                (
                    "id",
                    "payment_number",
                    "payment_date",
                    "direction",
                    "amount",
                    "reference_number",
                    "journal_status",
                ),
            )
            for row in open_payments
        ],
    }


@router.get("/finance/aging")
def aging(
    division: str,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    direction: str = "receivable",
    as_of: date | None = None,
):
    """Open (unsettled) invoice amounts per party, bucketed by days overdue."""
    _, dsn, role = _context(division, claims, division)
    if direction not in ("receivable", "payable"):
        raise HTTPException(status_code=422, detail="direction must be receivable or payable")
    end = as_of or date.today()
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            rows = conn.execute(
                """
                SELECT d.party_kind,d.party_id,d.party_name,
                       sum(d.total_amount - a.allocated) AS open_amount,
                       sum(d.total_amount - a.allocated) FILTER (WHERE d.due_date>=%s) AS not_due,
                       sum(d.total_amount - a.allocated) FILTER (WHERE d.due_date<%s AND %s::date-d.due_date<=30) AS d1_30,
                       sum(d.total_amount - a.allocated) FILTER (WHERE %s::date-d.due_date BETWEEN 31 AND 60) AS d31_60,
                       sum(d.total_amount - a.allocated) FILTER (WHERE %s::date-d.due_date BETWEEN 61 AND 90) AS d61_90,
                       sum(d.total_amount - a.allocated) FILTER (WHERE %s::date-d.due_date>90) AS over_90
                FROM finance.subledger_documents d
                LEFT JOIN LATERAL (
                    SELECT coalesce(sum(amount),0) AS allocated FROM finance.payment_allocations
                    WHERE division_id=d.division_id AND document_id=d.id
                ) a ON true
                WHERE d.division_id=(SELECT id FROM core.divisions WHERE code=%s)
                  AND d.direction=%s AND d.kind='invoice' AND d.status='issued'
                  AND d.total_amount - a.allocated > 0
                GROUP BY d.party_kind,d.party_id,d.party_name
                ORDER BY open_amount DESC,d.party_name
                """,
                (end, end, end, end, end, end, division, direction),
            ).fetchall()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Aging query failed") from exc
    total = sum((row["open_amount"] for row in rows), Decimal("0"))
    return {
        "division": division,
        "direction": direction,
        "as_of": end.isoformat(),
        "total_open": str(money(total)),
        "parties": [
            {
                "party_kind": row["party_kind"],
                "party_id": str(row["party_id"]),
                "party_name": row["party_name"],
                "open_amount": str(row["open_amount"]),
                "not_due": str(row["not_due"]),
                "days_1_30": str(row["d1_30"]),
                "days_31_60": str(row["d31_60"]),
                "days_61_90": str(row["d61_90"]),
                "over_90_days": str(row["over_90"]),
            }
            for row in rows
        ],
    }
