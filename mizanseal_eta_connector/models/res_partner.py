# -*- coding: utf-8 -*-
import json
import urllib.parse
import urllib.request

from odoo import _, fields, models
from odoo.exceptions import UserError

from .eta_mapper import clean_tax_id, redact_secrets


class ResPartner(models.Model):
    _inherit = "res.partner"

    mizanseal_taxpayer_status = fields.Char(
        string="ETA Taxpayer Status",
        readonly=True,
        copy=False,
    )

    def action_mizanseal_lookup_taxpayer(self):
        self.ensure_one()
        tax_id = clean_tax_id(self.vat)
        if len(tax_id) != 9:
            raise UserError(_("Please enter a valid 9-digit Egyptian Tax Registration Number in the Tax ID (VAT) field."))

        icp = self.env["ir.config_parameter"].sudo()
        token = (icp.get_param("mizanseal_eta.api_token") or "").strip()
        endpoint = (icp.get_param("mizanseal_eta.endpoint_url") or "https://egphp.com/account/api/erp/v1/invoices.php").strip()
        if not token:
            raise UserError(_("Configure your MizanSeal API Token under Accounting > Configuration > Settings first."))

        url = f"{endpoint}?action=taxpayer&tax_id={urllib.parse.quote(tax_id)}"
        req = urllib.request.Request(
            url,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/json",
                "User-Agent": "MizanSeal-Odoo/1.0.0",
            },
            method="GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            raise UserError(_("MizanSeal taxpayer lookup failed: %s") % redact_secrets(exc)) from exc

        if not data.get("ok"):
            raise UserError(_("Taxpayer lookup error: %s") % redact_secrets(data.get("error") or "UNKNOWN"))

        info = data.get("taxpayer") or data.get("data") or data
        status_label = str(info.get("status") or info.get("taxpayerStatus") or "verified")
        name_ar = str(info.get("name_ar") or info.get("name") or "").strip()
        vals = {"mizanseal_taxpayer_status": f"{tax_id}: {status_label}" + (f" — {name_ar}" if name_ar else "")}
        if name_ar and not self.name:
            vals["name"] = name_ar
        self.write(vals)
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("MizanSeal ETA Taxpayer Lookup"),
                "message": vals["mizanseal_taxpayer_status"],
                "type": "success",
                "sticky": False,
            },
        }
