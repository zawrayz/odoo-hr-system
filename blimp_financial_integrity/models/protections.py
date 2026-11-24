"""Phase 4A: fail-safe ORM safeguards for BLIMP's existing invoice/quotation models.

This addon has no portal templates, routes, migrations, or direct data rewrites.
Odoo 19's models.Constraint creates the database uniqueness rule on install.
"""

from odoo import api, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools.float_utils import float_compare


class BlimpProtectedInvoice(models.Model):
    _inherit = 'hr.invoice.management'

    # Odoo 19 SQL constraint, not the old _sql_constraints API.
    # PostgreSQL enforces uniqueness even if a caller bypasses the Odoo ORM.
    _blimp_unique_invoice_number = models.Constraint(
        'UNIQUE(invoice_number)',
        'Invoice numbers must be unique. An invoice with this number already exists.',
    )

    @api.model_create_multi
    def create(self, vals_list):
        # Serialize ordinary auto-number allocations, including multi-create.
        # An explicit invoice number is still protected by the SQL constraint.
        vals_list = [dict(vals) for vals in vals_list]
        if any(not vals.get('invoice_number') or vals.get('invoice_number') == 'New'
               for vals in vals_list):
            # Transaction-level advisory lock: released automatically on commit/rollback.
            self.env.cr.execute('SELECT pg_advisory_xact_lock(%s, %s)', (42190, 4001))
            # Retain the existing INV0001/INV0002... numbering convention.
            numbers = self.sudo().search([
                ('invoice_number', 'like', 'INV%'),
            ]).mapped('invoice_number')
            reserved = {str(n) for n in numbers if n}
            reserved.update(str(vals['invoice_number']) for vals in vals_list
                            if vals.get('invoice_number') not in (None, '', False, 'New'))
            current_max = 0
            for number in reserved:
                if number.startswith('INV') and number[3:].isdigit():
                    current_max = max(current_max, int(number[3:]))
            for vals in vals_list:
                if not vals.get('invoice_number') or vals.get('invoice_number') == 'New':
                    current_max += 1
                    candidate = 'INV%04d' % current_max
                    while candidate in reserved:
                        current_max += 1
                        candidate = 'INV%04d' % current_max
                    vals['invoice_number'] = candidate
                    reserved.add(candidate)
        return super().create(vals_list)

    def write(self, vals):
        if 'invoice_number' in vals:
            for invoice in self:
                if vals['invoice_number'] != invoice.invoice_number:
                    raise UserError('Issued invoice numbers cannot be changed.')
        return super().write(vals)

    def unlink(self):
        # The existing manager ACL permits unlink, but the model rejects it even
        # from sudo/RPC to prevent financial records from disappearing.
        if self:
            raise UserError(
                'Financial invoices cannot be deleted. Use the existing Cancel '
                'action for an unpaid invoice; payment records must remain auditable.'
            )
        return super().unlink()


class BlimpProtectedInvoiceLine(models.Model):
    _inherit = 'hr.invoice.management.line'

    @staticmethod
    def _has_received_money(invoice):
        if not invoice:
            return False
        if invoice.payment_ids:
            return True
        return float_compare(
            invoice.amount_paid or 0.0, 0.0,
            precision_rounding=invoice.currency_id.rounding or 0.01,
        ) > 0

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('invoice_id'):
                invoice = self.env['hr.invoice.management'].browse(vals['invoice_id']).exists()
                if self._has_received_money(invoice):
                    raise UserError('Cannot add items after an invoice has received a payment.')
        return super().create(vals_list)

    def write(self, vals):
        for line in self:
            if self._has_received_money(line.invoice_id):
                raise UserError('Invoice item lines are locked after a payment is received.')
        if vals.get('invoice_id'):
            new_invoice = self.env['hr.invoice.management'].browse(vals['invoice_id']).exists()
            if self._has_received_money(new_invoice):
                raise UserError('Cannot move an item into an invoice that has received a payment.')
        return super().write(vals)

    def unlink(self):
        for line in self:
            if self._has_received_money(line.invoice_id):
                raise UserError('Invoice item lines cannot be deleted after payment.')
        return super().unlink()


class BlimpProtectedQuotation(models.Model):
    _inherit = 'blimp.quotation'

    def write(self, vals):
        # Base quotation already locks business fields in Sent/Approved/Rejected.
        # Also protect approval provenance and one2many/history commands after approval.
        protected_approval_fields = {'approved_by', 'approved_at', 'history_ids'}
        if protected_approval_fields.intersection(vals):
            for quotation in self:
                if quotation.state == 'approved':
                    raise UserError('An approved quotation and its approval metadata cannot be edited.')
        return super().write(vals)

    def unlink(self):
        for quotation in self:
            if quotation.state != 'draft':
                raise UserError(
                    'Sent, Approved and Rejected quotations cannot be deleted. '
                    'Only Draft quotations may be removed.'
                )
        return super().unlink()


class BlimpProtectedQuotationLine(models.Model):
    _inherit = 'blimp.quotation.line'

    @staticmethod
    def _ensure_draft(quotation):
        if quotation and quotation.state != 'draft':
            raise UserError(
                'Quotation lines are locked after a quotation is sent. '
                'Only Draft quotations can have their items modified.'
            )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('quotation_id'):
                quotation = self.env['blimp.quotation'].browse(vals['quotation_id']).exists()
                self._ensure_draft(quotation)
        return super().create(vals_list)

    def write(self, vals):
        for line in self:
            self._ensure_draft(line.quotation_id)
        if vals.get('quotation_id'):
            quotation = self.env['blimp.quotation'].browse(vals['quotation_id']).exists()
            self._ensure_draft(quotation)
        return super().write(vals)

    def unlink(self):
        for line in self:
            self._ensure_draft(line.quotation_id)
        return super().unlink()
