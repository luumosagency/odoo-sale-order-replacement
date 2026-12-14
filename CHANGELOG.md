# Changelog

## 18.0.1.0.0 (unreleased)

First public version of Free Replacements for Sales Orders by Luumos.

- Free Replacement wizard on confirmed sales orders: ordered items pre-filled
  at quantity 0, any sellable product for a size swap, a reason and a note.
- Free lines at 0.00, linked to the paid line they replace, with the taxes of
  that line; Odoo creates the delivery through the usual routes.
- Replacement deliveries and their reason marked on the transfer, the
  Replacement tag and a note on the order, and a note when the replacement
  ships.
- Return rule: returned units are set against the free replacements first,
  then against the paid line, including size swaps and multi-unit orders,
  with a note on the order for every return it changes.
- Warning when the replaced line already had goods returned.
- Optional 0.00 invoices and credit notes for the free lines.
- Free Replacements report with reason, product, quantity and cost.
- Replacement reasons, five to start with.
- Translations: German, French and Italian, plus Swiss German (`ss` instead
  of `ß`).
- Shopify bridge `sale_order_replacement_shopify_by_luumos` (installs with
  Shopify Connector by Luumos): Replace Items on Shopify orders counts as a
  free replacement, and the Free Replacement button is hidden there.
