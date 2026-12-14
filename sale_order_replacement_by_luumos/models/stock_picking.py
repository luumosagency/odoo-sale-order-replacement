# -*- coding: utf-8 -*-
from markupsafe import Markup

from odoo import _, fields, models


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    luumos_is_replacement = fields.Boolean(
        string='Free Replacement', copy=False, readonly=True, index=True,
        help='This delivery ships a free replacement.')
    luumos_replacement_reason_id = fields.Many2one(
        'luumos.replacement.reason', string='Replacement Reason', copy=False,
        readonly=True, ondelete='restrict')

    def _luumos_tag_replacement(self, reason):
        """Mark these deliveries as shipping a free replacement. Extension
        point for warehouse or carrier connectors that pass the reason on."""
        self.write({
            'luumos_is_replacement': True,
            'luumos_replacement_reason_id': reason.id,
        })

    def _luumos_replacement_group_lines(self):
        """Sales lines of replacement groups touched by these transfers."""
        lines = self.env['sale.order.line']
        for sale_line in self.move_ids.sale_line_id:
            paid = sale_line._luumos_replacement_paid_line()
            if paid:
                lines |= paid | paid._luumos_replacement_lines()
        return lines

    def _action_done(self):
        group_lines = self._luumos_replacement_group_lines()
        before = {line: line.qty_delivered for line in group_lines}
        res = super()._action_done()
        if not group_lines and not self.move_ids.sale_line_id.filtered('luumos_is_replacement'):
            return res
        for picking in self.filtered(lambda p: p.state == 'done'):
            orders = picking.move_ids.sale_line_id.order_id
            if not orders:
                continue
            if picking.picking_type_code == 'incoming':
                for order in orders:
                    order._luumos_post_return_note(before, picking)
            elif picking.picking_type_code == 'outgoing' and picking.move_ids.sale_line_id.filtered(
                    'luumos_is_replacement'):
                tracking = getattr(picking, 'carrier_tracking_ref', False)
                body = (_('Free replacement shipped: %(picking)s, tracking %(tracking)s.',
                          picking=picking.name, tracking=tracking)
                        if tracking else
                        _('Free replacement shipped: %(picking)s.', picking=picking.name))
                for order in orders:
                    order.message_post(body=Markup('<p>%s</p>') % body)
        orders = (self.move_ids.sale_line_id | group_lines).order_id
        orders._luumos_invoice_replacements()
        return res
