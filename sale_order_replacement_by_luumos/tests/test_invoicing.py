# -*- coding: utf-8 -*-
from odoo.tests import tagged

from .common import PARAM_INVOICE, ReplacementCase


@tagged('post_install', '-at_install')
class TestReplacementInvoicing(ReplacementCase):

    def setUp(self):
        super().setUp()
        self.env['ir.config_parameter'].sudo().set_param(PARAM_INVOICE, 'True')

    def _replacement_moves(self, order):
        return order.invoice_ids.filtered(
            lambda m: m.invoice_line_ids.sale_line_ids.luumos_is_replacement)

    def test_off_by_setting(self):
        self.env['ir.config_parameter'].sudo().set_param(PARAM_INVOICE, 'False')
        order = self._order([(self.size38, 1)])
        self._replace(order, [(self.size38, 1, self._line(order, self.size38))])
        self.assertFalse(order.invoice_ids)

    def test_zero_invoice_for_the_replacement_only(self):
        order = self._order([(self.size38, 1), (self.bag, 1)])
        repl = self._replace(order, [(self.size38, 1, self._line(order, self.size38))])
        invoice = self._replacement_moves(order)
        self.assertEqual(len(invoice), 1)
        self.assertEqual(invoice.state, 'posted')
        self.assertEqual(invoice.move_type, 'out_invoice')
        self.assertEqual(invoice.amount_total, 0.0)
        self.assertEqual(invoice.invoice_line_ids.sale_line_ids, repl)
        self.assertEqual(repl.qty_to_invoice, 0.0)
        self.assertEqual(self._line(order, self.size38).qty_to_invoice, 1.0,
                         'The paid lines are left to the normal invoicing.')

    def test_delivery_policy_invoices_when_shipped(self):
        self.size39.invoice_policy = 'delivery'
        order = self._order([(self.size38, 1)])
        self._replace(order, [(self.size39, 1, self._line(order, self.size38))])
        self.assertFalse(self._replacement_moves(order))
        self._deliver(self._open_delivery(order).filtered(
            lambda p: self.size39 in p.move_ids.product_id))
        self.assertEqual(len(self._replacement_moves(order)), 1)

    def test_credited_replacement_gets_a_zero_credit_note(self):
        (self.size38 | self.bag).invoice_policy = 'delivery'
        order = self._order([(self.size38, 1)])
        first = self._deliver(self._open_delivery(order))
        paid = self._line(order, self.size38)
        repl = self._replace(order, [(self.size38, 1, paid)])
        self._deliver(self._open_delivery(order))
        self._return(first, {self.size38: 1})
        moves = self._replacement_moves(order)
        self.assertEqual(sorted(moves.mapped('move_type')), ['out_invoice', 'out_refund'])
        self.assertEqual(set(moves.mapped('amount_total')), {0.0})
        self.assertEqual(repl.qty_to_invoice, 0.0)
        self.assertNotEqual(repl.invoice_status, 'to invoice')
