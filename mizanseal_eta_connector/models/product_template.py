# -*- coding: utf-8 -*-
from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    x_mizanseal_egs_code = fields.Char(
        string="ETA EGS / GS1 Code",
        help="Egyptian Tax Authority item code (e.g. EG-123456789-ITEM01 or GS1 barcode). Overrides SKU when staging to MizanSeal.",
    )
