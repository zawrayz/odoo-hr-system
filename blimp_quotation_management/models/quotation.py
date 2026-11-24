"""Quotation lifecycle; phase 2A is deliberately independent of invoice records."""
import base64
from odoo.tools import file_open
from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError


class BlimpQuotation(models.Model):
    _name = 'blimp.quotation'
    _description = 'BLIMP Client Quotation / Estimate'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'quotation_number'
    _order = 'quotation_date desc, id desc'

    def get_blimp_logo_data_uri(self):
        """Use the same approved static logo as the existing invoice report."""
        self.ensure_one()
        try:
            with file_open('hr_invoice_management/static/src/img/blimp_logo.png', 'rb') as logo_file:
                encoded_logo = base64.b64encode(logo_file.read()).decode('utf-8')
            return 'data:image/png;base64,%s' % encoded_logo
        except Exception:
            return False

    _unique_quotation_number = models.Constraint(
        'unique(quotation_number)', 'Quotation numbers must be unique.'
    )

    quotation_number = fields.Char(
        string='Quotation Number', readonly=True, required=True,
        default='New', copy=False, tracking=True,
    )
    client_id = fields.Many2one(
        'hr.invoice.client', string='Client', required=True,
        ondelete='restrict', index=True, tracking=True,
    )
    subject = fields.Char(required=True, tracking=True)
    quotation_date = fields.Date(
        string='Quotation Date', required=True, default=fields.Date.context_today,
        tracking=True,
    )
    state = fields.Selection(
        [('draft', 'Draft'), ('sent', 'Sent'), ('approved', 'Approved'),
         ('rejected', 'Rejected')],
        default='draft', required=True, tracking=True, index=True,
    )
    company_id = fields.Many2one('res.company', required=True,
                                 default=lambda self: self.env.company.id)
    currency_id = fields.Many2one('res.currency', required=True,
                                  default=lambda self: self.env.company.currency_id.id)
    line_ids = fields.One2many('blimp.quotation.line', 'quotation_id',
                               string='Quotation Items')
    sales_tax_percent = fields.Float(string='Sales Tax (%)', default=5.0)
    apply_discount = fields.Boolean(default=False)
    discount_mode = fields.Selection(
        [('manual', 'Manual Amount'), ('percentage', 'Percentage')],
        default='manual', required=True,
    )
    discount_manual_amount = fields.Monetary(currency_field='currency_id', default=0.0)
    discount_percentage = fields.Float(default=0.0)
    amount_gross = fields.Monetary(compute='_compute_amounts', store=True,
                                   currency_field='currency_id')
    amount_discount = fields.Monetary(compute='_compute_amounts', store=True,
                                      currency_field='currency_id')
    amount_net = fields.Monetary(compute='_compute_amounts', store=True,
                                 currency_field='currency_id')
    amount_tax = fields.Monetary(compute='_compute_amounts', store=True,
                                 currency_field='currency_id')
    amount_total = fields.Monetary(compute='_compute_amounts', store=True,
                                   currency_field='currency_id')
    notes = fields.Text(string='Terms / Notes')
    attachment_ids = fields.Many2many(
        'ir.attachment', 'blimp_quotation_attachment_rel',
        'quotation_id', 'attachment_id', string='Documents',
        help='Private quotation supporting files (images and PDF).',
    )
    approved_by = fields.Many2one('res.users', readonly=True, copy=False)
    approved_at = fields.Datetime(readonly=True, copy=False)
    history_ids = fields.One2many('blimp.quotation.history', 'quotation_id',
                                  readonly=True)

    @api.depends('line_ids.amount', 'apply_discount', 'discount_mode',
                 'discount_manual_amount', 'discount_percentage', 'sales_tax_percent')
    def _compute_amounts(self):
        for rec in self:
            gross = sum(rec.line_ids.mapped('amount'))
            discount = 0.0
            if rec.apply_discount:
                if rec.discount_mode == 'percentage':
                    pct = min(max(rec.discount_percentage or 0.0, 0.0), 100.0)
                    discount = gross * pct / 100.0
                else:
                    discount = rec.discount_manual_amount or 0.0
            discount = min(max(discount, 0.0), gross)
            net = gross - discount
            tax = net * max(rec.sales_tax_percent or 0.0, 0.0) / 100.0
            rec.amount_gross = round(gross, 2)
            rec.amount_discount = round(discount, 2)
            rec.amount_net = round(net, 2)
            rec.amount_tax = round(tax, 2)
            rec.amount_total = round(net + tax, 2)

    @api.constrains('sales_tax_percent', 'discount_manual_amount',
                    'discount_percentage', 'apply_discount', 'discount_mode')
    def _validate_amounts(self):
        for rec in self:
            if rec.sales_tax_percent < 0:
                raise ValidationError('Sales tax cannot be negative.')
            if rec.apply_discount:
                if rec.discount_mode == 'manual' and rec.discount_manual_amount < 0:
                    raise ValidationError('Discount cannot be negative.')
                if rec.discount_mode == 'percentage' and not (0 <= rec.discount_percentage <= 100):
                    raise ValidationError('Discount percentage must be between 0 and 100.')

    @api.constrains('line_ids')
    def _check_lines(self):
        for rec in self:
            if not rec.line_ids:
                raise ValidationError('At least one quotation line is required.')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('quotation_number', 'New') == 'New':
                number = self.env['ir.sequence'].sudo().next_by_code('blimp.quotation')
                if not number:
                    raise UserError('Quotation number sequence is not configured.')
                vals['quotation_number'] = number
            # All new quotations begin as drafts; no direct approvals on creation.
            if vals.get('state', 'draft') != 'draft':
                raise UserError('New quotations must begin as Draft.')
        records = super().create(vals_list)
        for rec in records:
            rec._add_history('created', 'Quotation created as Draft.')
        return records

    def write(self, vals):
        protected = {
            'client_id', 'subject', 'quotation_date', 'currency_id',
            'line_ids', 'sales_tax_percent', 'apply_discount',
            'discount_mode', 'discount_manual_amount', 'discount_percentage',
            'notes',
        }
        if protected.intersection(vals):
            for rec in self:
                if rec.state != 'draft':
                    raise UserError('Only Draft quotations can be edited. Reset Sent/Rejected to Draft first.')

        if 'quotation_number' in vals:
            raise UserError('Quotation numbers cannot be edited.')
        if 'state' in vals:
            allowed = {
                'draft': {'sent'},
                'sent': {'approved', 'rejected', 'draft'},
                'rejected': {'draft'},
                'approved': set(),
            }
            for rec in self:
                if vals['state'] not in allowed.get(rec.state, set()):
                    raise UserError('Invalid quotation status transition from %s to %s.' % (rec.state, vals['state']))
        result = super().write(vals)
        if protected.intersection(vals) and not self.env.context.get('skip_quotation_history'):
            for rec in self:
                rec._add_history('updated', 'Draft quotation updated.')
        return result

    def _add_history(self, action, description):
        self.ensure_one()
        self.env['blimp.quotation.history'].sudo().create({
            'quotation_id': self.id,
            'action': action,
            'description': description,
            'user_id': self.env.user.id,
        })

    def action_mark_sent(self):
        for rec in self:
            if not rec.line_ids:
                raise UserError('Add at least one line before sending.')
            rec.write({'state': 'sent'})
            rec._add_history('sent', 'Quotation marked Sent.')

    def action_approve(self):
        for rec in self:
            rec.write({
                'state': 'approved',
                'approved_by': self.env.user.id,
                'approved_at': fields.Datetime.now(),
            })
            rec._add_history('approved', 'Quotation approved.')

    def action_reject(self):
        for rec in self:
            rec.write({'state': 'rejected'})
            rec._add_history('rejected', 'Quotation rejected.')

    def action_reset_draft(self):
        for rec in self:
            rec.write({'state': 'draft'})
            rec._add_history('draft', 'Quotation reset to Draft.')


