# -*- coding: utf-8 -*-
from odoo.tests import TransactionCase, tagged

ORDER_GID = 'gid://shopify/Order/500888888888%d'
LINE_ITEM_GID = 'gid://shopify/LineItem/700888888888%d'
VARIANT_GID = 'gid://shopify/ProductVariant/45008888888888'


@tagged('post_install', '-at_install')
class TestShopifyReplacementBridge(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.env['ir.config_parameter'].sudo().set_param(
            'sale_order_replacement_by_luumos.invoice_replacements', 'False')
        cls.instance = cls.env['luumos.shopify.instance'].create({
            'name': 'Bridge Test Shop',
            'company_id': cls.env.company.id,
            'luumos_shopify_shop_domain': 'bridge-test.myshopify.com',
            'luumos_shopify_currency_code': 'CHF',
        })
        cls.Mapper = cls.env['luumos.shopify.external.id']
        cls.product = cls.env['product.product'].create({
            'name': 'Practice Skirt', 'type': 'consu', 'is_storable': True,
            'invoice_policy': 'delivery', 'list_price': 60.0, 'standard_price': 18.0,
        })
        warehouse = cls.env['stock.warehouse'].search([('company_id', '=', cls.env.company.id)], limit=1)
        cls.env['stock.quant']._update_available_quantity(cls.product, warehouse.lot_stock_id, 20)
        cls.Mapper._luumos_shopify_set(cls.instance, cls.product, 'variant', VARIANT_GID)
        cls.partner = cls.env['res.partner'].create({'name': 'Lea Brunner'})

    _seq = 0

    def _order(self, shopify=True):
        TestShopifyReplacementBridge._seq += 1
        order_gid, line_gid = ORDER_GID % self._seq, LINE_ITEM_GID % self._seq
        vals = {'partner_id': self.partner.id}
        if shopify:
            vals.update(luumos_shopify_instance_id=self.instance.id,
                        luumos_shopify_external_id=order_gid)
        order = self.env['sale.order'].create(vals)
        if shopify:
            self.Mapper._luumos_shopify_set(self.instance, order, 'order', order_gid)
        line = self.env['sale.order.line'].create({
            'order_id': order.id, 'product_id': self.product.id,
            'product_uom_qty': 1, 'price_unit': 60.0,
            'luumos_shopify_line_id': line_gid if shopify else False,
        })
        order.action_confirm()
        return order, line

    def _replace_items(self, order, code='defectproduct'):
        reason = self.env['luumos.shopify.order.reason'].search([('code', '=', code)], limit=1)
        wizard = self.env['luumos.shopify.order.replacement.wizard'].with_context(
            active_id=order.id, active_model='sale.order').create({'reason_id': reason.id})
        wizard.line_ids.quantity = 1
        wizard.action_confirm_replacement()
        return order.order_line.filtered('luumos_shopify_is_replacement'), reason

    def _validate(self, picking):
        for move in picking.move_ids:
            move.quantity = move.product_uom_qty
            move.picked = True
        picking.button_validate()
        self.assertEqual(picking.state, 'done')

    def test_free_replacement_button_hidden_on_shopify_orders(self):
        order, _line = self._order()
        self.assertFalse(order.luumos_can_replace)
        other, _line = self._order(shopify=False)
        self.assertTrue(other.luumos_can_replace)

    def test_replace_items_counts_as_a_free_replacement(self):
        order, paid = self._order()
        repl, reason = self._replace_items(order)
        self.assertTrue(repl.luumos_is_replacement)
        self.assertEqual(repl.luumos_replaced_line_id, paid)
        self.assertEqual(repl.luumos_replacement_reason_id.code, reason.code)
        self.assertEqual(repl.luumos_replacement_cost, 18.0)
        delivery = repl.move_ids.picking_id
        self.assertTrue(delivery.luumos_is_replacement)
        self.assertEqual(delivery.luumos_replacement_reason_id, repl.luumos_replacement_reason_id)
        self.assertEqual(order.luumos_replacement_count, 1)

    def test_reason_is_reused_by_code(self):
        order, _paid = self._order()
        repl, _reason = self._replace_items(order)
        order2, _paid2 = self._order()
        repl2, _reason = self._replace_items(order2)
        self.assertEqual(repl.luumos_replacement_reason_id, repl2.luumos_replacement_reason_id)
        self.assertEqual(self.env['luumos.replacement.reason'].search_count(
            [('code', '=', 'defectproduct')]), 1)

    def test_return_rule_applies_to_replace_items(self):
        order, paid = self._order()
        first = order.picking_ids
        self._validate(first)
        repl, _reason = self._replace_items(order)
        self._validate(repl.move_ids.picking_id)
        wizard = self.env['stock.return.picking'].with_context(
            active_id=first.id, active_model='stock.picking').create({})
        wizard.product_return_moves.quantity = 1
        returned = self.env['stock.picking'].browse(wizard.action_create_returns()['res_id'])
        self._validate(returned)
        self.assertEqual(paid.qty_delivered, 1.0)
        self.assertEqual(repl.qty_delivered, 0.0)
