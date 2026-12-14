# -*- coding: utf-8 -*-
"""Replacement lines and the return rule.

A replacement line is a zero-price line that ships a free item in place of a
paid line (``luumos_replaced_line_id``). The paid line and the replacement
lines standing in for it form a group, and the group's returns are credited
together:

* every unit that comes back is credited against the replacement lines first
  (oldest first, up to the quantity each one ships), and only the rest
  against the paid line;
* so a parcel that comes back after a free replacement went out reduces the
  replacement, not the paid line: nothing is refunded, the customer keeps one
  item and one payment;
* once the customer sends the replacement back as well, the paid line is
  reduced too and the order owes a refund.

The rule only moves delivered quantities between the lines of a group; the
stock moves, the returns and their valuation are left exactly as Odoo made
them. A size swap works the same way, because the group is defined by the
link, not by the product.
"""
from odoo import api, fields, models
from odoo.tools import float_is_zero


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    luumos_is_replacement = fields.Boolean(
        string='Free Replacement', copy=False, readonly=True,
        help='Zero-price line that ships a free replacement.')
    luumos_replaced_line_id = fields.Many2one(
        'sale.order.line', string='Replaces', copy=False, index='btree_not_null',
        ondelete='set null',
        domain="[('order_id', '=', order_id), ('luumos_is_replacement', '=', False), "
               "('display_type', '=', False)]",
        help='The paid line this free replacement stands in for. A return of '
             'either line is credited against the replacement first.')
    luumos_replacement_line_ids = fields.One2many(
        'sale.order.line', 'luumos_replaced_line_id', string='Free Replacements')
    luumos_replacement_reason_id = fields.Many2one(
        'luumos.replacement.reason', string='Replacement Reason', copy=False,
        ondelete='restrict')
    luumos_company_currency_id = fields.Many2one(
        related='company_id.currency_id', string='Company Currency')
    luumos_replacement_cost = fields.Monetary(
        string='Replacement Cost', currency_field='luumos_company_currency_id',
        copy=False, readonly=True,
        help='Cost of the replaced goods when the replacement was created '
             '(product cost x quantity, in the company currency).')

    # ------------------------------------------------------------------
    # Price: a replacement stays free
    # ------------------------------------------------------------------
    def _compute_price_unit(self):
        replacements = self.filtered('luumos_is_replacement')
        super(SaleOrderLine, self - replacements)._compute_price_unit()
        for line in replacements:
            line.price_unit = 0.0

    def _compute_discount(self):
        replacements = self.filtered('luumos_is_replacement')
        super(SaleOrderLine, self - replacements)._compute_discount()
        for line in replacements:
            line.discount = 0.0

    # ------------------------------------------------------------------
    # Groups
    # ------------------------------------------------------------------
    def _luumos_replacement_paid_line(self):
        """The paid line of this line's group, or an empty recordset."""
        self.ensure_one()
        if self.luumos_is_replacement:
            return self.luumos_replaced_line_id
        return self if self._luumos_replacement_lines() else self.browse()

    def _luumos_replacement_lines(self):
        """The live replacement lines standing in for this paid line."""
        self.ensure_one()
        return self.luumos_replacement_line_ids.filtered(
            lambda l: l.luumos_is_replacement and not l.display_type
            and l.product_uom_qty > 0 and l.state != 'cancel'
        ).sorted('id')

    def _luumos_moved_qty(self):
        """(shipped, returned) of this line from its done moves, in the
        line's unit of measure. The same moves Odoo counts for the delivered
        quantity."""
        self.ensure_one()
        shipped = returned = 0.0
        if self.qty_delivered_method != 'stock_move':
            return shipped, returned
        outgoing, incoming = self._get_outgoing_incoming_moves()
        for move in outgoing.filtered(lambda m: m.state == 'done'):
            shipped += move.product_uom._compute_quantity(
                move.quantity, self.product_uom_id, rounding_method='HALF-UP')
        for move in incoming.filtered(lambda m: m.state == 'done'):
            # Same filter as Odoo: an unlinked receipt that is not a return
            # (a dropship receipt) does not reduce the delivered quantity.
            if (not move.origin_returned_move_id and not move.location_id._is_outgoing()
                    and self.product_uom_qty > 0 and not move.picking_id.return_id):
                continue
            returned += move.product_uom._compute_quantity(
                move.quantity, self.product_uom_id, rounding_method='HALF-UP')
        return shipped, returned

    def _luumos_replacement_allocation(self):
        """Delivered quantity of every line in this paid line's group under
        the return rule: ``{line: qty}``."""
        self.ensure_one()
        replacements = self._luumos_replacement_lines()
        group = self | replacements
        moved = {line: line._luumos_moved_qty() for line in group}
        to_credit = sum(back for _shipped, back in moved.values())
        delivered = {}
        for line in replacements:
            credit = min(to_credit, line.product_uom_qty)
            to_credit -= credit
            # A replacement that has not shipped yet cannot go below zero:
            # it ships, and is then already accounted for.
            delivered[line] = max(moved[line][0] - credit, 0.0)
        delivered[self] = moved[self][0] - to_credit
        return delivered

    def _luumos_apply_replacement_rule(self, delivered):
        """Rewrite ``delivered`` ({line: qty}, Odoo's own result) for the
        lines that belong to a replacement group."""
        done = {}
        for line in self:
            if line.qty_delivered_method != 'stock_move' or line.display_type:
                continue
            paid = line._luumos_replacement_paid_line()
            if not paid or paid.qty_delivered_method != 'stock_move':
                continue
            if paid not in done:
                done[paid] = paid._luumos_replacement_allocation()
            if line in done[paid]:
                delivered[line] = done[paid][line]
        return delivered

    @api.depends(
        'luumos_is_replacement', 'luumos_replaced_line_id',
        'luumos_replaced_line_id.move_ids.state',
        'luumos_replaced_line_id.move_ids.quantity',
        'luumos_replacement_line_ids.product_uom_qty',
        'luumos_replacement_line_ids.move_ids.state',
        'luumos_replacement_line_ids.move_ids.quantity',
    )
    def _compute_qty_delivered(self):
        super()._compute_qty_delivered()

    def _prepare_qty_delivered(self):
        return self._luumos_apply_replacement_rule(super()._prepare_qty_delivered())

    # ------------------------------------------------------------------
    # Helpers used by the wizard and the return note
    # ------------------------------------------------------------------
    def _luumos_returned_qty(self):
        """Quantity of this line's own goods that came back."""
        self.ensure_one()
        return self._luumos_moved_qty()[1]

    def _luumos_is_free(self):
        self.ensure_one()
        return float_is_zero(self.price_unit, precision_rounding=self.currency_id.rounding or 0.01)
