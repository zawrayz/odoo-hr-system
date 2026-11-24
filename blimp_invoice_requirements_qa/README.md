BLIMP Phase 4C — Final Requirements Display + Quality Assurance
=================================================================
LOCAL Odoo 19 only. No LIVE, GitHub, direct database modifications, or base-module rewrites.

Installed addon: blimp_invoice_requirements_qa
Dependencies: invoice base, invoice payment, overdue dashboard, financial integrity.

WHAT CHANGES
- Add 'Amount Paid' between Total and Balance in the existing invoice portal table.
- Format amount paid as Rs. 1,050.00 and preserve one-line number display.
- Preserve the existing invoice pagination, search, filters, dashboard, sorting,
  invoice state calculation, and Excel export.
- Fix the empty-table colspan for the additional column.
- Absolutely no new models, controller routes, scheduled actions or database rewrite.

AFTER INSTALLATION
- Open http://localhost:8069/my/hr/admin/invoices (Ctrl+Shift+R).
- Confirm Total | Amount Paid | Balance for INV0006 and INV0007.
- Check mobile/narrow-screen horizontal scrolling to Actions.
- Test paid, draft, client, date filters and Download Excel still work.

READ-ONLY DB CHECK (after installing)
- Run BLIMP_Phase4C_LOCAL_QA_readonly.py via your Odoo 19 shell using
  --shell-file with --database=odoo19_dev; the script does not write records.
- SQL checks verify unique quotation/invoice numbers, presence of unique DB
  constraints, linked clients, approved quotation audit metadata, and source link.
- It reports legacy missing client links and payment anomalies; this does not
  mean those records are safe to discard.

MANUAL TESTS (DO NOT REUSE PAID OR APPROVED PRODUCTION RECORDS)
1. Quotation rejected-flow test: use the portal to create a new LOCAL test quote
   with one line, mark it Sent, then Reject. Confirm status 'Rejected', no
   'Generate Invoice' button and no new linked invoice. Attempting to convert
   through the server-side model should be refused (model guard in Phase 2B).
2. Client maintenance: Odoo backend -> Invoice Clients (existing model and
   action). Edit a new/unused test client (contact person, address, NTN, email,
   phone), save, revisit and verify. Check that selecting it on a quotation
   links the correct client. The QA checker verifies the required fields/view.
3. Quotation uniqueness: inspect QA report's DB uniqueness constraint. Existing
   QT numbers must be unique. Creating future quotes should allocate successive
   sequence numbers; *do not* run concurrency tests against customer records.
4. Approval audit: on QT00001 verify Approved by/time, history entry, and its
   generated invoice INV0006. QA checker also verifies underlying records.

KNOWN DATA ISSUE
- Two old LOCAL Draft test invoices have amount_paid=45000 but total=1.05.
  The displayed paid column will faithfully show the stored value. Those legacy
  records require separate reconciliation and should not be copied to LIVE as
  genuine customer data.
