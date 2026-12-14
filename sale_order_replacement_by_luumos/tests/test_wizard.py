# -*- coding: utf-8 -*-
from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import ReplacementCase


@tagged('post_install', '-at_install')
class TestReplacementWizard(ReplacementCase):

    def test_prefills_one_row_per_ordered_item(self):
        order = self._order([(self.size38, 1), (self.bag, 2)])
        wizard = self._wizard(order, [])
        self.assertEqual(len(wizard.line_ids), 2)
        self.assertEqual(set(wizard.line_ids.mapped('quantity')), {0.0})
        self.assertEqual(wizard.line_ids.replaced_line_id, order.order_line)
        self.assertEqual(wizard.line_ids.product_id, self.size38 | self.bag)

    def test_ships_a_free_line_with_its_own_delivery(self):
        order = self._order([(self.size38, 1), (self.bag, 1)])
        self._deliver(self._open_delivery(order))
        paid = self._line(order, self.size38)
        repl = self._replace(order, [(self.size38, 1, paid)], note='Box arrived crushed')
        self.assertEqual(len(repl), 1)
        self.assertTrue(repl.luumos_is_replacement)
        self.assertEqual(repl.price_unit, 0.0)
        self.assertEqual(repl.price_subtotal, 0.0)
        self.assertEqual(repl.luumos_replaced_line_id, paid)
        self.assertEqual(repl.luumos_replacement_reason_id, self.reason_damaged)
        self.assertEqual(repl.luumos_replacement_cost, 40.0)
        self.assertIn('[Replacement]', repl.name)
        self.assertAlmostEqual(order.amount_total, paid.price_total + self._line(order, self.bag).price_total)
        delivery = self._open_delivery(order)
        self.assertEqual(len(delivery), 1)
        self.assertEqual(delivery.move_ids.product_id, self.size38)
        self.assertTrue(delivery.luumos_is_replacement)
        self.assertEqual(delivery.luumos_replacement_reason_id, self.reason_damaged)
        self.assertIn('replacement', order.tag_ids.mapped(lambda t: t.name.lower()))
        self.assertEqual(order.luumos_replacement_count, 1)
        note = order.message_ids[:1].body
        self.assertIn(delivery.name, note)
        self.assertIn('Box arrived crushed', note)

    def test_taxes_follow_the_order_not_the_product(self):
        order = self._order([(self.size38, 1)])
        repl = self._replace(order, [(self.size38, 1, self._line(order, self.size38))])
        self.assertEqual(repl.tax_id, self.tax_shop)

    def test_size_swap_replaces_the_chosen_line(self):
        order = self._order([(self.size38, 1), (self.bag, 1)])
        paid = self._line(order, self.size38)
        repl = self._replace(order, [(self.size39, 1, paid)])
        self.assertEqual(repl.product_id, self.size39)
        self.assertEqual(repl.luumos_replaced_line_id, paid)
        self.assertEqual(repl.tax_id, self.tax_shop)

    def test_added_row_without_link_finds_the_same_product(self):
        order = self._order([(self.bag, 1), (self.size38, 1)])
        repl = self._replace(order, [(self.size38, 1, None)])
        self.assertEqual(repl.luumos_replaced_line_id, self._line(order, self.size38))

    def test_price_stays_zero_when_quantity_changes(self):
        order = self._order([(self.size38, 1)])
        repl = self._replace(order, [(self.size38, 1, self._line(order, self.size38))])
        repl.product_uom_qty = 2
        self.assertEqual(repl.price_unit, 0.0)
        self.assertEqual(repl.discount, 0.0)

    def test_needs_a_quantity(self):
        order = self._order([(self.size38, 1)])
        with self.assertRaises(UserError):
            self._wizard(order, []).action_confirm()

    def test_needs_a_confirmed_order(self):
        order = self._order([(self.size38, 1)], confirm=False)
        self.assertFalse(order.luumos_can_replace)
        with self.assertRaises(UserError):
            self._wizard(order, [(self.size38, 1, self._line(order, self.size38))]).action_confirm()
        order.action_confirm()
        self.assertTrue(order.luumos_can_replace)

    def test_warns_when_the_replaced_line_was_already_returned(self):
        order = self._order([(self.size38, 1)])
        delivery = self._deliver(self._open_delivery(order))
        paid = self._line(order, self.size38)
        wizard = self._wizard(order, [(self.size38, 1, paid)])
        self.assertFalse(wizard.warning_message)
        self._return(delivery, {self.size38: 1})
        wizard = self._wizard(order, [(self.size38, 1, paid)])
        self.assertIn('already has 1 returned', wizard.warning_message)

    def test_shipping_the_replacement_is_noted_on_the_order(self):
        order = self._order([(self.size38, 1)])
        self._deliver(self._open_delivery(order))
        self._replace(order, [(self.size38, 1, self._line(order, self.size38))])
        delivery = self._open_delivery(order)
        self._deliver(delivery)
        self.assertIn('Free replacement shipped: %s' % delivery.name, order.message_ids[:1].body)

    def test_report_lists_replacement_lines_only(self):
        order = self._order([(self.size38, 1), (self.bag, 1)])
        self._replace(order, [(self.bag, 1, self._line(order, self.bag))], reason=self.reason_lost)
        action = self.env.ref('sale_order_replacement_by_luumos.sale_order_line_action_luumos_replacement')
        lines = self.env['sale.order.line'].search(action._get_eval_domain()
                                                   if hasattr(action, '_get_eval_domain')
                                                   else [('luumos_is_replacement', '=', True)])
        self.assertIn(self._line(order, self.bag, replacement=True), lines)
        self.assertNotIn(self._line(order, self.bag), lines)
        result = self.env['sale.order.line'].read_group(
            [('luumos_is_replacement', '=', True), ('order_id', '=', order.id)],
            ['luumos_replacement_cost:sum'], ['luumos_replacement_reason_id'])
        self.assertEqual(result[0]['luumos_replacement_cost'], 5.0)
