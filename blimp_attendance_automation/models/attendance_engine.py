from collections import defaultdict
from datetime import datetime, timedelta
import logging

from odoo import api, models
from odoo.exceptions import AccessError
from odoo.addons.hr_attendance_register_import.models.management_auto_attendance import (
    MANAGEMENT_ATTENDANCE_START, MANAGEMENT_EARLIEST_START,
    MANAGEMENT_EMPLOYEE_NAMES, MANAGEMENT_EMPLOYEE_START_DATES,
    PAKISTAN_TIMEZONE,
)
from psycopg2.errors import UniqueViolation

_logger = logging.getLogger(__name__)


def _blimp_is_attendance_duplicate(exc):
    return exc.diag.table_name == 'hr_attendance_register_line' and exc.diag.constraint_name == 'hr_attendance_register_line_unique_employee_attendance_date'


def _blimp_scheduled_code(day, rule, legacy_start):
    if rule and (not rule.date_to or day <= rule.date_to):
        if rule.mode == 'manual':
            return False
        return 'H' if day.weekday() >= 5 else rule.attendance_code
    if legacy_start and day >= legacy_start:
        return 'H' if day.weekday() >= 5 else 'P'
    return False


class HrAttendanceRegisterLine(models.Model):
    _inherit = 'hr.attendance.register.line'

    _unique_employee_attendance_date = models.Constraint(
        'unique(employee_id, attendance_date)',
        'Attendance already exists for this employee on this date.',
    )

    @api.model
    def cron_fill_management_attendance(self):
        if not self.env.su:
            raise AccessError('Automatic attendance requires the system scheduler.')
        final_date = datetime.now(PAKISTAN_TIMEZONE).date() - timedelta(days=1)
        employee_env = self.env['hr.employee'].with_context(active_test=False)
        assignments = self.env['blimp.attendance.assignment'].search([('date_from', '<=', final_date)], order='employee_id, date_from, id')
        rules_by_employee = defaultdict(list)
        for rule in assignments:
            rules_by_employee[rule.employee_id.id].append(rule)
        result = {'created': 0, 'existing': 0, 'employees': 0, 'missing_employees': [], 'skipped_inactive_without_date': [], 'start_date': min([MANAGEMENT_EARLIEST_START] + assignments.mapped('date_from')), 'final_date': final_date}
        legacy_starts = {}
        for name in MANAGEMENT_EMPLOYEE_NAMES:
            employee = employee_env.search([('name', '=ilike', name)], limit=1)
            if not employee:
                result['missing_employees'].append(name)
                continue
            start = MANAGEMENT_EMPLOYEE_START_DATES.get(name, MANAGEMENT_ATTENDANCE_START)
            legacy_starts[employee.id] = min(start, legacy_starts.get(employee.id, start))
        employee_ids = sorted(set(legacy_starts) | set(rules_by_employee))
        for employee in employee_env.browse(employee_ids).exists():
            if not employee.active and not employee.last_working_date:
                result['skipped_inactive_without_date'].append(employee.name)
                continue
            legacy_start = legacy_starts.get(employee.id)
            rules = rules_by_employee.get(employee.id, [])
            starts = ([legacy_start] if legacy_start else []) + ([rules[0].date_from] if rules else [])
            start = min(starts)
            if employee.joining_date:
                start = max(start, employee.joining_date)
            end = min(final_date, employee.last_working_date) if employee.last_working_date else final_date
            if start > end:
                continue
            result['employees'] += 1
            existing = set(self.search([('employee_id', '=', employee.id), ('attendance_date', '>=', start), ('attendance_date', '<=', end)]).mapped('attendance_date'))
            day = start
            rule_index = 0
            rule = False
            pending = []
            while day <= end:
                while rule_index < len(rules) and rules[rule_index].date_from <= day:
                    rule = rules[rule_index]
                    rule_index += 1
                code = _blimp_scheduled_code(day, rule, legacy_start)
                if code and day in existing:
                    result['existing'] += 1
                elif code:
                    configured = rule and rule.mode == 'automatic' and (not rule.date_to or day <= rule.date_to)
                    note = 'Automatically generated from attendance configuration ID {}.'.format(rule.id) if configured else 'Automatically generated for management attendance after completion of the day.'
                    pending.append({'employee_id': employee.id, 'attendance_date': day, 'attendance_code': code, 'fiscal_year_label': self._management_fiscal_year_label(day), 'month_label': day.strftime(chr(37) + 'B ' + chr(37) + 'Y'), 'source': 'manual', 'notes': note})
                day += timedelta(days=1)
            if pending:
                created = self._blimp_create_missing_attendance_batch(pending)
                result['created'] += created
                result['existing'] += len(pending) - created
        _logger.info('BLIMP automatic attendance completed: ' + str(result))
        return result

    def _blimp_create_missing_attendance_batch(self, pending):
        try:
            with self.env.cr.savepoint():
                self.create(pending)
            return len(pending)
        except UniqueViolation as exc:
            if not _blimp_is_attendance_duplicate(exc):
                raise
            if len(pending) == 1:
                return 0
        created = 0
        for vals in pending:
            try:
                with self.env.cr.savepoint():
                    self.create(vals)
                created += 1
            except UniqueViolation as exc:
                if not _blimp_is_attendance_duplicate(exc):
                    raise
        return created
