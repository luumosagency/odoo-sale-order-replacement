# -*- coding: utf-8 -*-
from odoo import models


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    def _luumos_shopify_tag_replacement_delivery(self, reason):
        """Replace Items shipped a free item: record it as a free replacement,
        with the reason of the same code (created on first use), the paid
        line it stands in for and its cost."""
        res = super()._luumos_shopify_tag_replacement_delivery(reason)
        core_reason = self._luumos_replacement_reason_for(reason)
        self._luumos_tag_replacement(core_reason)
        Wizard = self.env['luumos.replacement.wizard']
        lines = self.move_ids.sale_line_id.filtered(
            lambda l: l.luumos_shopify_is_replacement and not l.luumos_is_replacement)
        for line in lines:
            order = line.order_id
            line.write({
                'luumos_is_replacement': True,
                'luumos_replaced_line_id': Wizard._default_replaced_line(order, line.product_id).id,
                'luumos_replacement_reason_id': core_reason.id,
                'luumos_replacement_cost': order.company_id.currency_id.round(
                    line.product_id.with_company(order.company_id).standard_price
                    * line.product_uom_qty),
            })
        return res

    def _luumos_replacement_reason_for(self, shopify_reason):
        Reason = self.env['luumos.replacement.reason'].sudo()
        code = shopify_reason.code or 'shopify'
        return (Reason.with_context(active_test=False).search([('code', '=', code)], limit=1)
                or Reason.create({'name': shopify_reason.name or code, 'code': code}))
