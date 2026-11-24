# BLIMP Invoice Phase 3B — LOCAL ONLY

A standalone add-on for Odoo 19; it does not modify existing Invoice, Quotation, Bridge or Payment Management source.

## Changes
- Late status for *issued* and still-unpaid invoices after due date (Pakistan local date); drafts, cancelled and paid invoices are excluded.
- If a late invoice becomes fully paid, it stays Paid. If its due date moves into the future, it returns to Sent/Partially Paid as appropriate.
- Scheduled daily overdue reconciliation, plus refresh on invoice list/detail and relevant invoice changes.
- New dashboard summary cards, client/due-date/status filters (applies to XLSX export too).
- Readable invoice table with no wrapped dates/money and horizontal scrolling on narrow screens.
- Existing immutable payment ledger is preserved; Late invoices can accept payments.

## Safety
- No historical payment transactions are synthesized or deleted.
- Existing Draft invoices are left Draft even if their due date was months ago.
- Existing Paid invoices stay Paid regardless of date.
- Installation creates one daily Odoo scheduled action; it does not immediately change invoice records until an overdue refresh is triggered (e.g. opening Invoice Management).
- Run the installer without flags first to check compatible local sources. Use `--apply` to add the separate module.
- Test on LOCAL only. Never apply to LIVE without separate approval and fresh QA.

## Test plan
1. Open existing paid INV0006 and confirm status Paid, Rs. 0 due, both payment ledger rows preserved.
2. Open Invoice Management. Existing June 2026 Draft invoices must remain Draft.
3. Create a new Rs. 100 invoice with issue date and due date both yesterday; save Draft and confirm not Late.
4. Mark it Sent; it must become Late, with amount outstanding.
5. Record Rs. 40; it should remain Late, with Rs. 60 outstanding and a ledger row.
6. Record Rs. 60; it must become Paid, Rs. 0 outstanding, two ledger rows.
7. Check Due Status=Overdue, Status=Late, Client and Due From/To filters; test XLSX export and horizontal table scroll.
