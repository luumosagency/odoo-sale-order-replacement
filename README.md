# Free Replacements for Odoo, by Luumos

An open-source Odoo module that ships a **free replacement** for an item of a
sales order in one step, and makes sure the customer is **not refunded for
an item they still have** when the original parcel comes back later.

Need it adapted to your returns process or your shop? See
[Work with Luumos](#work-with-luumos).

> **Status: pre-release.** The code is being prepared for its first tagged
> release. Until that tag exists, expect breaking changes and do not install it
> on a production database.

## What it does

- **Free Replacement button** on a confirmed sales order. The wizard lists the
  ordered items at quantity 0: set a quantity on the ones to ship again, or
  change the product for a size swap. Pick a reason and, if you like, write
  what happened.
- **A free line, a normal delivery:** every item becomes a line at 0.00 on the
  same order, linked to the paid line it replaces. Odoo creates the delivery
  through your usual routes, so the warehouse picks and ships it like any
  other order.
- **Taxes follow the order:** the free line takes the taxes of the line it
  replaces, so an order taxed for its destination country keeps that tax and
  does not fall back to the product's default.
- **Marked everywhere:** the delivery shows that it ships a free replacement
  and why, the order gets the **Replacement** tag and a note with what was
  sent, and the order shows a Replacements button. When the replacement ships,
  the order is told, with the tracking number if your carrier integration
  sets one.
- **The return rule:** a parcel that was reported lost or stopped at the
  carrier often comes back after the replacement went out. Odoo would book
  that return against the paid line and the customer would be owed a refund
  while keeping the replacement. With this module, everything that comes back
  is first set against the free replacement:
  - the original parcel comes back: the replacement is booked back, the paid
    line stays delivered, nothing is refunded;
  - the customer later sends the replacement back too: now the paid line is
    reduced and the refund is due;
  - two units ordered, one replaced, both come back: one is set against the
    replacement, one is refundable.

  It works for size swaps as well, because it follows the link to the paid
  line, not the product. The order gets a note that explains how each return
  was booked. The stock moves and their valuation are not touched; only the
  delivered quantities of the lines change.
- **A warning before a double gift:** if the line you are replacing already
  had goods returned, the wizard warns that a replacement on top of a refund
  gives the customer the money and the goods.
- **0.00 invoices:** the free lines are invoiced at 0.00 as soon as they can
  be (on confirmation, or on delivery for products invoiced on delivered
  quantities), and credited at 0.00 when they come back. The order does not
  stay "to invoice", and the cost of goods is booked like for any other sale.
  Only the free lines are invoiced; the rest of the order is left to your
  normal invoicing.
- **Replacement report:** Sales → Reporting → Free Replacements shows every
  replacement with its reason, product, quantity and cost (the product cost
  when it was shipped), by month, reason or product. That is your error
  statistics: what packing mistakes, damaged parcels and lost shipments cost.
- **Reasons you define:** Packing error, Damaged in transit, Lost or stopped
  parcel, Defective product and Goodwill to start with, under Sales →
  Configuration → Replacement Reasons.
- **In your language:** English, German (also Swiss German), French and
  Italian.

## Requirements

- Odoo 18.0, 19.0 or 20.0, Community or Enterprise, on-premise or Odoo.sh.
  Use the branch that matches your version.
- Sales and Inventory (the module depends on `sale_stock`).

## Installation

1. Copy `sale_order_replacement_by_luumos` into your addons path.
2. Update the Apps list and install **Free Replacements for Sales Orders by
   Luumos**.
3. Review the reasons under **Sales → Configuration → Replacement Reasons**.

## Settings

Under **Sales → Configuration → Settings → Quotations & Orders**:

| Setting | Default | What it does |
| --- | --- | --- |
| Invoice Replacements at 0.00 | On | Posts a 0.00 invoice for free replacement lines, and a 0.00 credit note when they come back. |

## How returns are booked

Odoo counts a line as delivered from its done deliveries minus its done
returns that update the order. This module groups a paid line with the free
replacements linked to it and counts their returns together: the
replacements absorb returned units first, oldest first, each up to its own
quantity, and the paid line takes the rest. A replacement that has not
shipped yet when the original comes back is simply never counted as
delivered.

For products invoiced on **delivered quantities**, this is what decides
whether a return becomes a refund. For products invoiced on **ordered
quantities**, Odoo does not refund returns on its own; the delivered
quantities and the note on the order still tell your team what is owed.

## With Shopify

If you also use [Shopify Connector by Luumos](https://github.com/luumosagency/odoo-shopify-connector),
the bridge module **`sale_order_replacement_shopify_by_luumos`** installs
itself. On Shopify orders the connector's **Replace Items** wizard is used,
because it also adds the free item to the customer's Shopify order, and the
Free Replacement button is hidden there. Everything shipped through Replace
Items counts as a free replacement in Odoo: reason, cost, link to the paid
line, the return rule and the report.

## Extending

- `sale.order._luumos_replacement_handled_elsewhere()` returns True when
  another module ships replacements for an order, and hides the button.
- `stock.picking._luumos_tag_replacement(reason)` is called on every
  replacement delivery: pass the reason on to your warehouse or carrier
  connector there.
- `luumos.replacement.reason.code` is a short tag meant for those
  connectors.

## Work with Luumos

The module is free and stays free. When you want the people who built it at
your side, talk to us directly.

### Customization

Replacements that also open a return label, a replacement policy per sales
channel, stock from a separate warehouse for replacements, automatic
replacements for lost parcels reported by your carrier, or a process only
your business has. Support retainers are available.

### Looking for a partner

Need an implementation partner for Odoo sales, returns and customer care, or
are you an Odoo partner who wants to offer this module to your clients? We
work with you on projects, as a second line behind your support team, or
hand in hand on the whole rollout.

**Contact:** Franco Steiner, [franco@luumos.ch](mailto:franco@luumos.ch),
[luumos.ch](https://luumos.ch)

## Contributing

Issues and pull requests are welcome. Please run the module's test suite before
opening a pull request.

## License

[LGPL-3.0](LICENSE). Copyright Luumos Agency by Franco Steiner.
