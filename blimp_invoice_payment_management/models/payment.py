"""BLIMP invoice partial-payment ledger. No destructive migration of legacy invoices.

Phase 3A deliberately does not automate overdue/Late state. That is Phase 3B.
"""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.float_utils import float_compare


class BlimpInvoicePaymentExtension(models.Model):
    _inherit = 'hr.invoice.management'

    state = fields.Selection(
        selection_add=[('partial', 'Partially Paid')],
        ondelete={'partial': 'set default'},
    )

    payment_ids = fields.One2many(
        'blimp.invoice.payment', 'invoice_id', string='Recorded Payments', readonly=True,
    )
    recorded_payment_total = fields.Monetary(
        compute='_compute_payment_breakdown', currency_field='currency_id',
        string='Payments Recorded in New Ledger',
    )
    opening_paid_amount = fields.Monetary(
        compute='_compute_payment_breakdown', currency_field='currency_id',
        string='Paid Before Payment Ledger',
    )

    @api.depends('payment_ids.amount', 'payment_ids.state', 'amount_paid')
    def _compute_payment_breakdown(self):
        for invoice in self:
            new_total = round(sum(invoice.payment_ids.filtered(lambda p: p.state == 'active').mapped('amount')), 2)
            invoice.recorded_payment_total = new_total
            invoice.opening_paid_amount = round(max((invoice.amount_paid or 0.0) - new_total, 0.0), 2)

    def _payment_rounding(self):
        self.ensure_one()
        return self.currency_id.rounding or 0.01

    def write(self, vals):
        # Once payments are in an immutable ledger, no direct balance edits.
        # Existing invoice portal's Edit sends amount_paid unchanged: allow that.
        if not self.env.context.get('blimp_payment_entry'):
            if 'amount_paid' in vals:
                for invoice in self:
                    if invoice.payment_ids and float_compare(
                        float(vals['amount_paid'] or 0.0), invoice.amount_paid,
                        precision_rounding=invoice._payment_rounding(),
                    ) != 0:
                        raise UserError('Paid amount is ledger-controlled. Record a payment instead.')
            if set(vals).intersection({
                'line_ids', 'sales_tax_percent', 'apply_discount', 'discount_mode',
                'discount_manual_amount', 'discount_percentage', 'currency_id',
            }):
                for invoice in self:
                    if invoice.payment_ids:
                        raise UserError('Invoice pricing cannot change after a recorded payment.')
        result = super().write(vals)
        for invoice in self:
            if float_compare(
                invoice.amount_paid, invoice.amount_total,
                precision_rounding=invoice._payment_rounding(),
            ) > 0:
                raise ValidationError('Total paid cannot exceed invoice total.')
        return result

    def action_mark_paid(self):
        """Keep legacy Mark Paid action auditable rather than silently modifying paid."""
        for invoice in self:
            if invoice.state == 'cancelled':
                raise UserError('Cancelled invoices cannot receive payments.')
            if invoice.state == 'paid':
                continue
            if float_compare(invoice.amount_due, 0.0, precision_rounding=invoice._payment_rounding()) <= 0:
                invoice.with_context(skip_invoice_history=True).write({'state': 'paid'})
                continue
            self.env['blimp.invoice.payment'].create({
                'invoice_id': invoice.id,
                'amount': invoice.amount_due,
                'payment_date': fields.Date.context_today(invoice),
                'payment_method': 'other',
                'reference': 'Marked Paid (legacy action)',
                'note': 'Full balance recorded through the existing Mark Paid action.',
            })

    def action_reset_draft(self):
        for invoice in self:
            if invoice.payment_ids or invoice.amount_paid > 0:
                raise UserError('Cannot reset an invoice with paid amounts. Do not erase payment history.')
        return super().action_reset_draft()

    def action_cancel(self):
        for invoice in self:
            if invoice.payment_ids or invoice.amount_paid > 0:
                raise UserError('Cannot cancel a paid/part-paid invoice without a refund or reversal workflow.')
        return super().action_cancel()


