"""Manager-only Client Management portal for BLIMP Invoice/Quotation models."""
import re
from math import ceil

from odoo import http
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.http import request
from werkzeug.urls import url_encode


class BlimpClientManagementPortal(http.Controller):
    FIELDS = ('name', 'contact_person', 'address', 'ntn', 'phone', 'email')
    LENGTHS = {'name': 180, 'contact_person': 180, 'address': 1200,
               'ntn': 100, 'phone': 100, 'email': 254}

    def _manager_redirect(self):
        if not request.env.user.has_group('hr.group_hr_manager'):
            return request.redirect('/my/hr')
        return None

    def _clients(self):
        # Access to archived clients is deliberate and manager-only.
        return request.env['hr.invoice.client'].sudo().with_context(active_test=False)

    def _find(self, client_id):
        return self._clients().browse(client_id).exists()

    def _get_form_fields(self, post):
        data = {key: (post.get(key) or '').strip() for key in self.FIELDS}
        if not data['name']:
            return data, 'Client Name is required.'
        for key, value in data.items():
            if len(value) > self.LENGTHS[key]:
                return data, '%s must be at most %d characters.' % (
                    key.replace('_', ' ').title(), self.LENGTHS[key])
        if data['email'] and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', data['email']):
            return data, 'Enter a valid email address or leave Email empty.'
        return data, ''

    def _render_form(self, mode, client=False, data=None, error=''):
        values = dict(data or ({key: (getattr(client, key) or '')
                               for key in self.FIELDS} if client else
                               {key: '' for key in self.FIELDS}))
        return request.render('blimp_client_management_portal.client_form', {
            'current_page': 'admin_clients', 'is_hr_manager': True,
            'mode': mode, 'client': client, 'form_values': values,
            'error': error,
            'form_action': ('/my/hr/admin/clients/create' if mode == 'create'
                            else '/my/hr/admin/clients/%d/edit' % client.id),
        })

    @http.route('/my/hr/admin/clients', type='http', auth='user', website=True,
                methods=['GET'])
    def list_clients(self, **kw):
        guard = self._manager_redirect()
        if guard:
            return guard
        search = (kw.get('search') or '').strip()[:120]
        status = kw.get('status') or 'active'
        if status not in ('active', 'archived', 'all'):
            status = 'active'
        domain = []
        if status != 'all':
            domain.append(('active', '=', status == 'active'))
        if search:
            domain += ['|', '|', '|', '|',
                       ('name', 'ilike', search),
                       ('contact_person', 'ilike', search),
                       ('email', 'ilike', search),
                       ('phone', 'ilike', search),
                       ('ntn', 'ilike', search)]
        Client = self._clients()
        total = Client.search_count(domain)
        per_page = 15
        try:
            page = max(1, int(kw.get('page') or 1))
        except (ValueError, TypeError):
            page = 1
        pages = max(1, ceil(total / per_page))
        page = min(page, pages)
        clients = Client.search(domain, order='name asc,id asc', limit=per_page,
                                offset=(page - 1) * per_page)
        Invoice = request.env['hr.invoice.management'].sudo()
        Quote = request.env['blimp.quotation'].sudo()
        rows = [{'client': c,
                 'invoice_count': Invoice.search_count([('client_id', '=', c.id)]),
                 'quote_count': Quote.search_count([('client_id', '=', c.id)])}
                for c in clients]
        def page_url(number):
            args = {'status': status}
            if search:
                args['search'] = search
            if number > 1:
                args['page'] = number
            return '/my/hr/admin/clients?' + url_encode(args)
        return request.render('blimp_client_management_portal.client_list', {
            'current_page': 'admin_clients', 'is_hr_manager': True,
            'rows': rows, 'total': total, 'page': page, 'pages': pages,
            'prev_url': page_url(page-1) if page > 1 else False,
            'next_url': page_url(page+1) if page < pages else False,
            'status': status, 'search': search,
        })

    @http.route('/my/hr/admin/clients/create', type='http', auth='user', website=True,
                methods=['GET', 'POST'], csrf=True)
    def create_client(self, **post):
        guard = self._manager_redirect()
        if guard:
            return guard
        if request.httprequest.method == 'GET':
            return self._render_form('create')
        data, error = self._get_form_fields(post)
        if not error and self._clients().search_count([('name', '=ilike', data['name'])]):
            error = 'A client with this name already exists. Edit the existing client instead.'
        if error:
            return self._render_form('create', data=data, error=error)
        try:
            client = self._clients().create(dict(data, active=True))
        except (ValidationError, UserError, AccessError) as exc:
            return self._render_form('create', data=data, error=str(exc))
        return request.redirect('/my/hr/admin/clients/%d?success=created' % client.id)

    @http.route('/my/hr/admin/clients/<int:client_id>', type='http', auth='user',
                website=True, methods=['GET'])
    def view_client(self, client_id, **kw):
        guard = self._manager_redirect()
        if guard:
            return guard
        client = self._find(client_id)
        if not client:
            return request.redirect('/my/hr/admin/clients')
        invoices = request.env['hr.invoice.management'].sudo().search(
            [('client_id', '=', client.id)], order='create_date desc,id desc', limit=30)
        quotations = request.env['blimp.quotation'].sudo().search(
            [('client_id', '=', client.id)], order='create_date desc,id desc', limit=30)
        invoice_count = request.env['hr.invoice.management'].sudo().search_count(
            [('client_id', '=', client.id)])
        quotation_count = request.env['blimp.quotation'].sudo().search_count(
            [('client_id', '=', client.id)])
        return request.render('blimp_client_management_portal.client_detail', {
            'current_page': 'admin_clients', 'is_hr_manager': True,
            'client': client, 'invoices': invoices, 'quotations': quotations,
            'invoice_count': invoice_count, 'quotation_count': quotation_count,
            'success': kw.get('success') or '',
        })

    @http.route('/my/hr/admin/clients/<int:client_id>/edit', type='http',
                auth='user', website=True, methods=['GET', 'POST'], csrf=True)
    def edit_client(self, client_id, **post):
        guard = self._manager_redirect()
        if guard:
            return guard
        client = self._find(client_id)
        if not client:
            return request.redirect('/my/hr/admin/clients')
        if request.httprequest.method == 'GET':
            return self._render_form('edit', client=client)
        data, error = self._get_form_fields(post)
        if not error:
            matches = self._clients().search([('name', '=ilike', data['name']),
                                              ('id', '!=', client.id)], limit=1)
            if matches:
                error = 'Another client already uses that name.'
        if error:
            return self._render_form('edit', client=client, data=data, error=error)
        try:
            # Preserve client ID and relationships; no changes to existing invoices/quotes.
            client.write(data)
        except (ValidationError, UserError, AccessError) as exc:
            return self._render_form('edit', client=client, data=data, error=str(exc))
        return request.redirect('/my/hr/admin/clients/%d?success=updated' % client.id)

    @http.route('/my/hr/admin/clients/<int:client_id>/toggle-active', type='http',
                auth='user', website=True, methods=['POST'], csrf=True)
    def toggle_client_active(self, client_id, **post):
        guard = self._manager_redirect()
        if guard:
            return guard
        client = self._find(client_id)
        if not client:
            return request.redirect('/my/hr/admin/clients')
        client.write({'active': not bool(client.active)})
        return request.redirect('/my/hr/admin/clients/%d?success=status' % client.id)
