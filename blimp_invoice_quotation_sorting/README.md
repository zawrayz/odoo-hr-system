# BLIMP sortable invoice & quotation headers

LOCAL Odoo 19 addon. Invoice # / Issue Date / Due Date, and Quotation # / Date
headings become clickable. Click once for descending; again for ascending.
Arrows indicate direction. Sorting is performed by the ORM query **before**
existing pagination/limit/offset and filtered domain. URLs preserve filters and
page links preserve sorting (no changes to existing controllers or QWeb sources).

## Safety
- Whitelisted query options only: `sort=number|date|due`, `dir=asc|desc`.
- Scope limited to GET `/my/hr/admin/invoices` and `/my/hr/admin/quotations`.
- No new database tables or data updates, no changes to saved invoice/quotation records.
- Does not sort payment records or report downloads; no change to other Odoo views.
- The original default sort (usually latest date first) is preserved until user clicks.
- Sorting numbers is lexicographic based on the stored, zero-padded identifier;
  historical custom numbers may appear grouped alphabetically.

## Test after installing
1. Open `/my/hr/admin/invoices`, click **Invoice #**: ▼ descending; click again: ▲ ascending.
2. Click **Issue Date**, then **Due Date** and repeat direction toggles.
3. On invoice list, use a status/client/date filter, sort, go to page 2 and back.
4. Open `/my/hr/admin/quotations`, click **Quotation #** or **Date** twice.
5. Existing row links, payment statuses, dashboard cards and Excel export must work.
6. Refresh with Ctrl+Shift+R after installation.

## Installation
Copy the module into your LOCAL custom addons root with the guarded installer,
restart LOCAL Odoo service, update Apps List, install **BLIMP Invoice & Quotation Sortable Lists**.
No existing module needs a source patch. Not deployed to LIVE.
