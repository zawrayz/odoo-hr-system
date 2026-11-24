"""Phase 2B: quotation -> invoice, one-time conversion, source-linked."""
from odoo import fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.float_utils import float_compare


class BlimpInvoiceOrigin(models.Model):
    _inherit = 'hr.invoice.management'

    quotation_id = fields.Many2one(
        'blimp.quotation',
        string='Source Quotation',
        readonly=True,
        copy=False,
        index=True,
        ondelete='restrict',
        help='The approved quotation from which this invoice was created.',
    )

    # NULL is allowed for manually created invoices; every quotation is
    # eligible for a maximum of one linked invoice.
    _unique_source_quotation = models.Constraint(
        'unique(quotation_id)',
        'This quotation already has an invoice.',
    )


class BlimpQuotationInvoiceConversion(models.Model):
    _inherit = 'blimp.quotation'

    invoice_ids = fields.One2many(
        'hr.invoice.management', 'quotation_id', string='Generated Invoice(s)',
        readonly=True,
    )

    def action_generate_invoice(self):
        """Copy approved quotation values to an independent draft invoice.

        All checks and writes occur in the same transaction. Row locking and
        a SQL uniqueness constraint prevent duplicate invoices from retries.
        """
        self.ensure_one()
        if not self.env.user.has_group('hr.group_hr_manager'):
            raise AccessError('Only HR managers may generate invoices.')

        # Serialize simultaneous conversion attempts for this quotation.
        self.env.cr.execute(
            'SELECT id FROM blimp_quotation WHERE id = %s FOR UPDATE',
            (self.id,),
        )
        self.invalidate_recordset(['state'])
        if self.state != 'approved':
            raise UserError('Only Approved quotations can generate invoices.')

        Invoice = self.env['hr.invoice.management'].sudo()
        existing = Invoice.search([('quotation_id', '=', self.id)], limit=1)
        if existing:
            return existing

        if not self.line_ids:
            raise UserError('Cannot invoice a quotation without items.')
        if not self.client_id:
            raise UserError('Quotation must have a client.')

        payment_notes = Invoice.default_get(['notes']).get('notes') or ''
        if self.notes:
            extra = ('Quotation %s terms / notes:\n%s' % (
                self.quotation_number, self.notes,
            ))
            payment_notes = (payment_notes.rstrip() + '\n\n' + extra).strip()

        vals = {
            'quotation_id': self.id,
            'client_id': self.client_id.id,
            'client_name': self.client_id.name,
            'subject': self.subject,
            'issue_date': fields.Date.context_today(self),
            'due_date': fields.Date.context_today(self),
            'company_id': self.company_id.id,
            'currency_id': self.currency_id.id,
            'sales_tax_percent': self.sales_tax_percent,
            'apply_discount': self.apply_discount,
            'discount_mode': self.discount_mode,
            'discount_manual_amount': self.discount_manual_amount,
            'discount_percentage': self.discount_percentage,
            'amount_paid': 0.0,
            'state': 'draft',
            'notes': payment_notes,
            'line_ids': [(0, 0, {
                'item_type': line.item_type,
                'description': line.description,
                'quantity': line.quantity,
                'unit_price': line.unit_price,
            }) for line in self.line_ids],
        }
        invoice = Invoice.with_company(self.company_id).create(vals)
        if float_compare(
            invoice.amount_total,
            self.amount_total,
            precision_rounding=self.currency_id.rounding or 0.01,
        ) != 0:
            raise UserError(
                'Quotation and invoice totals do not match. No invoice was saved.'
            )

        # Copy supporting files into this invoice, retaining private access.
        # Use independent attachment objects, not foreign record links.
        for source in self.attachment_ids:
            if source.type != 'binary':
                continue
            clone = self.env['ir.attachment'].sudo().create({
                'name': source.name,
                'type': 'binary',
                'datas': source.datas,
                'mimetype': source.mimetype or 'application/octet-stream',
                'res_model': 'hr.invoice.management',
                'res_id': invoice.id,
                'public': False,
            })
            invoice.sudo().with_context(skip_invoice_history=True).write({
                'attachment_ids': [(4, clone.id)],
            })

        # Existing quotation history supports the 'updated' action;
        # the description explicitly records conversion and invoice number.
        self._add_history(
            'updated',
            'Invoice %s generated from Approved quotation %s.' % (
                invoice.invoice_number, self.quotation_number,
            ),
        )
        return invoice
