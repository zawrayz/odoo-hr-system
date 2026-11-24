# BLIMP Quotation -> Invoice Bridge — Phase 2B

Separate Odoo 19 addon. Depends on the existing, installed `blimp_quotation_management`
and `hr_invoice_management` addons. Does not replace or edit their source.

## Workflow

Approved quotation -> Generate Invoice (POST, manager-only, CSRF) -> Draft invoice,
with source quotation reference and copied client, item lines, quantities, rates,
company/currency, tax, discounts, and quotation terms. The invoice retains the
existing BLIMP payment-instruction default. Issue and due dates initially default
to conversion date; due date may be edited through existing Invoice Management.

An approved quotation generates at most one invoice (row lock + SQL uniqueness).
Rejected, Sent and Draft quotations cannot be converted. The invoice links back to
its quotation in the portal, backend and PDF. Manual invoice creation is unchanged.

## Install LOCAL

1. Preview with the supplied `BLIMP_Quotation_Phase2B_LOCAL_installer.py`.
2. Apply to copy only the new bridge addon.
3. Restart LOCAL `odoo-server-19.0`.
4. Update Apps List, then install **BLIMP Approved Quotation to Invoice**.
5. Test quotation `QT00001`: Generate Invoice once, verify items/totals and link,
   repeat click/revisit only opens existing invoice, verify rejected cannot convert.

## Safety

No GitHub push or LIVE deployment. Installer does not change database. Odoo module
installation changes LOCAL DB schema by adding a nullable quotation link on invoices.
Runtime behavior must be validated on your LOCAL Odoo instance.
