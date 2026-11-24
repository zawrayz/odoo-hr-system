BLIMP LOCAL Payment Bank/Cash Cheque UI V1
==========================================

LOCAL Odoo 19 only. Separate frontend-only addon. No changes to existing models,
controllers, invoice data, payment ledger/history, database schema, or LIVE.

The visible Payment Type dropdown contains Bank and Cash. Bank opens a second
Bank Payment Method selection: Bank Transfer or Cheque. Cheque immediately opens
an accessible centered dialog for bank name, account title, cheque number,
cheque date, and optional branch. All required fields are checked client-side.
The original payment method remains the source of truth for the backend POST.

The visible Reference box is hidden but the existing reference backend field is
kept for compatibility. On cheque payments, bank details are saved as a labeled
single-line summary in the EXISTING reference field. The Payment Ledger's
Reference column remains unchanged and may display that summary. For Bank
Transfer and Cash, the reference field is blank.

SECURITY NOTE: Details are recorded as plain text in the existing payment
reference field, visible to administrators with payment access. Do not enter
full bank account numbers, IBANs, personal IDs, or other unnecessary secrets.
For separately searchable banking fields, a later model + controller migration
would be required. Backend independently validates existing payment amount,
status and method; new cheque-specific required fields are enforced in UI only.

Install: guarded installer -> restart LOCAL Odoo -> Update Apps List -> Install
BLIMP Invoice Payment UI — Bank / Cash & Cheque Details. Ctrl+Shift+R afterwards.

Manual QA:
1. Existing invoice with balance: choose Cash; Bank choices disappear; record
   a small payment, check ledger method Cash and balance changed correctly.
2. Create new draft/sent invoice (or use disposable test invoice): choose Bank
   then Bank Transfer; no cheque dialog; method persists as Bank Transfer.
3. Choose Bank -> Cheque: modal opens, required inputs enforced, Cancel reverts
   method selection, Save stores summary, Record Payment persists Cheque and
   bank summary in ledger, amount/balance and history unchanged beyond payment.
4. Check paid invoice has no Record Payment form; existing ledger displays.
5. No Reference input appears in the Record Payment form.
6. Run all tests on disposable LOCAL invoice only; never alter real payments.
