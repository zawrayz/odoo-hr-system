"""HR-manager-only portal payment entry and expanded status filter."""
from werkzeug.urls import url_encode

from odoo import fields, http
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.http import request
from odoo.addons.hr_invoice_management.controllers.portal import HrInvoicePortal


class BlimpInvoicePaymentPortal(HrInvoicePortal):
    STATUS_OPTIONS = HrInvoicePortal.STATUS_OPTIONS + [('partial', 'Partially Paid')]

    @http.route('/my/hr/admin/invoices', type='http', auth='user', website=True)
    def admin_invoices(self, **kwargs):
        # Reuse existing list, paginator and XLSX logic with expanded status options.
        return super().admin_invoices(**kwargs)

    @http.route(
        '/my/hr/admin/invoices/<int:invoice_id>/record-payment',
        type='http', auth='user', website=True, methods=['POST'], csrf=True,
    )
    def admin_invoice_record_payment(self, invoice_id, **post):
        if not request.env.user.has_group('hr.group_hr_manager'):
            return request.redirect('/my/hr')
        back = '/my/hr/admin/invoices/%s' % invoice_id
        try:
            invoice = request.env['hr.invoice.management'].sudo().browse(invoice_id).exists()
            if not invoice:
                return request.redirect('/my/hr/admin/invoices?error=Invoice+not+found')
            raw = (post.get('amount') or '').strip()
            if not raw:
                raise ValidationError('Enter the payment amount.')
            try:
                amount = float(raw.replace(',', ''))
            except (ValueError, TypeError):
                raise ValidationError('Enter a valid payment amount.')
            request.env['blimp.invoice.payment'].sudo().create({
                'invoice_id': invoice.id,
                'amount': amount,
                'payment_date': post.get('payment_date') or fields.Date.context_today(invoice),
                'payment_method': post.get('payment_method') or 'bank',
                'reference': (post.get('reference') or '').strip()[:140],
                'note': (post.get('note') or '').strip()[:250],
            })
            return request.redirect(back + '?' + url_encode({'success': 'Payment recorded successfully.'}))
        except (UserError, ValidationError, AccessError) as exc:
            return request.redirect(back + '?' + url_encode({'error': str(exc)}))

    @http.route(
        '/my/hr/admin/invoices/<int:invoice_id>/ledger/<int:payment_id>/<string:operation>',
        type='http', auth='user', website=True, methods=['POST'], csrf=True,
    )
    def admin_invoice_ledger_action(self, invoice_id, payment_id, operation, **post):
        if not request.env.user.has_group('hr.group_hr_manager'):
            return request.redirect('/my/hr')
        back = '/my/hr/admin/invoices/%s' % invoice_id
        try:
            expected = {'cancel': 'CANCEL', 'delete': 'DELETE'}
            if operation not in expected or post.get('confirmation') != expected[operation]:
                raise ValidationError('The requested ledger operation was not confirmed.')
            invoice = request.env['hr.invoice.management'].sudo().browse(invoice_id).exists()
            payment = request.env['blimp.invoice.payment'].sudo().browse(payment_id).exists()
            if not invoice or not payment or payment.invoice_id.id != invoice.id:
                raise ValidationError('Payment not found on this invoice.')
            # Critical: catching errors for a friendly redirect must never commit
            # a partially completed reversal/deletion.  Savepoint rolls it back.
            with request.env.cr.savepoint():
                if operation == 'cancel':
                    payment.action_cancel_payment()
                    message = 'Payment cancelled; invoice balance recalculated.'
                else:
                    payment.action_delete_payment()
                    message = 'Payment removed from active ledger; audit history retained.'
            return request.redirect(back + '?' + url_encode({'success': message}))
        except (UserError, ValidationError, AccessError) as exc:
            return request.redirect(back + '?' + url_encode({'error': str(exc)}))
