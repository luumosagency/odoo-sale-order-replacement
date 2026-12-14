# -*- coding: utf-8 -*-
"""Free Replacement wizard.

On confirm it adds one zero-price line per product to the confirmed order,
linked to the paid line it replaces, which makes Odoo procure a delivery as
usual. The delivery and the order are marked as a replacement, the cost is
recorded on the line, and the free lines are invoiced at 0.00 when the
setting is on.
"""
from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import UserError


class LuumosReplacementWizard(models.TransientModel):
    _name = 'luumos.replacement.wizard'
    _description = 'Free Replacement Wizard'

    sale_order_id = fields.Many2one('sale.order', required=True, readonly=True)
    reason_id = fields.Many2one(
        'luumos.replacement.reason', string='Reason', required=True,
        default=lambda self: self.env['luumos.replacement.reason'].search([], limit=1))
    note = fields.Char(
        string='What Happened',
        help='Logged on the order together with the replacement.')
    line_ids = fields.One2many(
        'luumos.replacement.wizard.line', 'wizard_id', string='Products')
    warning_message = fields.Text(compute='_compute_warning_message')

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        ctx = self.env.context
        if ctx.get('active_model') == 'sale.order' and ctx.get('active_id'):
            order = self.env['sale.order'].browse(ctx['active_id'])
            res['sale_order_id'] = order.id
            # One row per paid product line, at quantity 0: the replacement
            # is nearly always one of the ordered items. The operator sets a
            # quantity on the rows to replace, or changes the product for a
            # size swap.
            res['line_ids'] = [
                fields.Command.create({
                    'product_id': line.product_id.id,
                    'replaced_line_id': line.id,
                    'quantity': 0.0,
                })
                for line in self._paid_lines(order)
            ]
        return res

    @api.model
    def _paid_lines(self, order):
        return order.order_line.filtered(
            lambda l: not l.display_type and not l.luumos_is_replacement
            and l.product_uom_qty > 0 and l.product_id.type == 'consu')

    @api.model
    def _default_replaced_line(self, order, product):
        """The paid line a replacement of ``product`` stands in for when the
        operator did not say: the line of the same product, else the order's
        only product line."""
        paid = self._paid_lines(order)
        same = paid.filtered(lambda l: l.product_id == product)
        if same:
            return same[:1]
        return paid if len(paid) == 1 else self.env['sale.order.line']

    @api.depends('line_ids.replaced_line_id', 'line_ids.quantity')
    def _compute_warning_message(self):
        for wizard in self:
            notes = []
            for wline in wizard.line_ids:
                replaced = wline.replaced_line_id
                if not replaced or wline.quantity <= 0:
                    continue
                returned = replaced._luumos_returned_qty()
                if returned > 0:
                    notes.append(self.env._(
                        '"%(line)s" already has %(qty)s returned. A free '
                        'replacement on top of a refund gives the customer '
                        'both the money and the goods: check the credit note '
                        'before you confirm.',
                        line=replaced.name, qty='%g' % returned))
            wizard.warning_message = '\n'.join(notes) or False

    # ------------------------------------------------------------------
    # Confirmation
    # ------------------------------------------------------------------
    def action_confirm(self):
        self.ensure_one()
        order = self.sale_order_id
        if order.state != 'sale':
            raise UserError(self.env._('Free replacements can only be shipped on confirmed orders.'))
        rows = self.line_ids.filtered(lambda l: l.product_id and l.quantity > 0)
        if not rows:
            raise UserError(self.env._('Set a quantity on at least one product.'))

        SaleLine = self.env['sale.order.line']
        new_lines = SaleLine
        for row in rows:
            replaced = row.replaced_line_id or self._default_replaced_line(order, row.product_id)
            vals = {
                'order_id': order.id,
                'product_id': row.product_id.id,
                'product_uom_qty': row.quantity,
                'name': self.env._('[Replacement] %s', row.product_id.display_name),
                'luumos_is_replacement': True,
                'luumos_replaced_line_id': replaced.id,
                'luumos_replacement_reason_id': self.reason_id.id,
                'luumos_replacement_cost': order.company_id.currency_id.round(
                    row.product_id.with_company(order.company_id).standard_price * row.quantity),
                'price_unit': 0.0,
                'discount': 0.0,
            }
            taxes = self._replacement_taxes(order, row.product_id, replaced)
            if taxes:
                vals['tax_ids'] = [fields.Command.set(taxes.ids)]
            new_lines |= SaleLine.create(vals)

        pickings = new_lines.move_ids.picking_id.filtered(
            lambda p: p.picking_type_code == 'outgoing' and p.state not in ('done', 'cancel'))
        if not pickings:
            raise UserError(self.env._(
                'Odoo created no delivery for the replacement. Check the '
                "products' routes and the warehouse of the order."))
        pickings._luumos_tag_replacement(self.reason_id)
        order.tag_ids = [fields.Command.link(order._luumos_replacement_tag().id)]
        self._post_note(order, new_lines, pickings)
        order._luumos_invoice_replacements()
        return {'type': 'ir.actions.act_window_close'}

    def _replacement_taxes(self, order, product, replaced):
        """Taxes for a replacement line, copied from the order. An order
        taxed for its destination (a marketplace or shop import, or a fiscal
        position) must not fall back to the product's default taxes: take
        the replaced line's, else the same product's, else the first taxed
        product line's."""
        lines = order.order_line.filtered(
            lambda l: not l.display_type and not l.luumos_is_replacement and l.tax_ids)
        template = (replaced.filtered('tax_ids')
                    or lines.filtered(lambda l: l.product_id == product)[:1]
                    or lines[:1])
        return template.tax_ids

    def _post_note(self, order, new_lines, pickings):
        items = Markup('').join(
            Markup('<li>%s</li>') % (
                self.env._('%(qty)s × %(product)s, replaces "%(replaced)s"',
                  qty='%g' % line.product_uom_qty,
                  product=line.product_id.display_name,
                  replaced=line.luumos_replaced_line_id.name)
                if line.luumos_replaced_line_id else
                self.env._('%(qty)s × %(product)s',
                  qty='%g' % line.product_uom_qty,
                  product=line.product_id.display_name))
            for line in new_lines)
        head = self.env._('Free replacement (%(reason)s), delivery %(pickings)s:',
                 reason=self.reason_id.name,
                 pickings=', '.join(pickings.mapped('name')))
        body = Markup('<p>%s</p><ul>%s</ul>') % (head, items)
        if self.note:
            body += Markup('<p>%s</p>') % self.note
        if self.warning_message:
            body += Markup('<p>%s</p>') % self.warning_message
        order.message_post(body=body)


class LuumosReplacementWizardLine(models.TransientModel):
    _name = 'luumos.replacement.wizard.line'
    _description = 'Free Replacement Wizard Line'

    wizard_id = fields.Many2one('luumos.replacement.wizard', required=True, ondelete='cascade')
    order_id = fields.Many2one(related='wizard_id.sale_order_id')
    product_id = fields.Many2one(
        'product.product', string='Product', required=True,
        domain=[('type', '=', 'consu'), ('sale_ok', '=', True)],
        help='The item to ship. Another size or variant than the ordered one is fine.')
    replaced_line_id = fields.Many2one(
        'sale.order.line', string='Replaces',
        domain="[('order_id', '=', order_id), ('luumos_is_replacement', '=', False), "
               "('display_type', '=', False), ('product_uom_qty', '>', 0)]",
        help='The paid line the free item stands in for. A return of either '
             'is credited against the replacement first. For a size swap, '
             'pick the line of the size that is replaced.')
    quantity = fields.Float(digits='Product Unit of Measure', default=1.0)
