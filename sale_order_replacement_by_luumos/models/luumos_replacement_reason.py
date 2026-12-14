# -*- coding: utf-8 -*-
from odoo import fields, models


class LuumosReplacementReason(models.Model):
    _name = 'luumos.replacement.reason'
    _description = 'Replacement Reason'
    _order = 'sequence, name'

    name = fields.Char(required=True, translate=True)
    code = fields.Char(
        required=True,
        help='Short tag for the reason, e.g. "damaged". Other modules (a shop '
             'or warehouse connector) can pass it on.')
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    description = fields.Text(translate=True)

    _sql_constraints = [
        ('luumos_replacement_reason_code_uniq', 'unique(code)',
         'A replacement reason with this code already exists.'),
    ]
