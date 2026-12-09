from datetime import datetime, timedelta, timezone
from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError


class BlimpAttendanceAssignment(models.Model):
    _name = 'blimp.attendance.assignment'
    _description = 'Employee Attendance Configuration'
    _order = 'date_from desc, id desc'
    _rec_name = 'employee_id'

    employee_id = fields.Many2one('hr.employee', required=True, index=True, ondelete='cascade')
    mode = fields.Selection([('manual', 'Manual'), ('automatic', 'Automatic')], required=True, default='manual')
    attendance_code = fields.Selection(selection='_selection_attendance_codes', string='Attendance Status')
    date_from = fields.Date(string='From Date', required=True, index=True, default=lambda self: self._blimp_pakistan_today())
    date_to = fields.Date(string='To Date')

    _unique_employee_start = models.Constraint('unique(employee_id, date_from)', 'An attendance configuration already exists for this employee and starting date.')

    @api.model
    def _blimp_pakistan_today(self):
        return datetime.now(timezone(timedelta(hours=5))).date()

    @api.model
    def _selection_attendance_codes(self):
        return self.env['hr.attendance.register.line'].fields_get(['attendance_code'])['attendance_code']['selection']

    @api.model
    def _blimp_check_manager(self):
        if not self.env.su and not (self.env.user.has_group('base.group_user') and self.env.user.has_group('hr.group_hr_manager')):
            raise AccessError('Attendance configuration requires an HR Manager.')

    @api.model
    def _blimp_check_employee(self, employee_id):
        employee = self.env['hr.employee'].sudo().browse(employee_id).exists() if employee_id else self.env['hr.employee'].browse()
        if not employee or not employee.active:
            raise ValidationError('Select an active employee.')
        if not self.env.su and employee.company_id.id not in self.env.companies.ids:
            raise AccessError('Employee is outside your selected companies.')

    @api.model_create_multi
    def create(self, vals_list):
        self._blimp_check_manager()
        for vals in vals_list:
            if not self.env.su:
                today = self._blimp_pakistan_today()
                start = fields.Date.to_date(vals.get('date_from') or self.default_get(['date_from']).get('date_from') or today)
                if start < today:
                    raise ValidationError('Starting date cannot be in the past.')
            self._blimp_check_employee(vals.get('employee_id') or self.default_get(['employee_id']).get('employee_id'))
        return super().create(vals_list)

    def write(self, vals):
        self._blimp_check_manager()
        self.check_access('write')
        today = self._blimp_pakistan_today()
        if 'employee_id' in vals:
            raise ValidationError('Create a separate configuration for another employee.')
        if any(rec.date_from < today for rec in self):
            raise ValidationError('Preserve configuration history by creating a new effective assignment.')
        if 'date_from' in vals and (not vals['date_from'] or fields.Date.to_date(vals['date_from']) < today):
            raise ValidationError('An edited starting date cannot be in the past.')
        for rec in self:
            self._blimp_check_employee(rec.employee_id.id)
        return super().write(vals)

    @api.constrains('mode', 'attendance_code', 'date_from', 'date_to', 'employee_id')
    def _check_configuration(self):
        valid_codes = dict(self._selection_attendance_codes())
        for rec in self:
            if rec.mode not in ('manual', 'automatic'):
                raise ValidationError('Invalid attendance mode.')
            if rec.attendance_code and rec.attendance_code not in valid_codes:
                raise ValidationError('Invalid attendance status.')
            if rec.mode == 'automatic' and not rec.attendance_code:
                raise ValidationError('Select an automatic attendance status.')
            if rec.mode == 'manual' and (rec.attendance_code or rec.date_to):
                raise ValidationError('Manual mode cannot have an automatic status or ending date.')
            if rec.date_to and rec.date_to < rec.date_from:
                raise ValidationError('Ending date cannot precede starting date.')
            if rec.employee_id.last_working_date and rec.date_from > rec.employee_id.last_working_date:
                raise ValidationError('Starting date cannot follow the final working date.')

    @api.model
    def _blimp_effective_assignment(self, employee, attendance_date):
        rule = self.search([('employee_id', '=', employee.id), ('date_from', '<=', attendance_date)], order='date_from desc, id desc', limit=1)
        if rule and rule.date_to and rule.date_to < attendance_date:
            return self.browse()
        return rule
