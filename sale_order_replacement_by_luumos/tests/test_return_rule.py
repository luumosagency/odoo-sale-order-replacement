# -*- coding: utf-8 -*-
from odoo.tests import tagged

from .common import ReplacementCase


@tagged('post_install', '-at_install')
class TestReturnRule(ReplacementCase):
    """A return is credited against the free replacement first.

    The products are invoiced on delivered quantities, where Odoo turns a
    return into a refund: that is the refund the rule prevents.
    """

    def setUp(self):
        super().setUp()
        (self.size38 | self.size39 | self.bag).invoice_policy = 'delivery'

    def _invoice(self, order):
        invoice = order._create_invoices()
        invoice.action_post()
        return invoice

    def _stopped_parcel(self, qty=1, replacement_product=None):
        """Order shipped, a free replacement sent: the shape of a parcel
        stopped at the carrier, or reported lost, that later comes back."""
        order = self._order([(self.size38, qty), (self.bag, 1)])
        first = self._deliver(self._open_delivery(order))
        paid = self._line(order, self.size38)
        repl = self._replace(order, [(replacement_product or self.size38, 1, paid)],
                             reason=self.reason_lost)
        return order, first, paid, repl

    def test_returned_parcel_is_credited_against_the_replacement(self):
        order, first, paid, repl = self._stopped_parcel()
        replacement_delivery = self._deliver(self._open_delivery(order))
        self.assertEqual((paid.qty_delivered, repl.qty_delivered), (1.0, 1.0))
        self._invoice(order)
        self._return(first, {self.size38: 1})
        self.assertEqual(paid.qty_delivered, 1.0, 'The paid line stays delivered: no refund.')
        self.assertEqual(repl.qty_delivered, 0.0)
        self.assertEqual(paid.qty_to_invoice, 0.0)
        note = order.message_ids[:1].body
        self.assertIn('free replacement, nothing to refund', note)
        self.assertTrue(replacement_delivery)

    def test_returning_the_replacement_too_reduces_the_paid_line(self):
        order, first, paid, repl = self._stopped_parcel()
        replacement_delivery = self._deliver(self._open_delivery(order))
        self._invoice(order)
        self._return(first, {self.size38: 1})
        self.assertEqual(paid.qty_to_invoice, 0.0)
        self._return(replacement_delivery, {self.size38: 1})
        self.assertEqual(repl.qty_delivered, 0.0)
        self.assertEqual(paid.qty_delivered, 0.0)
        self.assertEqual(paid.qty_to_invoice, -1.0, 'Everything came back: the paid line is refundable.')
        self.assertIn('refund due', order.message_ids[:1].body)

    def test_return_before_the_replacement_ships(self):
        order, first, paid, repl = self._stopped_parcel()
        self._return(first, {self.size38: 1})
        self.assertEqual((paid.qty_delivered, repl.qty_delivered), (1.0, 0.0))
        self._deliver(self._open_delivery(order))
        self.assertEqual((paid.qty_delivered, repl.qty_delivered), (1.0, 0.0))

    def test_only_the_replaced_quantity_is_absorbed(self):
        order, first, paid, repl = self._stopped_parcel(qty=2)
        self._deliver(self._open_delivery(order))
        self._return(first, {self.size38: 2})
        self.assertEqual(repl.qty_delivered, 0.0)
        self.assertEqual(paid.qty_delivered, 1.0, 'One unit was replaced, the other is refundable.')

    def test_size_swap(self):
        order, first, paid, repl = self._stopped_parcel(replacement_product=self.size39)
        self._deliver(self._open_delivery(order))
        self._return(first, {self.size38: 1})
        self.assertEqual(paid.qty_delivered, 1.0)
        self.assertEqual(repl.qty_delivered, 0.0)

    def test_other_lines_and_orders_keep_odoos_rule(self):
        order, first, paid, repl = self._stopped_parcel()
        bag = self._line(order, self.bag)
        self._return(first, {self.bag: 1})
        self.assertEqual(bag.qty_delivered, 0.0)
        self.assertEqual(paid.qty_delivered, 1.0)
        plain = self._order([(self.size38, 1)])
        delivery = self._deliver(self._open_delivery(plain))
        self._return(delivery, {self.size38: 1})
        self.assertEqual(plain.order_line.qty_delivered, 0.0)

    def test_two_replacements_are_used_oldest_first(self):
        order, first, paid, repl = self._stopped_parcel(qty=2)
        repl2 = self._replace(order, [(self.size38, 1, paid)])[-1]
        self.assertNotEqual(repl, repl2)
        self._deliver(self._open_delivery(order))
        self._return(first, {self.size38: 1})
        self.assertEqual((repl.qty_delivered, repl2.qty_delivered, paid.qty_delivered), (0.0, 1.0, 2.0))
