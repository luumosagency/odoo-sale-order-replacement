# -*- coding: utf-8 -*-
import logging

from markupsafe import Markup, escape

from odoo import _, api, fields, models
from odoo.tools import float_compare, str2bool

from .res_config_settings import PARAM_INVOICE

_logger = logging.getLogger(__name__)


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    luumos_replacement_count = fields.Integer(
        string='Replacements', compute='_compute_luumos_replacement_count')
    luumos_can_replace = fields.Boolean(
        string='Can Ship Replacement', compute='_compute_luumos_can_replace')

    @api.depends('order_line.luumos_is_replacement')
    def _compute_luumos_replacement_count(self):
        for order in self:
            order.luumos_replacement_count = len(
                order.order_line.filtered('luumos_is_replacement'))

    @api.depends('state')
    def _compute_luumos_can_replace(self):
        for order in self:
            order.luumos_can_replace = (
                order.state == 'sale' and not order._luumos_replacement_handled_elsewhere())

    def _luumos_replacement_handled_elsewhere(self):
        """Hook: True when another module ships replacements for this order
        (a shop connector with its own wizard). Hides the Replacement button."""
        self.ensure_one()
        return False

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------
    def action_luumos_open_replacement_wizard(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Free Replacement'),
            'res_model': 'luumos.replacement.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'active_model': 'sale.order', 'active_id': self.id},
        }

    def action_luumos_view_replacements(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Free Replacements'),
            'res_model': 'sale.order.line',
            'view_mode': 'list,form',
            'views': [(self.env.ref(
                'sale_order_replacement_by_luumos.sale_order_line_view_list_luumos_replacement').id,
                'list'), (False, 'form')],
            'domain': [('order_id', '=', self.id), ('luumos_is_replacement', '=', True)],
            'context': {'create': False},
        }

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @api.model
    def _luumos_replacement_tag(self):
        """The "Replacement" sales tag, created on first use."""
        Tag = self.env['crm.tag'].sudo()
        return (Tag.search([('name', '=ilike', 'replacement')], limit=1)
                or Tag.create({'name': _('Replacement')}))

    def _luumos_replacement_invoice_enabled(self):
        return str2bool(self.env['ir.config_parameter'].sudo().get_param(PARAM_INVOICE, 'False'))

    def _luumos_invoice_replacements(self):
        """Post a 0.00 invoice (or 0.00 credit note) for the free
        replacement lines that are due, so the order does not stay "to
        invoice". Only the replacement lines are invoiced; any other line of
        the order is left alone. Never blocks: a failure is logged and the
        order says to invoice by hand. Returns the posted moves."""
        Move = self.env['account.move']
        posted = Move
        if not self._luumos_replacement_invoice_enabled():
            return posted
        for order in self.filtered(lambda o: o.state == 'sale'):
            lines = order.order_line.filtered(
                lambda l: l.luumos_is_replacement and not l.display_type
                and l._luumos_is_free())
            precision = self.env['decimal.precision'].precision_get('Product Unit of Measure')
            due = lines.filtered(lambda l: float_compare(l.qty_to_invoice, 0, precision_digits=precision) > 0)
            back = lines.filtered(lambda l: float_compare(l.qty_to_invoice, 0, precision_digits=precision) < 0)
            for move_type, subset in (('out_invoice', due), ('out_refund', back)):
                if not subset:
                    continue
                try:
                    with self.env.cr.savepoint():
                        vals = order._prepare_invoice()
                        vals['move_type'] = move_type
                        invoice_lines = []
                        for seq, line in enumerate(subset, start=1):
                            line_vals = line._prepare_invoice_line(sequence=seq)
                            line_vals['quantity'] = abs(line_vals['quantity'])
                            invoice_lines.append(fields.Command.create(line_vals))
                        vals['invoice_line_ids'] = invoice_lines
                        move = Move.sudo().with_company(order.company_id).create(vals)
                        move.action_post()
                        posted |= move
                except Exception:
                    _logger.exception('Free replacement 0.00 %s failed for %s', move_type, order.name)
                    order.message_post(body=_(
                        'The 0.00 invoice for the free replacement could not be '
                        'posted. Invoice the replacement lines by hand.'))
        return posted

    def _luumos_post_return_note(self, before, picking):
        """Explain on the order how a validated return was credited, when a
        free replacement changed the outcome. ``before`` is
        ``{line: qty_delivered}`` read before the return was validated."""
        self.ensure_one()
        rows = []
        replacement_credited = False
        for line, old in before.items():
            if line.order_id != self:
                continue
            new = line.qty_delivered
            if float_compare(old, new, precision_rounding=line.product_uom.rounding) <= 0:
                continue
            qty = '%g' % (old - new)
            if line.luumos_is_replacement:
                replacement_credited = True
                rows.append(Markup('<li>%s</li>') % _(
                    '%(qty)s × "%(line)s": free replacement, nothing to refund',
                    qty=qty, line=line.name))
            else:
                rows.append(Markup('<li>%s</li>') % _(
                    '%(qty)s × "%(line)s" at %(price)s: refund due',
                    qty=qty, line=line.name,
                    price='%.2f' % line.price_unit))
        if not rows:
            return
        intro = _('Return %(picking)s was credited as follows:', picking=picking.name)
        body = Markup('<p>%s</p><ul>%s</ul>') % (escape(intro), Markup('').join(rows))
        if replacement_credited:
            body += Markup('<p>%s</p>') % _(
                'The customer received a free replacement for these goods, so '
                'the return is set against the replacement and the paid line '
                'stays delivered.')
        self.message_post(body=body)
