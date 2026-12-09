from datetime import date
from odoo import http
from odoo.http import request
from odoo.exceptions import ValidationError
from odoo.addons.portal.controllers.portal import CustomerPortal
from werkzeug.exceptions import Forbidden, NotFound


PAGE = '/my/hr/admin/attendances/configuration'


def _positive_id(value):
    value = str(value or '')
    if not value.isascii() or not value.isdigit() or len(value) > 10 or int(value) < 1:
        raise ValidationError('Invalid record selection.')
    return int(value)


def _parse_date(value):
    if not value:
        return False
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError('Invalid date format.')
    return parsed


class BlimpAttendanceConfiguration(CustomerPortal):

    def _blimp_require_attendance_manager(self):
        user = request.env.user
        if not user.has_group('base.group_user') or not user.has_group('hr.group_hr_manager'):
            raise Forbidden()

    @http.route(PAGE, type='http', auth='user', website=True, methods=['GET'])
    def blimp_attendance_configuration(self, employee_id=None, edit_id=None, saved=None, error=None, **kwargs):
        self._blimp_require_attendance_manager()
        assignments = request.env['blimp.attendance.assignment']
        today = assignments._blimp_pakistan_today()
        employees = request.env['hr.employee'].search([('active', '=', True), ('company_id', 'in', request.env.companies.ids)], order='name, id')
        selected = employees.browse()
        editing = assignments.browse()
        try:
            if employee_id:
                selected = employees.filtered(lambda employee: employee.id == _positive_id(employee_id))
                if not selected:
                    raise NotFound()
            if edit_id:
                editing = assignments.search([('id', '=', _positive_id(edit_id)), ('employee_id', 'in', employees.ids), ('date_from', '>=', today)], limit=1)
                if not editing:
                    raise NotFound()
                selected = editing.employee_id
        except ValidationError:
            raise NotFound()
        domain = [('employee_id', 'in', selected.ids if selected else employees.ids)]
        records = assignments.search(domain, order='date_from desc, id desc', limit=101)
        from ..models.attendance_engine import MANAGEMENT_EMPLOYEE_NAMES, MANAGEMENT_EMPLOYEE_START_DATES, MANAGEMENT_ATTENDANCE_START
        legacy = {}
        legacy_env = request.env['hr.employee'].sudo().with_context(active_test=False)
        employee_ids = set(employees.ids)
        for name in MANAGEMENT_EMPLOYEE_NAMES:
            emp = legacy_env.search([('name', '=ilike', name)], limit=1)
            if emp.id in employee_ids:
                start = MANAGEMENT_EMPLOYEE_START_DATES.get(name, MANAGEMENT_ATTENDANCE_START)
                legacy[emp.id] = min(start, legacy.get(emp.id, start))
        current = {}
        upcoming = {}
        for rule in assignments.search([('employee_id', 'in', employees.ids), ('date_from', '<=', today)], order='date_from desc, id desc'):
            current.setdefault(rule.employee_id.id, rule)
        for rule in assignments.search([('employee_id', 'in', employees.ids), ('date_from', '>', today)], order='date_from, id'):
            upcoming.setdefault(rule.employee_id.id, rule.date_from)
        settings = []
        for emp in employees:
            rule = current.get(emp.id)
            if rule and rule.date_to and rule.date_to < today:
                rule = False
            start = legacy.get(emp.id)
            if start and emp.joining_date:
                start = max(start, emp.joining_date)
            if rule:
                mode, code, origin, start, end = rule.mode, rule.attendance_code, 'Configured', rule.date_from, rule.date_to
            elif start and start <= today:
                mode, code, origin, end = 'automatic', 'P', 'Management', False
            else:
                mode, code, origin, start, end = 'manual', False, 'Default', False, False
            eligible = (not emp.joining_date or emp.joining_date <= today) and (not emp.last_working_date or today <= emp.last_working_date)
            settings.append({'employee': emp, 'mode': mode, 'code': code, 'origin': origin, 'start': start, 'end': end, 'next': upcoming.get(emp.id), 'eligible': eligible})
        values = self._prepare_portal_layout_values()
        values['employee_settings'] = settings
        values.update({'employees': employees, 'selected_employee': selected, 'editing': editing, 'assignments': records[:100], 'more_assignments': len(records) > 100, 'attendance_codes': assignments._selection_attendance_codes(), 'today': today, 'saved': saved == '1', 'error': error == '1', 'page_name': 'attendance_configuration'})
        response = request.render('blimp_attendance_automation.attendance_configuration_page', values)
        response.headers['Cache-Control'] = 'private, no-store'
        return response

    @http.route(PAGE + '/save', type='http', auth='user', website=True, methods=['POST'], csrf=True)
    def blimp_attendance_configuration_save(self, **post):
        self._blimp_require_attendance_manager()
        assignments = request.env['blimp.attendance.assignment']
        try:
            employee_id = _positive_id(post.get('employee_id'))
            employee = request.env['hr.employee'].search([('id', '=', employee_id), ('active', '=', True), ('company_id', 'in', request.env.companies.ids)], limit=1)
            if not employee:
                raise Forbidden()
            today = assignments._blimp_pakistan_today()
            mode = post.get('mode')
            if mode not in ('manual', 'automatic'):
                raise ValidationError('Invalid attendance mode.')
            start = _parse_date(post.get('date_from')) or today
            if start < today:
                raise ValidationError('Starting date cannot be in the past.')
            end = _parse_date(post.get('date_to')) if mode == 'automatic' else False
            code = post.get('attendance_code') if mode == 'automatic' else False
            if mode == 'automatic' and code not in dict(assignments._selection_attendance_codes()):
                raise ValidationError('Invalid attendance status.')
            if end and end < start:
                raise ValidationError('Invalid date range.')
            vals = {'mode': mode, 'attendance_code': code, 'date_from': start, 'date_to': end}
            with request.env.cr.savepoint():
                if post.get('assignment_id'):
                    rule = assignments.search([('id', '=', _positive_id(post.get('assignment_id'))), ('employee_id', '=', employee.id), ('date_from', '>=', today)], limit=1)
                    if not rule:
                        raise Forbidden()
                else:
                    rule = assignments.search([('employee_id', '=', employee.id), ('date_from', '=', start)], limit=1)
                if rule:
                    rule.write(vals)
                else:
                    assignments.create(dict(vals, employee_id=employee.id))
            return request.redirect(PAGE + '?employee_id=' + str(employee.id) + '&saved=1')
        except (ValidationError, ValueError, TypeError):
            return request.redirect(PAGE + '?error=1')
