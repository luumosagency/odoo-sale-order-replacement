# -*- coding: utf-8 -*-
from odoo import fields, models

PARAM_INVOICE = 'sale_order_replacement_by_luumos.invoice_replacements'


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    luumos_replacement_invoice = fields.Boolean(
        string='Invoice Replacements at 0.00',
        config_parameter=PARAM_INVOICE,
        help='Post a 0.00 invoice for the replacement lines as soon as they '
             'can be invoiced, so the order does not stay "to invoice" and '
             'the cost of goods is booked like any other sale.')
