# -*- coding: utf-8 -*-
from odoo import models


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def _luumos_replacement_handled_elsewhere(self):
        # Replace Items also edits the customer's Shopify order.
        return bool(self.luumos_shopify_instance_id) or super()._luumos_replacement_handled_elsewhere()
