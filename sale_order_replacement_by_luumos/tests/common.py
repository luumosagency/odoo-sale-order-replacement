# -*- coding: utf-8 -*-
from odoo import Command
from odoo.tests import TransactionCase

PARAM_INVOICE = 'sale_order_replacement_by_luumos.invoice_replacements'


class ReplacementCase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        env['ir.config_parameter'].sudo().set_param(PARAM_INVOICE, 'False')
        cls.company = env.company
        cls.warehouse = env['stock.warehouse'].search([('company_id', '=', cls.company.id)], limit=1)
        cls.stock = cls.warehouse.lot_stock_id
        cls.partner = env['res.partner'].create({'name': 'Mara Keller', 'email': 'mara@example.org'})
        cls.tax_shop = env['account.tax'].create({
            'name': 'Shop VAT 19%', 'amount': 19.0, 'type_tax_use': 'sale'})
        cls.tax_default = env['account.tax'].create({
            'name': 'Default VAT 8.1%', 'amount': 8.1, 'type_tax_use': 'sale'})
        cls.size38 = cls._product('Ballet Flat 38', 120.0, 40.0)
        cls.size39 = cls._product('Ballet Flat 39', 120.0, 40.0)
        cls.bag = cls._product('Shoe Bag', 20.0, 5.0)
        cls.reason_damaged = env.ref('sale_order_replacement_by_luumos.reason_damaged')
        cls.reason_lost = env.ref('sale_order_replacement_by_luumos.reason_lost')

    @classmethod
    def _product(cls, name, price, cost):
        product = cls.env['product.product'].create({
            'name': name, 'type': 'consu', 'is_storable': True,
            'list_price': price, 'standard_price': cost,
            'invoice_policy': 'order',
            'taxes_id': [Command.set(cls.tax_default.ids)],
        })
        cls.env['stock.quant']._update_available_quantity(product, cls.stock, 50)
        return product

    # ------------------------------------------------------------------
    def _order(self, lines, confirm=True):
        """``lines``: [(product, qty)]; every line taxed with the shop VAT,
        as an imported order would be."""
        order = self.env['sale.order'].create({
            'partner_id': self.partner.id,
            'order_line': [Command.create({
                'product_id': product.id, 'product_uom_qty': qty,
                'tax_ids': [Command.set(self.tax_shop.ids)],
            }) for product, qty in lines],
        })
        if confirm:
            order.action_confirm()
        return order

    def _line(self, order, product, replacement=False):
        return order.order_line.filtered(
            lambda l: l.product_id == product and l.luumos_is_replacement == replacement)

    def _wizard(self, order, rows, reason=None, note=False):
        """``rows``: [(product, qty, replaced_line_or_None)] added to the
        pre-filled wizard; pre-filled rows keep quantity 0 unless listed."""
        wizard = self.env['luumos.replacement.wizard'].with_context(
            active_model='sale.order', active_id=order.id).create({
                'reason_id': (reason or self.reason_damaged).id,
                'note': note,
            })
        for product, qty, replaced in rows:
            row = wizard.line_ids.filtered(
                lambda r: r.replaced_line_id == replaced and r.product_id == product
                and not r.quantity)[:1] if replaced else False
            if row:
                row.quantity = qty
            else:
                wizard.line_ids = [Command.create({
                    'product_id': product.id, 'quantity': qty,
                    'replaced_line_id': replaced.id if replaced else False})]
        return wizard

    def _replace(self, order, rows, **kw):
        wizard = self._wizard(order, rows, **kw)
        wizard.action_confirm()
        return order.order_line.filtered('luumos_is_replacement').sorted('id')

    def _deliver(self, picking, quantities=None):
        """Validate ``picking``; ``quantities`` {product: qty} for a partial
        transfer, full otherwise."""
        for move in picking.move_ids:
            qty = (quantities or {}).get(move.product_id, move.product_uom_qty)
            move.quantity = qty
            move.picked = True
        picking.with_context(skip_backorder=True, picking_ids_not_to_backorder=picking.ids).button_validate()
        self.assertEqual(picking.state, 'done')
        return picking

    def _open_delivery(self, order):
        return order.picking_ids.filtered(
            lambda p: p.picking_type_code == 'outgoing' and p.state not in ('done', 'cancel'))

    def _return(self, picking, quantities):
        """Return ``quantities`` {product: qty} of a done delivery and
        validate the return. The return updates the order (to_refund)."""
        wizard = self.env['stock.return.picking'].with_context(
            active_id=picking.id, active_model='stock.picking').create({})
        for line in wizard.product_return_moves:
            line.quantity = quantities.get(line.product_id, 0.0)
        action = wizard.action_create_returns()
        returned = self.env['stock.picking'].browse(action['res_id'])
        self.assertTrue(all(m.to_refund for m in returned.move_ids))
        return self._deliver(returned)
