# -*- coding: utf-8 -*-
{
    'name': 'Free Replacements for Shopify Orders by Luumos',
    'version': '18.0.1.0.0',
    'category': 'Sales/Sales',
    'summary': 'Connects Free Replacements by Luumos with the Replace Items '
               'wizard of Shopify Connector by Luumos',
    'description': """
Installs itself when both Free Replacements for Sales Orders by Luumos and
Shopify Connector by Luumos are installed.

- On Shopify orders the connector's Replace Items wizard is used, because it
  also adds the free item to the customer's Shopify order. The Free
  Replacement button is hidden there.
- Items replaced through Replace Items count as free replacements: they get
  the replacement reason, the cost, the link to the paid line, the return
  rule and the replacement report.
""",
    'author': 'Luumos',
    'maintainer': 'Luumos',
    'website': 'https://luumos.ch',
    'license': 'LGPL-3',
    'depends': ['sale_order_replacement_by_luumos', 'shopify_connector_by_luumos'],
    'data': [],
    'installable': True,
    'auto_install': True,
    'application': False,
}
