# BLIMP Invoice Payment Management — Phase 3A (LOCAL)

New standalone addon. Depends on existing invoice + quotation bridge. No existing source files overwritten.

## Scope
- Record partial/full payments for Sent invoices: amount, date, method, reference, optional notes.
- Payment ledger is immutable (no edit/delete), HR manager only.
- Atomic balance update with database row locking to prevent overpayment from simultaneous requests.
- Invoice status automatically becomes Partially Paid or Paid after payment entry.
- Existing historical Paid invoices and paid amounts are left untouched; any amounts paid before this addon appear as *legacy opening paid amount* without fabricated ledger entries.
- Existing Mark Paid method now records a full-balance payment instead of setting paid amount without a log.
- Prevent cancel/reset draft after payments are recorded; prevent pricing edits after new payments.
- Payment entries also appear in invoice history.
- Portal Invoice List includes Partially Paid status and filter.

## Not yet included — Phase 3B
- Late/overdue status, daily scheduled job and due-date filtering.
- Client + due-date dashboard refinements.
- Reversal/refund (immutable ledger intentionally blocks deleting/modifying payments).

## Installation
1. Install addon into local addons root with guarded check-only installer.
2. Restart LOCAL Odoo server.
3. Apps > Update Apps List > search `blimp_invoice_payment_management` > Install.
4. On generated invoice INV0006 (Draft), click Mark Sent, then record Rs. 40 and verify Partially Paid, Paid Rs. 40 and Due Rs. 65. Then Rs. 65 -> Paid, Due Rs. 0.
5. Review the Payment Ledger and Invoice History. Confirm legacy Paid invoices still show their previous balances.

**WARNING:** Test ONLY on LOCAL `odoo19_dev`; do not install on LIVE.
