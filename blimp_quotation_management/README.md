# BLIMP Quotation / Estimate Management — Phase 2A (LOCAL)

**Status:** New isolated Odoo 19 addon, to be installed against an existing
`hr_invoice_management` module with Phase 1A Contact Person changes.

## Existing features preserved

- Current invoice creation/edit pages, Excel, invoices PDF, clients and records
  remain unchanged.
- No migration, no changes to existing invoice tables, no conversion yet.

## Phase 2A functionality

- Admin portal navigation: **Quotation Management**.
- Draft quotation with saved client, date, subject, 1–30 service/product/other
  items, quantity, unit price, optional fixed/% discount, configurable sales tax,
  notes, and live totals.
- Automatic **QT00001** sequence (unique via SQL constraint).
- Status workflow: **Draft → Sent → Approved / Rejected**, or reset Sent /
  Rejected to Draft (approved records are immutable).
- Approval metadata, event history and printable A4 quotation PDF.
- Employee users without HR manager group cannot access the quotation portal.
- Existing invoice's **Add New Client** modal footer receives a CSS-only
  layout correction, while the form and its existing route remain unchanged.

## Route

`http://localhost:8069/my/hr/admin/quotations`

## Installation

1. Download this ZIP and the companion local Python installer into Downloads.
2. Run installer in CHECK_ONLY mode. Apply only if compatible.
3. Restart LOCAL Odoo service and update Apps List.
4. Search technical name `blimp_quotation_management` (remove Apps filter).
5. Install once and test in LOCAL. Do not install on LIVE yet.

## Example local validation (manual)

1. Create `TEST QT` for a client, two lines: 2 × 500, 1 × 1000,
   tax 5%, no discount. Expected total **Rs. 2100**.
2. Verify unique QT number, client, item lines and amount in detail and PDF.
3. Mark Sent: verify status and history.
4. Approve: verify approval user/timestamp; Edit should not appear.
5. Create another quotation, mark Sent, reject; verify no Generate Invoice
   action in Phase 2A; reset to Draft, revise, resend.
6. Open Create Invoice quick-client popup. Footer buttons should stay inside
   the modal with a scrollable body at smaller window heights.

## Phase 2B (NOT YET IMPLEMENTED)

- Generate an invoice directly from an **approved** quotation, preserving
  client, item lines, discounts, tax, total and immutable source quotation link.
- Reject and Draft quotations must not generate invoices; prevent duplicates.
- Keep manual invoice creation unchanged.

## Phase 3 (NOT YET IMPLEMENTED)

- Partial payment ledger, automatic Late vs Paid status, dashboard filters,
  and payment/audit history.

## Important limitations

- No Odoo runtime/database test can be performed without the user's LOCAL Odoo.
- No GitHub push or LIVE deployment was performed.
