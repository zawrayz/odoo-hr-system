"""Manager-only dashboard filters; preserves existing invoice/ledger controllers."""

from datetime import timedelta
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

from odoo import fields, http
from odoo.http import request
from odoo.addons.blimp_invoice_payment_management.controllers.portal import BlimpInvoicePaymentPortal


class BlimpInvoiceOverduePortal(BlimpInvoicePaymentPortal):
    STATUS_OPTIONS = BlimpInvoicePaymentPortal.STATUS_OPTIONS + [('late', 'Late')]

    @staticmethod
    def _extra_filters():
        params = request.params
        result = {}
        for key in ('client_id', 'due_filter', 'due_from', 'due_to'):
            value = str(params.get(key) or '').strip()
            if value:
                result[key] = value[:40]
        return result

    def _get_invoice_domain(self, state_filter=None, month_value=None, search_text=None):
        domain = super()._get_invoice_domain(state_filter, month_value, search_text)
        params = self._extra_filters()
        if params.get('client_id'):
            try:
                client_id = int(params['client_id'])
                if client_id > 0:
                    domain.append(('client_id', '=', client_id))
            except (TypeError, ValueError):
                pass
        today = request.env['hr.invoice.management']._blimp_today()
        due_filter = params.get('due_filter')
        if due_filter == 'overdue':
            domain.append(('state', '=', 'late'))
        elif due_filter in ('today', 'upcoming7', 'unpaid'):
            domain.append(('state', 'in', ['sent', 'partial', 'late']))
            if due_filter == 'today':
                domain.append(('due_date', '=', today))
            elif due_filter == 'upcoming7':
                domain.extend([('due_date', '>=', today), ('due_date', '<=', today + timedelta(days=7))])
        for key, operation in [('due_from', '>='), ('due_to', '<=')]:
            if params.get(key):
                try:
                    raw = params[key]
                    # Reject non-canonical inputs to avoid ambiguous date parsing.
                    value = fields.Date.to_date(raw)
                    if value and value.isoformat() == raw:
                        domain.append(('due_date', operation, value))
                except (TypeError, ValueError):
                    pass
        return domain

    def _build_invoice_list_url(self, state_filter='', month_value='', search_text='', page=1):
        url = super()._build_invoice_list_url(state_filter, month_value, search_text, page)
        extras = self._extra_filters()
        if not extras:
            return url
        parsed = urlsplit(url)
        query = list(parse_qsl(parsed.query, keep_blank_values=False)) + list(extras.items())
        return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, urlencode(query), parsed.fragment))

    @http.route('/my/hr/admin/invoices', type='http', auth='user', website=True)
    def admin_invoices(self, **kwargs):
        if not self._is_hr_manager():
            return request.redirect('/my/hr')
        Invoice = request.env['hr.invoice.management'].sudo()
        Invoice._blimp_refresh_overdue()
        response = super().admin_invoices(**kwargs)
        if getattr(response, 'qcontext', None) is not None:
            extras = self._extra_filters()
            states = ('draft', 'sent', 'partial', 'late', 'paid')
            counts = {s: Invoice.search_count([('state', '=', s)]) for s in states}
            # Open exposure excludes Draft (not yet issued) and Paid/Cancelled.
            open_invoices = Invoice.search([('state', 'in', ['sent', 'partial', 'late'])])
            due_total = round(sum(open_invoices.mapped('amount_due')), 2)
            response.qcontext.update({
                'blimp_client_options': request.env['hr.invoice.client'].sudo().search([], order='name asc'),
                'blimp_client_filter': extras.get('client_id', ''),
                'blimp_due_filter': extras.get('due_filter', ''),
                'blimp_due_from': extras.get('due_from', ''),
                'blimp_due_to': extras.get('due_to', ''),
                'blimp_dashboard_counts': counts,
                'blimp_dashboard_due_total': due_total,
            })
            original_url = response.qcontext.get('download_url') or '/my/hr/admin/invoices/download'
            parsed = urlsplit(original_url)
            query = list(parse_qsl(parsed.query, keep_blank_values=False)) + list(extras.items())
            response.qcontext['download_url'] = urlunsplit((
                parsed.scheme, parsed.netloc, parsed.path, urlencode(query), parsed.fragment,
            ))
        return response

    @http.route('/my/hr/admin/invoices/<int:invoice_id>', type='http', auth='user', website=True)
    def admin_invoice_view(self, invoice_id, **kwargs):
        if self._is_hr_manager():
            invoice = request.env['hr.invoice.management'].sudo().browse(invoice_id).exists()
            if invoice:
                invoice._blimp_apply_overdue_state()
        return super().admin_invoice_view(invoice_id, **kwargs)
