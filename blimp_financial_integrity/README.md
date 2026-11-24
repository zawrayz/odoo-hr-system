# BLIMP Financial Integrity — Phase 4A (LOCAL first)

**This is a separate Odoo 19 addon, not a patch to the original invoice/quotation source.**

Dependencies: `hr_invoice_management`, `blimp_quotation_management`, `blimp_quotation_invoice_bridge`, `blimp_invoice_payment_management`, `blimp_invoice_overdue_dashboard`.

Protections:

1. Odoo 19 `models.Constraint('UNIQUE(invoice_number)', ...)` provides database-level invoice number uniqueness. Ordinary invoice auto-number allocation uses a PostgreSQL transaction advisory lock, and batch creates allocate different numbers. Editing an existing invoice number is rejected.
2. `hr.invoice.management.unlink()` rejects deletion, including sudo/RPC calls. Use Cancel for unpaid invoices; settled invoices remain auditable. The pre-existing UI/ACL may still show Delete, but the model refuses it.
3. Approved quotation approval metadata, Sent/Approved/Rejected quotation deletion, and direct quotation line create/write/delete after leaving Draft are protected at the ORM layer.
4. Direct invoice line changes are rejected once money is recorded, including legacy paid amounts.

No existing records are modified by the source installer. Installing the module in **LOCAL Odoo** creates the SQL constraint. Existing duplicate invoice numbers would prevent the uniqueness constraint from being established: check the Odoo installation logs and database constraint rather than assuming a successful button means it was created. Back up the LOCAL database before installing.

No historical payment ledger rows are generated; no invoices or quotations are rewritten by this addon. No new website routes, dashboards or report changes.

## Tests after installation

- Create two Draft invoices using the existing portal; verify consecutive unique INV numbers.
- Verify old INV0001..INV0007 remain and invoice/payment balances unchanged.
- From an Approved quotation, verify its lines cannot be edited through backend APIs; normal Draft quotation line editing still works.
- Verify records cannot be deleted (test only on a disposable new Draft invoice).
- Confirm existing invoice conversion, partial-payment and overdue workflows still function.
- Verify PostgreSQL has the `hr_invoice_management_blimp_unique_invoice_number` constraint using the local database admin tools, if accessible.

**Never run Phase 4A on LIVE before backup, validation, and explicit approval.**