class BlimpInvoicePayment(models.Model):
    _name = 'blimp.invoice.payment'
    _description = 'BLIMP Invoice Payment (Immutable Ledger)'
    _order = 'payment_date desc, id desc'

    state = fields.Selection(
        [('active', 'Active'), ('cancelled', 'Cancelled'), ('deleted', 'Deleted')],
        default='active', required=True, index=True, readonly=True, string='Ledger Status',
    )
    cancelled_at = fields.Datetime(readonly=True, string='Cancelled At')
    cancelled_by = fields.Many2one('res.users', readonly=True, string='Cancelled By')
    deleted_at = fields.Datetime(readonly=True, string='Deleted At')
    deleted_by = fields.Many2one('res.users', readonly=True, string='Deleted By')

    invoice_id = fields.Many2one(
        'hr.invoice.management', required=True, string='Invoice',
        ondelete='restrict', index=True, readonly=True,
    )
    payment_date = fields.Date(string='Payment Date', required=True, default=fields.Date.context_today, readonly=True)
    amount = fields.Monetary(string='Received Amount', required=True, currency_field='currency_id', readonly=True)
    currency_id = fields.Many2one('res.currency', related='invoice_id.currency_id', store=True, readonly=True)
    payment_method = fields.Selection(
        [('bank', 'Bank Transfer'), ('cash', 'Cash'), ('cheque', 'Cheque'), ('other', 'Other')],
        string='Method', required=True, readonly=True, default='bank',
    )
    reference = fields.Char(string='Payment Reference', readonly=True)
    payment_method_label = fields.Char(string='Method Label', compute='_compute_method_label')

    @api.depends('payment_method')
    def _compute_method_label(self):
        labels = dict(self._fields['payment_method'].selection)
        for record in self:
            record.payment_method_label = labels.get(record.payment_method, '-')

    note = fields.Char(string='Note', readonly=True)
    recorded_by = fields.Many2one('res.users', string='Recorded By', default=lambda self: self.env.user, readonly=True)
    recorded_at = fields.Datetime(string='Recorded At', default=fields.Datetime.now, readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.user.has_group('hr.group_hr_manager'):
            raise AccessError('Only HR managers may record invoice payments.')
        created = self.browse()
        for vals in vals_list:
            invoice_id = int(vals.get('invoice_id') or 0)
            if not invoice_id:
                raise ValidationError('Invoice is required.')
            # PostgreSQL row-level lock: concurrent requests cannot overpay.
            self.env.cr.execute(
                'SELECT id FROM hr_invoice_management WHERE id = %s FOR UPDATE', (invoice_id,),
            )
            invoice = self.env['hr.invoice.management'].browse(invoice_id).exists()
            if not invoice:
                raise ValidationError('Invoice not found.')
            invoice.invalidate_recordset(['amount_paid', 'amount_due', 'state'])
            if invoice.state in ('cancelled', 'paid'):
                raise UserError('This invoice is cancelled or already fully paid.')
            if invoice.state == 'draft':
                raise UserError('Mark the invoice as Sent before recording a payment.')
            amount = float(vals.get('amount') or 0.0)
            rounding = invoice._payment_rounding()
            if float_compare(amount, 0.0, precision_rounding=rounding) <= 0:
                raise ValidationError('Payment amount must be positive.')
            if float_compare(amount, invoice.amount_due, precision_rounding=rounding) > 0:
                raise ValidationError('Payment amount exceeds the outstanding balance.')
            try:
                payment_date = fields.Date.to_date(vals.get('payment_date')) or fields.Date.context_today(invoice)
            except (ValueError, TypeError):
                raise ValidationError('Enter a valid payment date.')
            if payment_date > fields.Date.context_today(invoice):
                raise ValidationError('Payment date cannot be in the future.')
            vals = dict(vals)
            if vals.get('state', 'active') != 'active' or any(
                key in vals for key in ('cancelled_by', 'cancelled_at', 'deleted_by', 'deleted_at')
            ):
                raise ValidationError('Cancellation and deletion metadata cannot be supplied when creating a payment.')
            vals['state'] = 'active'
            vals['payment_date'] = payment_date
            vals['recorded_by'] = self.env.user.id
            vals['recorded_at'] = fields.Datetime.now()
            if vals.get('payment_method') not in ('bank', 'cash', 'cheque', 'other'):
                raise ValidationError('Choose a valid payment method.')
            payment = super().create([vals])
            updated_paid = round(invoice.amount_paid + amount, 2)
            new_state = 'paid' if float_compare(
                updated_paid, invoice.amount_total, precision_rounding=rounding,
            ) >= 0 else 'partial'
            invoice.with_context(blimp_payment_entry=True, skip_invoice_history=True).write({
                'amount_paid': updated_paid, 'state': new_state,
            })
            summary = 'Payment of Rs. %.2f (%s)' % (amount, dict(self._fields['payment_method'].selection)[payment.payment_method])
            if payment.reference:
                summary += ' — ref: %s' % payment.reference
            invoice._add_history('updated', summary + '. Outstanding balance: Rs. %.2f.' % invoice.amount_due)
            created |= payment
        return created

    def _blimp_cancel_ledger_payment(self):
        """Reverse one recorded payment atomically, retaining the original ledger entry."""
        self.ensure_one()
        if not self.env.user.has_group('hr.group_hr_manager'):
            raise AccessError('Only HR managers may cancel invoice payments.')
        invoice = self.invoice_id
        # Match the acquisition order in create(): invoice row first, payment row second.
        self.env.cr.execute('SELECT id FROM hr_invoice_management WHERE id = %s FOR UPDATE', (invoice.id,))
        self.env.cr.execute('SELECT id FROM blimp_invoice_payment WHERE id = %s FOR UPDATE', (self.id,))
        self.invalidate_recordset(['state', 'amount'])
        invoice.invalidate_recordset(['amount_paid', 'amount_due', 'state'])
        if self.state != 'active':
            raise UserError('Only active payments can be cancelled.')
        rounding = invoice._payment_rounding()
        if float_compare(invoice.amount_paid, self.amount, precision_rounding=rounding) < 0:
            raise ValidationError('Invoice paid amount is below this payment. Review the data before reversal.')
        updated_paid = round(invoice.amount_paid - self.amount, 2)
        if abs(updated_paid) < rounding / 2:
            updated_paid = 0.0
        # Do not bypass the immutable write() method generally: only this
        # manager-verified action uses the parent ORM implementation.
        super(BlimpInvoicePayment, self).write({
            'state': 'cancelled',
            'cancelled_by': self.env.user.id,
            'cancelled_at': fields.Datetime.now(),
        })
        state = ('paid' if float_compare(updated_paid, invoice.amount_total,
                                       precision_rounding=rounding) >= 0
                 else 'partial' if float_compare(updated_paid, 0.0,
                                                 precision_rounding=rounding) > 0
                 else 'sent')
        invoice.with_context(blimp_payment_entry=True, skip_invoice_history=True).write({
            'amount_paid': updated_paid, 'state': state,
        })
        # The Phase 3B invoice write() recalculates Late automatically.
        invoice._add_history('updated',
                             'Ledger payment #%s cancelled: Rs. %.2f (%s). Reversed by %s. Balance: Rs. %.2f.' % (
                                 self.id, self.amount, self.payment_method_label,
                                 self.env.user.name, invoice.amount_due))

    def action_cancel_payment(self):
        for payment in self:
            payment._blimp_cancel_ledger_payment()
        return True

    def action_delete_payment(self):
        """Soft-delete only; never unlink/erase money-movement provenance."""
        for payment in self:
            if not payment.env.user.has_group('hr.group_hr_manager'):
                raise AccessError('Only HR managers may delete ledger entries.')
            if payment.state == 'active':
                payment._blimp_cancel_ledger_payment()
            payment.invalidate_recordset(['state'])
            if payment.state != 'cancelled':
                raise UserError('Only active or cancelled payments can be deleted.')
            # Payment remains queryable as Deleted by an auditor, with the full
            # amount, reference and provenance intact. No double reversal.
            super(BlimpInvoicePayment, payment).write({
                'state': 'deleted',
                'deleted_by': payment.env.user.id,
                'deleted_at': fields.Datetime.now(),
            })
            payment.invoice_id._add_history('updated',
                'Ledger payment #%s removed from active display by %s (audit record retained).'
                % (payment.id, payment.env.user.name))
        return True

    def write(self, vals):
        raise UserError('Recorded payments are immutable. Use a separate reversal workflow if required.')

    def unlink(self):
        raise UserError('Recorded payments cannot be deleted.')