class BlimpQuotationLine(models.Model):
    _name = 'blimp.quotation.line'
    _description = 'BLIMP Quotation Line'
    _order = 'id asc'

    quotation_id = fields.Many2one('blimp.quotation', required=True,
                                   ondelete='cascade', index=True)
    item_type = fields.Selection(
        [('service', 'Service'), ('product', 'Product'), ('other', 'Other')],
        required=True, default='service',
    )
    description = fields.Text(required=True)
    quantity = fields.Float(required=True, default=1.0)
    unit_price = fields.Monetary(required=True, currency_field='currency_id')
    amount = fields.Monetary(compute='_compute_amount', store=True,
                             currency_field='currency_id')
    currency_id = fields.Many2one(related='quotation_id.currency_id', store=True,
                                  readonly=True)

    @api.depends('quantity', 'unit_price')
    def _compute_amount(self):
        for rec in self:
            rec.amount = round(rec.quantity * rec.unit_price, 2)

    @api.constrains('quantity', 'unit_price')
    def _validate_line(self):
        for rec in self:
            if rec.quantity <= 0:
                raise ValidationError('Quantity must be greater than zero.')
            if rec.unit_price < 0:
                raise ValidationError('Unit price cannot be negative.')


class BlimpQuotationHistory(models.Model):
    _name = 'blimp.quotation.history'
    _description = 'BLIMP Quotation History'
    _order = 'action_date desc, id desc'

    quotation_id = fields.Many2one('blimp.quotation', required=True,
                                   ondelete='cascade', index=True)
    action = fields.Selection(
        [('created', 'Created'), ('updated', 'Updated'), ('sent', 'Sent'),
         ('approved', 'Approved'), ('rejected', 'Rejected'), ('draft', 'Reset to Draft')],
        required=True,
    )
    description = fields.Char(required=True)
    user_id = fields.Many2one('res.users', readonly=True)
    action_date = fields.Datetime(default=fields.Datetime.now, readonly=True)
