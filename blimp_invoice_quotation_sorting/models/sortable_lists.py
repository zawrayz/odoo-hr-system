"""Restrict sort overrides to the two HR admin list GET endpoints.

No database columns, model writes, schema changes or global ordering changes.
The existing controller performs filtering and pagination; overriding `search`
changes the *query order* before limit/offset are applied.
"""
from odoo import api, models
from odoo.http import request


class BlimpInvoiceSortable(models.Model):
    _inherit = 'hr.invoice.management'

    @api.model
    def search(self, domain, offset=0, limit=None, order=None):
        requested_order = None
        try:
            httprequest = request.httprequest
            if httprequest.method == 'GET' and httprequest.path.rstrip('/') == '/my/hr/admin/invoices':
                key = httprequest.args.get('sort')
                direction = httprequest.args.get('dir')
                column = {
                    'number': 'invoice_number',
                    'date': 'issue_date',
                    'due': 'due_date',
                }.get(key)
                if column and direction in ('asc', 'desc'):
                    requested_order = '%s %s, id %s' % (column, direction, direction)
        except (AttributeError, RuntimeError):
            # Background jobs / Odoo shell have no HTTP request.
            pass
        return super().search(domain, offset=offset, limit=limit,
                              order=requested_order or order)


class BlimpQuotationSortable(models.Model):
    _inherit = 'blimp.quotation'

    @api.model
    def search(self, domain, offset=0, limit=None, order=None):
        requested_order = None
        try:
            httprequest = request.httprequest
            if httprequest.method == 'GET' and httprequest.path.rstrip('/') == '/my/hr/admin/quotations':
                key = httprequest.args.get('sort')
                direction = httprequest.args.get('dir')
                column = {
                    'number': 'quotation_number',
                    'date': 'quotation_date',
                }.get(key)
                if column and direction in ('asc', 'desc'):
                    requested_order = '%s %s, id %s' % (column, direction, direction)
        except (AttributeError, RuntimeError):
            pass
        return super().search(domain, offset=offset, limit=limit,
                              order=requested_order or order)
