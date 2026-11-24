"""Phase 3B issued-invoice overdue state: safe around Phase 3A payment ledger."""

from odoo import api, fields, models
from odoo.tools.float_utils import float_compare


class BlimpInvoiceOverdue(models.Model):
    _inherit = 'hr.invoice.management'

    state = fields.Selection(
        selection_add=[('late', 'Late')],
        ondelete={'late': 'set default'},
    )

    @api.model
    def _blimp_today(self):
        # Accounts are issued in Pakistan; keep cron/portal overdue cutoffs consistent.
        return fields.Date.context_today(self.with_context(tz='Asia/Karachi'))

    def _blimp_apply_overdue_state(self, today=None):
        """Reconcile only issued, unpaid invoices, or ones previously marked Late."""
        today = today or self._blimp_today()
        for invoice in self:
            if invoice.state in ('draft', 'cancelled', 'paid'):
                continue
            if invoice.state not in ('sent', 'partial', 'late'):
                continue

            is_unpaid = float_compare(
                invoice.amount_due, 0.0,
                precision_rounding=invoice.currency_id.rounding or 0.01,
            ) > 0
            should_be_late = bool(is_unpaid and invoice.due_date and invoice.due_date < today)
            if should_be_late and invoice.state != 'late':
                invoice.with_context(
                    blimp_overdue_sync=True, skip_invoice_history=True,
                ).write({'state': 'late'})
                invoice._add_history('updated', 'Invoice became Late after its due date.')
            elif invoice.state == 'late' and not should_be_late:
                if not is_unpaid:
                    next_state = 'paid'
                elif float_compare(
                    invoice.amount_paid, 0.0,
                    precision_rounding=invoice.currency_id.rounding or 0.01,
                ) > 0:
                    next_state = 'partial'
                else:
                    next_state = 'sent'
                invoice.with_context(
                    blimp_overdue_sync=True, skip_invoice_history=True,
                ).write({'state': next_state})
                invoice._add_history('updated', 'Invoice Late status cleared: %s.' % next_state)

    @api.model
    def _blimp_refresh_overdue(self, limit=500):
        """Refresh due invoices on portal access and via scheduled action.

        Searches only candidates that can change, without modifying Draft/Paid/Cancelled.
        No legacy payment records are created.
        """
        Invoice = self.sudo()
        today = Invoice._blimp_today()
        new_late = Invoice.search([
            ('state', 'in', ('sent', 'partial')),
            ('due_date', '<', today),
            ('amount_due', '>', 0.005),
        ], limit=limit)
        new_late._blimp_apply_overdue_state(today=today)
        old_late = Invoice.search([
            ('state', '=', 'late'),
            '|', ('due_date', '>=', today), ('amount_due', '<=', 0.005),
        ], limit=limit)
        old_late._blimp_apply_overdue_state(today=today)
        return len(new_late) + len(old_late)

    def write(self, vals):
        result = super().write(vals)
        if not self.env.context.get('blimp_overdue_sync'):
            relevant = {
                'due_date', 'state', 'amount_paid', 'line_ids',
                'sales_tax_percent', 'apply_discount', 'discount_mode',
                'discount_manual_amount', 'discount_percentage',
            }
            if relevant.intersection(vals):
                self._blimp_apply_overdue_state()
        return result
