"""Manager-only, CSRF-protected one-time conversion from quotation detail."""
from odoo import http
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.http import request
from werkzeug.urls import url_encode


class BlimpQuotationInvoicePortal(http.Controller):

    @http.route(
        '/my/hr/admin/quote-invoice/<int:quotation_id>/create',
        type='http', auth='user', website=True, methods=['POST'], csrf=True,
    )
    def generate_invoice(self, quotation_id, **post):
        if not request.env.user.has_group('hr.group_hr_manager'):
            return request.redirect('/my/hr')

        quote = request.env['blimp.quotation'].browse(quotation_id).exists()
        if not quote:
            return request.not_found()

        try:
            invoice = quote.action_generate_invoice()
        except (AccessError, UserError, ValidationError) as exc:
            return request.redirect(
                '/my/hr/admin/quotations/%s?%s' % (
                    quote.id, url_encode({'error': str(exc)}),
                )
            )

        return request.redirect(
            '/my/hr/admin/invoices/%s?%s' % (
                invoice.id,
                url_encode({'success': 'Invoice created from approved quotation.'}),
            )
        )
