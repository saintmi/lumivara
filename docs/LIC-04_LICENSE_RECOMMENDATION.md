> **HISTORICAL LEGAL DRAFT — superseded 2026-12-29:** This analysis assumes the former Frappe/ERPNext in-process integration and Odoo-era dependency set. The current standalone FastAPI/PostgreSQL application has a different dependency and distribution profile. Do not treat the recommendation below as a current legal conclusion. Re-run the file-level dependency/license and distribution-model review against current main before third-party code reuse or customer release. Current authority: [ROADMAP.md](../ROADMAP.md).

# LIC-04 — Lumivara Custom App License and Distribution Model Recommendation (Draft)

Last updated: 2026-12-18  
Status: **DRAFT RECOMMENDATION — not a decision.** No license change is made by this document. The final election and any license-file change require an explicit owner decision and qualified legal review (register items LIC-04/LIC-05).  
Authority: [ROADMAP.md](../ROADMAP.md) §5.2, §13.23 · Register: [LICENSE_DEPENDENCY_REGISTER.md](https://github.com/saintmi/lumivara-erp/blob/main/docs/LICENSE_DEPENDENCY_REGISTER.md)

## 1. Purpose and decision gate

This draft records verified license facts, the verified code interactions between the Lumivara app and its upstream dependencies, and a recommendation for the app license election required by register item LIC-04 ("Decide Lumivara custom app license and distribution model").

This document does not decide anything. The election gate is:

1. The owner confirms the intended distribution model (internal self-host, customer on-prem deployment, hosted/SaaS offering, and/or external distribution).
2. Qualified legal review (register LIC-05) confirms the copyright-analysis questions in §4.
3. The owner records the election in ROADMAP.md; only then does a separate follow-up change the LICENSE file, `pyproject.toml` and `hooks.py` metadata.

## 2. Verified upstream license facts

All facts below were verified directly from the exact pinned or audited commits on 2026-12-18 by fetching the license files through the GitHub API.

| Component | Exact source inspected | License | Verification |
| --- | --- | --- | --- |
| Frappe Framework v16.66.0 (P1 pin) | `frappe/frappe` @ `e3c5247fffaa20697c84d6acbda7e3d493c01d21` | MIT | `LICENSE` fetched at the pinned commit; MIT text, © 2016-2021 Frappe Technologies Pvt. Ltd. |
| ERPNext v16.63.0 (P1 pin) | `frappe/erpnext` @ `316a03a7b660b672b40f23c75c920128a924669e` | GPL-3.0 | `license.txt` present at the pinned commit, 35,149 bytes — the canonical length of the GNU GPL-3.0 full text; the register already records GPL-3.0 |
| EIL (reference-only, not installed) | `agile-technica/erpnext-indonesia-localization` @ `4c5273d14370920f3517fa75780fa497a0787c02` | AGPL-3.0 | `LICENSE` fetched at the audited commit; full GNU AGPL-3.0 text |
| Lumivara app (this repository, main `b72e4b2`) | `saintmi/lumivara` | GPL-3.0-or-later (declared) | `LICENSE` (short SPDX notice, 565 bytes), `pyproject.toml` `license = "GPL-3.0-or-later"`, `hooks.py` `app_license = "gpl-3.0-or-later"` |

Notes:

- ERPNext's `pyproject.toml` at the inspected revision declares no `project.license` field; `license.txt` is the governing artifact. Byte-level collation of the full GPL text against gnu.org remains an LIC-01 closure item.
- The Lumivara `LICENSE` file is a short SPDX notice, not the full license text. If the stack is ever conveyed to any third party, GPL-3.0-or-later §4 requires giving recipients a copy of the complete license text; adding the full text belongs to future distribution preparation, not to this draft.

## 3. Verified code-interaction facts (2026-12-18)

- `lumivara/inventory_control/fefo.py` imports ERPNext Python modules in the same interpreter process: `from erpnext.stock.doctype.batch.batch import get_batch_qty` and `import erpnext`, then calls `erpnext.require_user_permission("Warehouse", ...)` and ERPNext's `get_batch_qty(...)`.
- `lumivara/hooks.py` registers `before_submit` handlers on the ERPNext DocTypes Delivery Note, Sales Invoice and Stock Entry (`lumivara.inventory_control.outbound_quality_guard.validate_outbound_batch_quality`), an `after_migrate` patch (`lumivara.patches.ensure_all_constraints`) and daily scheduler events.
- Lumivara DocTypes carry required `Link` fields to canonical ERPNext masters (for example Company, per ROADMAP §13.16), and Lumivara reports read ERPNext stock and Serial/Batch Bundle tables (ROADMAP §13.22). Tests exercise ERPNext fixtures (ROADMAP §13.16/§13.17).
- All commits to date are authored by the repository owner; no external contributions have been accepted; the repository is private and no stack distribution outside the owner's control has occurred. This is the factual basis for the relicensing flexibility discussed below and must be re-verified before any election is executed.

## 4. Interaction analysis

### 4.1 Frappe Framework (MIT) — never the binding constraint

MIT is permissive: Lumivara code is not forced into any license by using Frappe. The only obligation is to retain the copyright and permission notice in copies or substantial portions of the Software. MIT does not condition hosted or distributed use. None of the three candidates conflicts with Frappe's MIT.

### 4.2 ERPNext (GPL-3.0) — the binding constraint for distribution

GPL-3.0 obligations attach to conveying. §0 states: "Mere interaction with a user through a computer network, with no transfer of a copy, is not conveying." §2 permits running and propagating covered works that are not conveyed without conditions.

The conservative — and, given the facts in §3, the reasonable — view is that a Frappe app which imports ERPNext Python modules in the same interpreter process and hooks ERPNext document lifecycles is a combined work based on ERPNext, not a mere aggregate. Consequences:

- Internal self-hosting, and any hosted operation where no copy is transferred to another party, do not trigger GPL source obligations — whatever license the app carries.
- Conveying the stack (installing it on a customer's own server, selling it, publishing it) requires the whole conveyed combination to comply with GPL-3.0. A proprietary-licensed app inside a conveyed ERPNext combination is a compliance violation risk; a GPL-3.0-or-later or AGPL-3.0-or-later app is compliant.
- GPLv3 §13 explicitly permits combining with AGPL-3.0 works: "you have permission to link or combine any covered work with a work licensed under version 3 of the GNU Affero General Public License into a single combined work, and to convey the resulting work. The terms of this License will continue to apply to the part which is the covered work, but the special requirements of the GNU Affero General Public License, section 13, concerning interaction through a network will apply to the combination as such."

### 4.3 EIL (AGPL-3.0) — reference-only policy stays

AGPL-3.0 §13 adds a network clause: "if you modify the Program, your modified version must prominently offer all users interacting with it remotely through a computer network ... an opportunity to receive the Corresponding Source of your version ... from a network server at no charge".

- Current policy (register §3; ROADMAP §13.7): EIL is optional reference material, not installed, and no EIL code has been copied. Keep it that way under every candidate until a dedicated reuse review.
- If any EIL-derived code were ever adapted into the app: under a GPL-3.0-only app election, the AGPL network requirement would apply to the combination as such (GPLv3 §13 above), which practically defeats the purpose of a non-AGPL election; under an AGPL-3.0-or-later app, reuse is license-compatible (still subject to audit and legal review); under a proprietary app, reuse is not viable without accepting AGPL obligations that contradict the proprietary model.
- Therefore EIL-derived reuse is only cleanly available under an AGPL-3.0-or-later election, and it remains a bad default; reference-only remains the policy.

## 5. Candidate evaluation

### Candidate A — retain GPL-3.0-or-later (status quo, declared in three places)

- Already declared consistently (`LICENSE`, `pyproject.toml`, `hooks.py`); all existing code is contributed under it.
- Fully compliant for combined conveyance with ERPNext GPL-3.0.
- No network-source clause: a future hosted offering would not be forced to publish source. This preserves the widest commercial optionality for the owner.
- Maximum future flexibility: as sole copyright holder, with no accepted external contributions and no distribution to date, the owner may still elect any other license for future versions (including proprietary) before any conveyance occurs.
- Reuse of EIL-derived code remains effectively unavailable (see §4.3) — irrelevant while EIL stays reference-only.

### Candidate B — AGPL-3.0-or-later

- Same conveyance compliance as Candidate A, plus the network-source clause.
- Choose it if the owner wants to force network-hosted derivatives (including any competitor forks) to remain open, and/or wants the EIL-derived reuse door to stay legally open.
- Cost: the clause binds the owner too — if Lumivara is ever offered as a hosted service, source must be offered to its users. A future "closed hosted product" election would be foreclosed for versions released under AGPL.

### Candidate C — proprietary

- Only viable under a strict no-conveyance model: internal self-hosting and/or a closed hosted service where copies are never transferred to third parties, and where any third-party hosting arrangement is structured so that no conveyance occurs (GPL-3.0 §2's carve-out for having others run works "exclusively on your behalf" requires careful contract design).
- Requires relicensing the existing codebase before the election is executed (feasible only while the facts in §3 hold: sole copyright holder, no external contributions, no prior distribution) and removing the GPL-3.0-or-later declarations everywhere.
- Carries the highest legal risk: if the business later needs customer on-prem deployments or reseller distribution, the proprietary election becomes non-compliant for the conveyed combination (§4.2). It also forecloses EIL-derived reuse entirely (§4.3).
- Conflicts with the ecosystem convention (Frappe apps are typically GPL-family) and complicates any future upstreaming of fixes.

## 6. Distribution-model dependency (owner input required — do not assume)

| Intended distribution model | A: GPL-3.0-or-later | B: AGPL-3.0-or-later | C: proprietary |
| --- | --- | --- | --- |
| Internal self-host only | compliant; no obligations triggered | compliant; network clause practically dormant (users are the owner's own staff) | compliant; no added benefit |
| Customer on-prem deployment (conveying the stack) | compliant; app license must stay GPL-compatible | compliant; app license must stay GPL-compatible | not viable without contrary legal opinion; high risk |
| Hosted service to third parties | compliant; no source-disclosure duty to hosted users | compliant; source must be offered to hosted users | viable in principle, subject to legal review of hosting arrangements |
| Publish the app for other Frappe users | compliant (GPL ecosystem norm) | compliant | not viable (in-process ERPNext imports) |

The business-model choice itself is blocked for owner input; this document does not assume it.

## 7. Draft recommendation

1. **Retain GPL-3.0-or-later now (Candidate A, no action).** It is already declared consistently, it is compliant for every model except a closed proprietary-hosted future, and it preserves every election (including B and C for future versions) while nothing has been conveyed.
2. **Elect AGPL-3.0-or-later (Candidate B) only if** the owner explicitly wants network-copyleft protection for hosted derivatives or needs EIL-derived code reuse under license. This is a policy choice, not a technical necessity.
3. **Do not elect proprietary (Candidate C)** unless the owner first confirms a strict no-conveyance business model and qualified legal review approves the analysis in §4.2/§4.3 and the relicensing mechanics. Until then, proprietary remains the highest-risk option for the current architecture.
4. Whatever the final election, keep EIL reference-only and keep the register obligations (notice retention, SBOM, dependency pinning) unchanged.

## 8. What a future election would require (not done in this change)

- Full license text replacement in `LICENSE` (the current file is a short SPDX notice; GPL-3.0-or-later conveyance requires distributing the complete text).
- `pyproject.toml` `license` field and `hooks.py` `app_license` alignment.
- Update of the control-plane register (LIC-04 to decided; LIC-05 scope) and a ROADMAP evidence entry.
- If Candidate C: a relicensing commit covering all existing contributions, retention of upstream notices, and a signed legal review.
- If external contributions will ever be accepted: a contribution/copyright policy (CLA or DCO) before the first external merge.

## 9. Limitations and non-goals

- This is an engineering draft, not legal advice; LIC-05 (qualified legal review) remains open and is a hard prerequisite for any external distribution or hosted commercial operation.
- No LICENSE file was added or modified by this change; no license metadata was touched.
- No business model is assumed; the distribution-model decision is blocked for owner input.
- P4 (Odoo) licensing is out of scope here and remains governed by the register (Community LGPL-3.0 vs Enterprise proprietary) and the P4/P5 verification gates.

## 10. Evidence register

| Claim | Source | Retrieved |
| --- | --- | --- |
| Frappe MIT at the P1 pin | https://github.com/frappe/frappe/blob/e3c5247fffaa20697c84d6acbda7e3d493c01d21/LICENSE | 2026-12-18 |
| ERPNext `license.txt` at the P1 pin (35,149 bytes) | https://github.com/frappe/erpnext/blob/316a03a7b660b672b40f23c75c920128a924669e/license.txt | 2026-12-18 |
| EIL AGPL-3.0 at the audited commit | https://github.com/agile-technica/erpnext-indonesia-localization/blob/4c5273d14370920f3517fa75780fa497a0787c02/LICENSE | 2026-12-18 |
| Lumivara declared license (3 locations) | `saintmi/lumivara` @ `b72e4b2`: `LICENSE`, `pyproject.toml`, `lumivara/hooks.py` | 2026-12-18 |
| In-process ERPNext imports | `saintmi/lumivara` `lumivara/inventory_control/fefo.py` @ `b72e4b2` | 2026-12-18 |
| ERPNext doc_events hooks | `saintmi/lumivara` `lumivara/hooks.py` @ `b72e4b2` | 2026-12-18 |
| GPL-3.0 §0/§2/§13 operative text | https://www.gnu.org/licenses/gpl-3.0.txt | 2026-12-18 |
| AGPL-3.0 §13 operative text | https://www.gnu.org/licenses/agpl-3.0.txt (full text also verified in the EIL LICENSE) | 2026-12-18 |
