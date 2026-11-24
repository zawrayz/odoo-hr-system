"""Manager-only quotation portal. No invoice or payment records are modified."""
from datetime import datetime, timedelta
from math import ceil

from odoo import fields, http
from odoo.exceptions import UserError, ValidationError
from odoo.http import request
from odoo.addons.hr_invoice_management.controllers.document_upload import (
    read_uploads, save_uploads, private_file_response,
)
from markupsafe import escape
import base64
import logging
import re
from werkzeug.urls import url_encode

_logger = logging.getLogger(__name__)


class _BlimpEmailPreviewRollback(Exception):
    """Intentional rollback of preview-only status changes."""


class BlimpQuotationPortal(http.Controller):
    STATUS_OPTIONS = [('draft', 'Draft'), ('sent', 'Sent'),
                      ('approved', 'Approved'), ('rejected', 'Rejected')]
    ITEM_TYPES = [('service', 'Service'), ('product', 'Product'), ('other', 'Other')]

    def _allowed(self):
        return request.env.user.has_group('hr.group_hr_manager')

    def _invoice_style_url(self, **params):
        return '/my/hr/admin/quotations' + ('?' + url_encode(params) if params else '')

    def _quote(self, quotation_id):
        return request.env['blimp.quotation'].sudo().browse(quotation_id).exists()

    def _parse_date(self, s):
        try:
            return datetime.strptime(str(s or ''), '%Y-%m-%d').date()
        except (TypeError, ValueError):
            return None

    def _number(self, s, name, minimum=None, maximum=None):
        try:
            value = float(str(s or '0').replace(',', '').strip())
        except (TypeError, ValueError):
            raise ValueError(f'{name} must be a number.')
        if value != value or value in (float('inf'), float('-inf')):
            raise ValueError(f'{name} must be a finite number.')
        if minimum is not None and value < minimum:
            raise ValueError(f'{name} must be at least {minimum}.')
        if maximum is not None and value > maximum:
            raise ValueError(f'{name} cannot exceed {maximum}.')
        return value

    def _form_values(self, quote=None, post=None):
        if post is not None:
            return {
                'client_id': post.get('client_id') or '',
                'subject': post.get('subject') or '',
                'quotation_date': post.get('quotation_date') or '',
                'sales_tax_percent': post.get('sales_tax_percent') or '0',
                'apply_discount': post.get('apply_discount') == 'on',
                'discount_mode': post.get('discount_mode') or 'manual',
                'discount_manual_amount': post.get('discount_manual_amount') or '0',
                'discount_percentage': post.get('discount_percentage') or '0',
                'notes': post.get('notes') or '',
            }
        if quote:
            return {
                'client_id': quote.client_id.id,
                'subject': quote.subject,
                'quotation_date': str(quote.quotation_date),
                'sales_tax_percent': quote.sales_tax_percent,
                'apply_discount': quote.apply_discount,
                'discount_mode': quote.discount_mode,
                'discount_manual_amount': quote.discount_manual_amount,
                'discount_percentage': quote.discount_percentage,
                'notes': quote.notes or '',
            }
        return {
            'client_id': '', 'subject': '',
            'quotation_date': str(fields.Date.context_today(request.env.user)),
            'sales_tax_percent': 5.0, 'apply_discount': False,
            'discount_mode': 'manual', 'discount_manual_amount': 0.0,
            'discount_percentage': 0.0, 'notes': '',
        }

    def _form_lines(self, quote=None, post=None):
        result = []
        if post is not None:
            for i in range(1, 31):
                description = (post.get('line_description_%s' % i) or '').strip()
                if not description:
                    continue
                result.append({
                    'item_type': post.get('line_item_type_%s' % i) or 'service',
                    'description': description,
                    'quantity': post.get('line_quantity_%s' % i) or '1',
                    'unit_price': post.get('line_unit_price_%s' % i) or '0',
                })
        elif quote:
            for line in quote.line_ids:
                result.append({
                    'item_type': line.item_type, 'description': line.description,
                    'quantity': line.quantity, 'unit_price': line.unit_price,
                })
        return result or [{'item_type': 'service', 'description': '',
                           'quantity': 1.0, 'unit_price': ''}]

    def _read_submission(self, post):
        client_id = post.get('client_id') or ''
        try:
            client_id = int(client_id)
        except (TypeError, ValueError):
            raise ValueError('Select a client.')
        client = request.env['hr.invoice.client'].sudo().search([
            ('id', '=', client_id), ('active', '=', True),
        ], limit=1)
        if not client:
            raise ValueError('Select an active client.')
        subject = (post.get('subject') or '').strip()
        if not subject:
            raise ValueError('Subject is required.')
        dt = self._parse_date(post.get('quotation_date'))
        if not dt:
            raise ValueError('Enter a valid quotation date.')

        lines = []
        for i in range(1, 31):
            description = (post.get('line_description_%s' % i) or '').strip()
            price_text = str(post.get('line_unit_price_%s' % i) or '').strip()
            if not description:
                if price_text:
                    raise ValueError('Item %d has a rate but no description.' % i)
                continue
            item_type = post.get('line_item_type_%s' % i) or 'service'
            if item_type not in dict(self.ITEM_TYPES):
                raise ValueError('Invalid item type on row %d.' % i)
            quantity = self._number(post.get('line_quantity_%s' % i) or '1',
                                    'Quantity on row %d' % i, minimum=0.000001)
            price = self._number(price_text or '0', 'Unit price on row %d' % i,
                                 minimum=0)
            lines.append((0, 0, {
                'item_type': item_type, 'description': description,
                'quantity': quantity, 'unit_price': price,
            }))
        if not lines:
            raise ValueError('Add at least one quotation item with a description.')

        mode = post.get('discount_mode') or 'manual'
        if mode not in ('manual', 'percentage'):
            raise ValueError('Invalid discount type.')
        discount_active = post.get('apply_discount') == 'on'
        manual = self._number(post.get('discount_manual_amount'), 'Manual discount', minimum=0)
        percentage = self._number(post.get('discount_percentage'), 'Discount percentage',
                                  minimum=0, maximum=100)
        vals = {
            'client_id': client.id,
            'subject': subject,
            'quotation_date': dt,
            'sales_tax_percent': self._number(post.get('sales_tax_percent'), 'Sales tax', minimum=0),
            'apply_discount': discount_active,
            'discount_mode': mode,
            'discount_manual_amount': manual if discount_active else 0.0,
            'discount_percentage': percentage if discount_active else 0.0,
            'notes': (post.get('notes') or '').strip(),
            'line_ids': lines,
        }
        return vals

    def _form_page(self, mode, quote=None, post=None, error=''):
        values = {
            'current_page': 'admin_quotations', 'is_hr_manager': True,
            'mode': mode, 'quote': quote or False,
            'form_action': ('/my/hr/admin/quotations/create' if mode == 'create'
                            else '/my/hr/admin/quotations/%s/edit' % quote.id),
            'form_values': self._form_values(quote, post),
            'line_rows': self._form_lines(quote, post),
            'clients': request.env['hr.invoice.client'].sudo().search([
                ('active', '=', True),
            ], order='name asc'),
            'item_types': self.ITEM_TYPES,
            'error_message': error,
            'new_client_id': request.params.get('new_client_id') or '',
        }
        if values['new_client_id'] and post is None:
            values['form_values']['client_id'] = values['new_client_id']
        return request.render('blimp_quotation_management.portal_quotation_form', values)

    @http.route('/my/hr/admin/quotations', type='http', auth='user', website=True)
    def list_quotations(self, **kwargs):
        if not self._allowed():
            return request.redirect('/my/hr')
        state = (kwargs.get('state') or '').strip()
        month = (kwargs.get('month') or '').strip()
        search = (kwargs.get('search') or '').strip()
        domain = []
        if state in dict(self.STATUS_OPTIONS):
            domain.append(('state', '=', state))
        try:
            start = datetime.strptime(month, '%Y-%m').date().replace(day=1)
            end = (start.replace(day=28) + timedelta(days=4)).replace(day=1)
            domain.extend([('quotation_date', '>=', start), ('quotation_date', '<', end)])
        except (TypeError, ValueError):
            pass
        if search:
            domain += ['|', '|', ('quotation_number', 'ilike', search),
                       ('client_id.name', 'ilike', search), ('subject', 'ilike', search)]
        qs = request.env['blimp.quotation'].sudo()
        total = qs.search_count(domain)
        try:
            page = max(int(kwargs.get('page') or 1), 1)
        except (TypeError, ValueError):
            page = 1
        page_count = max(ceil(total / 12), 1)
        page = min(page, page_count)
        quotations = qs.search(domain, limit=12, offset=(page-1)*12,
                               order='quotation_date desc, id desc')
        params = {k: v for k, v in [('state', state), ('month', month), ('search', search)] if v}
        values = {
            'current_page': 'admin_quotations', 'is_hr_manager': True,
            'quotations': quotations, 'total_count': total, 'page': page,
            'total_pages': page_count, 'shown_start': (page-1)*12+1 if total else 0,
            'shown_end': min(page*12, total),
            'status_options': self.STATUS_OPTIONS,
            'state_filter': state, 'month_filter': month, 'search_filter': search,
            'prev_url': self._invoice_style_url(**dict(params, page=page-1)) if page>1 else '',
            'next_url': self._invoice_style_url(**dict(params, page=page+1)) if page<page_count else '',
        }
        return request.render('blimp_quotation_management.portal_quotation_list', values)

    @http.route('/my/hr/admin/quotations/create', type='http', auth='user',
                website=True, methods=['GET', 'POST'])
    def create_quotation(self, **post):
        if not self._allowed():
            return request.redirect('/my/hr')
        if request.httprequest.method == 'POST':
            try:
                vals = self._read_submission(post)
                uploads = read_uploads()
                with request.env.cr.savepoint():
                    rec = request.env['blimp.quotation'].sudo().create(vals)
                    save_uploads(rec, uploads)
            except (ValueError, UserError, ValidationError) as exc:
                return self._form_page('create', post=post, error=str(exc))
            return request.redirect('/my/hr/admin/quotations/%s' % rec.id)
        return self._form_page('create')

    @http.route('/my/hr/admin/quotations/<int:quotation_id>', type='http',
                auth='user', website=True)
    def quotation_detail(self, quotation_id, **kwargs):
        if not self._allowed():
            return request.redirect('/my/hr')
        rec = self._quote(quotation_id)
        if not rec:
            return request.redirect('/my/hr/admin/quotations')
        return request.render('blimp_quotation_management.portal_quotation_detail', {
            'current_page': 'admin_quotations', 'is_hr_manager': True, 'quote': rec,
            'success_message': kwargs.get('success') or '',
            'error_message': kwargs.get('error') or '',
        })

    @http.route('/my/hr/admin/quotations/<int:quotation_id>/edit', type='http',
                auth='user', website=True, methods=['GET', 'POST'])
    def edit_quotation(self, quotation_id, **post):
        if not self._allowed():
            return request.redirect('/my/hr')
        rec = self._quote(quotation_id)
        if not rec:
            return request.redirect('/my/hr/admin/quotations')
        if rec.state != 'draft':
            return request.redirect('/my/hr/admin/quotations/%s?error=Only Draft quotations can be edited.' % rec.id)
        if request.httprequest.method == 'POST':
            try:
                vals = self._read_submission(post)
                uploads = read_uploads()
                vals['line_ids'] = [(5, 0, 0)] + vals['line_ids']
                with request.env.cr.savepoint():
                    rec.write(vals)
                    save_uploads(rec, uploads)
            except (ValueError, UserError, ValidationError) as exc:
                return self._form_page('edit', quote=rec, post=post, error=str(exc))
            return request.redirect('/my/hr/admin/quotations/%s' % rec.id)
        return self._form_page('edit', quote=rec)

    @http.route('/my/hr/admin/quotations/<int:quotation_id>/documents/<int:attachment_id>',
                type='http', auth='user', website=True, methods=['GET'])
    def quotation_document(self, quotation_id, attachment_id, **kwargs):
        if not self._allowed():
            return request.not_found()
        rec = self._quote(quotation_id)
        if not rec:
            return request.not_found()
        return private_file_response(rec, attachment_id)

    def _email_compose_page(self, rec, post=None, error_message=''):
        """Review/edit the message without sending email or modifying the quote."""
        values = post if post is not None else {}
        recipient = (rec.client_id.email or '').strip()
        sender = (request.env.company.email or request.env.user.email or '').strip()
        defaults = {
            'recipient': recipient,
            'sender': sender,
            'subject': 'Quotation %s - %s' % (rec.quotation_number, rec.subject),
            'message': ('Hello,\n\nPlease find attached quotation %s for %s.\n\nRegards,\nBLIMP'
                        % (rec.quotation_number, rec.subject)),
        }
        if post is not None:
            for key in ('recipient', 'subject', 'message'):
                if key in values:
                    defaults[key] = values.get(key) or ''
        return request.render('blimp_quotation_management.portal_quotation_email_compose', {
            'quote': rec,
            'current_page': 'admin_quotations',
            'email_values': defaults,
            'error_message': error_message,
        })

    @http.route('/my/hr/admin/quotations/<int:quotation_id>/compose-email',
                type='http', auth='user', website=True, methods=['GET'])
    def compose_email(self, quotation_id, **kwargs):
        if not self._allowed():
            return request.not_found()
        rec = self._quote(quotation_id)
        if not rec:
            return request.not_found()
        if rec.state != 'draft':
            return request.redirect('/my/hr/admin/quotations/%s?%s' % (
                rec.id, url_encode({'error': 'Only Draft quotations can be emailed.'})))
        return self._email_compose_page(rec, error_message=kwargs.get('error') or '')

    @http.route('/my/hr/admin/quotations/<int:quotation_id>/preview-email-pdf',
                type='http', auth='user', website=True, methods=['GET'])
    def preview_email_pdf(self, quotation_id, **kwargs):
        if not self._allowed():
            return request.not_found()
        rec = self._quote(quotation_id)
        if not rec:
            return request.not_found()
        if rec.state != 'draft':
            return request.redirect('/my/hr/admin/quotations/%s?%s' % (
                rec.id, url_encode({'error': 'Only Draft quotations can be previewed for email.'})))
        # The real emailed PDF renders after action_mark_sent(). Simulate that
        # status inside a savepoint and ALWAYS roll it back before responding.
        # No quotation status/history/attachment changes persist from preview.
        try:
            with request.env.cr.savepoint():
                rec.action_mark_sent()
                pdf, pdf_format = request.env['ir.actions.report'].sudo()._render_qweb_pdf(
                    'blimp_quotation_management.report_quotation_document', res_ids=[rec.id])
                if pdf_format != 'pdf' or not pdf or not pdf.startswith(b'%PDF-'):
                    raise UserError('Quotation PDF preview failed.')
                raise _BlimpEmailPreviewRollback(pdf)
        except _BlimpEmailPreviewRollback as preview:
            pdf = preview.args[0]
        except Exception:
            _logger.exception('BLIMP quotation PDF preview failed for quote %s', rec.id)
            return request.redirect('/my/hr/admin/quotations/%s/compose-email?%s' % (
                rec.id, url_encode({'error': 'Unable to preview PDF; nothing was sent.'})))
        return request.make_response(pdf, headers=[
            ('Content-Type', 'application/pdf'),
            ('Content-Disposition', 'inline; filename="Quotation-%s.pdf"' % rec.quotation_number),
            ('Cache-Control', 'private, no-store'),
            ('X-Content-Type-Options', 'nosniff'),
        ])

    @http.route('/my/hr/admin/quotations/<int:quotation_id>/send-pdf',
                type='http', auth='user', website=True, methods=['POST'], csrf=True)
    def send_pdf(self, quotation_id, **post):
        if not self._allowed():
            return request.redirect('/my/hr')
        rec = self._quote(quotation_id)
        if not rec:
            return request.not_found()
        # Serialize concurrent Send clicks before SMTP delivery; preserve the
        # existing one-email-per-draft behavior.
        request.env.cr.execute('SELECT id FROM blimp_quotation WHERE id = %s FOR UPDATE', (rec.id,))
        rec.invalidate_recordset(['state'])
        if rec.state != 'draft':
            return request.redirect('/my/hr/admin/quotations/%s?%s' % (
                rec.id, url_encode({'error': 'Only Draft quotations can be sent.'})))
        if post.get('confirm_send') != '1':
            return self._email_compose_page(rec, post=post,
                error_message='Review the email and click Send Email to confirm.')
        recipient = (post.get('recipient') or '').strip()
        subject = (post.get('subject') or '').strip()
        message = (post.get('message') or '').strip()
        sender = (request.env.company.email or request.env.user.email or '').strip()
        # Exactly one well-formed recipient. Refuse multi-recipient separators,
        # control characters and header injection; never trust client inputs.
        if not re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", recipient) or len(recipient) > 254:
            return self._email_compose_page(rec, post=post,
                error_message='Enter exactly one valid recipient email address.')
        if not sender or '@' not in sender:
            return self._email_compose_page(rec, post=post,
                error_message='Configure the company sender email address first.')
        if not subject or len(subject) > 200 or any(c in subject for c in ('\r', '\n')):
            return self._email_compose_page(rec, post=post,
                error_message='Enter a subject of at most 200 characters without line breaks.')
        if not message or len(message) > 10000 or '\x00' in message:
            return self._email_compose_page(rec, post=post,
                error_message='Enter a message of at most 10,000 characters.')
        safe_body = '<p>%s</p>' % '<br/>'.join(str(escape(line)) for line in message.splitlines())
        try:
            # As before, PDF generation and Odoo writes roll back if SMTP fails;
            # never auto-retry because the remote server may have accepted it.
            with request.env.cr.savepoint():
                rec.action_mark_sent()
                pdf, pdf_format = request.env['ir.actions.report'].sudo()._render_qweb_pdf(
                    'blimp_quotation_management.report_quotation_document', res_ids=[rec.id])
                if pdf_format != 'pdf' or not pdf or not pdf.startswith(b'%PDF-'):
                    raise UserError('Quotation PDF rendering failed. Nothing was sent.')
                pdf_attachment = request.env['ir.attachment'].sudo().create({
                    'name': 'Quotation-%s.pdf' % rec.quotation_number,
                    'type': 'binary', 'datas': base64.b64encode(pdf).decode('ascii'),
                    'res_model': 'blimp.quotation', 'res_id': rec.id,
                    'mimetype': 'application/pdf', 'public': False,
                })
                mail = request.env['mail.mail'].sudo().create({
                    'subject': subject,
                    'email_from': sender, 'email_to': recipient,
                    'body_html': safe_body,
                    'attachment_ids': [(4, pdf_attachment.id)],
                    'auto_delete': False,
                })
                mail.send(raise_exception=True)
                mail.invalidate_recordset(['state'])
                if mail.state != 'sent':
                    raise UserError('Odoo could not confirm that the email was sent.')
                rec._add_history('sent', 'Quotation PDF emailed to %s.' % recipient)
        except Exception:
            _logger.exception('BLIMP quotation PDF email operation failed for quote %s', rec.id)
            # SMTP may have succeeded even if DB did not confirm it. Do not
            # assume failure means it is safe to retry automatically.
            return request.redirect('/my/hr/admin/quotations/%s?%s' % (
                rec.id, url_encode({'error': 'PDF/email was not confirmed. Check outgoing mail logs and recipient delivery before retrying.'})))
        return request.redirect('/my/hr/admin/quotations/%s?success=pdf-sent' % rec.id)

    @http.route('/my/hr/admin/quotations/<int:quotation_id>/<string:action>',
                type='http', auth='user', website=True, methods=['POST'])
    def quotation_action(self, quotation_id, action, **post):
        if not self._allowed():
            return request.redirect('/my/hr')
        rec = self._quote(quotation_id)
        if not rec:
            return request.redirect('/my/hr/admin/quotations')
        actions = {
            'mark-sent': 'action_mark_sent', 'approve': 'action_approve',
            'reject': 'action_reject', 'reset-draft': 'action_reset_draft',
        }
        if action not in actions:
            return request.not_found()
        try:
            getattr(rec, actions[action])()
        except (UserError, ValidationError) as exc:
            # Use local flash-text query, not an untrusted redirect URL.
            return request.redirect('/my/hr/admin/quotations/%s?%s' % (
                rec.id, url_encode({'error': str(exc)})))
        return request.redirect('/my/hr/admin/quotations/%s?success=%s' % (rec.id, action))
