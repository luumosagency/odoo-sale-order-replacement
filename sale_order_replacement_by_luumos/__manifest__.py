# -*- coding: utf-8 -*-
{
    'name': 'Free Replacements for Sales Orders by Luumos',
    'version': '18.0.1.0.0',
    'category': 'Sales/Sales',
    'summary': 'Ship a free replacement on a sales order, and credit a later '
               'return against the replacement instead of refunding the customer',
    'description': """
Ships a free replacement for an item of a confirmed sales order in one step.

- A Free Replacement button on the order opens a wizard: pick the products
  (another size or variant is fine), the quantity, a reason and a note.
- Each product becomes a zero-price line on the order, with the taxes of the
  line it replaces. Odoo creates the delivery as usual.
- The delivery and the order are marked as a replacement with its reason, and
  the cost of every replacement is recorded for reporting.
- Return rule: when goods come back from a customer who also received a free
  replacement, the return is credited against the replacement first, so the
  customer is not refunded for an item they still have. Only once the
  replacement is used up does a return reduce the paid line.
- Optional 0.00 invoice for the replacement lines, so the order does not stay
  "to invoice".
""",
    'author': 'Luumos',
    'maintainer': 'Luumos',
    'website': 'https://luumos.ch',
    'license': 'LGPL-3',
    'depends': ['sale_stock'],
    'data': [
        'security/ir.model.access.csv',
        'data/luumos_replacement_reason_data.xml',
        'wizard/luumos_replacement_wizard_views.xml',
        'views/luumos_replacement_reason_views.xml',
        'views/sale_order_views.xml',
        'views/sale_order_line_views.xml',
        'views/stock_picking_views.xml',
        'views/res_config_settings_views.xml',
        'views/menus.xml',
    ],
    'installable': True,
    'application': False,
}
