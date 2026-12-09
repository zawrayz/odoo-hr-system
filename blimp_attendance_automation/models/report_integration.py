from odoo import api, fields, models
from psycopg2.errors import UniqueViolation
from odoo.service.model import ConcurrencyError
from .attendance_engine import _blimp_scheduled_code, _blimp_is_attendance_duplicate


class HrAttendanceRegisterLine(models.Model):
    _inherit = 'hr.attendance.register.line'

    @api.model
    def create_or_update_attendance_line(self, employee, attendance_date, attendance_code, fiscal_year_label=False, month_label=False, source='manual', notes=False):
        try:
            with self.env.cr.savepoint():
                if source == 'daily_work_report' and employee and attendance_date:
                    day = fields.Date.to_date(attendance_date)
                    assignment_env = self.env['blimp.attendance.assignment'].sudo()
                    rule = assignment_env._blimp_effective_assignment(employee, day)
                    eligible = employee.active or bool(employee.last_working_date and day <= employee.last_working_date)
                    eligible = eligible and (not employee.joining_date or day >= employee.joining_date) and (not employee.last_working_date or day <= employee.last_working_date)
                    if rule and rule.mode == 'automatic' and eligible and day <= assignment_env._blimp_pakistan_today():
                        existing = self.search([('employee_id', '=', employee.id), ('attendance_date', '=', day)], limit=1)
                        if existing:
                            return existing, 'unchanged'
                        code = _blimp_scheduled_code(day, rule, False)
                        if code:
                            return super().create_or_update_attendance_line(employee=employee, attendance_date=day, attendance_code=code, fiscal_year_label=self._management_fiscal_year_label(day), month_label=day.strftime(chr(37) + 'B ' + chr(37) + 'Y'), source='manual', notes='Automatically assigned from attendance configuration ID {}.'.format(rule.id))
                return super().create_or_update_attendance_line(employee=employee, attendance_date=attendance_date, attendance_code=attendance_code, fiscal_year_label=fiscal_year_label, month_label=month_label, source=source, notes=notes)
        except UniqueViolation as exc:
            if not _blimp_is_attendance_duplicate(exc):
                raise
            raise ConcurrencyError('Concurrent attendance insertion; retry the transaction.') from exc
