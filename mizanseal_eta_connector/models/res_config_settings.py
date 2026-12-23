# -*- coding: utf-8 -*-
from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    mizanseal_api_token = fields.Char(
        string="MizanSeal API Token",
        config_parameter="mizanseal_eta.api_token",
        help="Your per-company MizanSeal Connect API token (starts with mzs_).",
    )
    mizanseal_endpoint_url = fields.Char(
        string="MizanSeal API Endpoint",
        default="https://egphp.com/account/api/erp/v1/invoices.php",
        config_parameter="mizanseal_eta.endpoint_url",
    )
    mizanseal_auto_push = fields.Boolean(
        string="Auto-Stage on Invoice Post",
        config_parameter="mizanseal_eta.auto_push",
        default=False,
        help="Automatically send posted customer invoices and credit notes to MizanSeal.",
    )
    mizanseal_doc_kind = fields.Selection(
        [("invoice", "ETA e-Invoice (B2B/B2C)"), ("receipt", "ETA e-Receipt for B2C")],
        string="Default B2C Document Kind",
        default="invoice",
        config_parameter="mizanseal_eta.doc_kind",
    )
    mizanseal_prefix = fields.Char(
        string="Invoice Number Prefix",
        config_parameter="mizanseal_eta.prefix",
        default="",
    )
