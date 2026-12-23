# -*- coding: utf-8 -*-
import json
import urllib.error
import urllib.request

from odoo import _, fields, models
from odoo.exceptions import UserError

from .eta_mapper import map_move_dict, redact_secrets


class AccountMove(models.Model):
    _inherit = "account.move"

    mizanseal_state = fields.Selection(
        [
            ("draft", "Not Sent"),
            ("staged", "Staged in MizanSeal"),
            ("error", "Error"),
        ],
        string="MizanSeal ETA Status",
        default="draft",
        readonly=True,
        copy=False,
    )
    mizanseal_queue_id = fields.Char(string="MizanSeal Queue ID", readonly=True, copy=False)
    mizanseal_last_error = fields.Text(string="MizanSeal Last Error", readonly=True, copy=False)

    def _mizanseal_serialize_move(self):
        self.ensure_one()
        partner = self.partner_id
        currency_code = (self.currency_id.name or "EGP").upper()
        egp = self.env["res.currency"].search([("name", "=", "EGP")], limit=1)
        fx_rate = 0.0
        if currency_code != "EGP" and egp and self.currency_id:
            fx_rate = self.currency_id._convert(1.0, egp, self.company_id, self.invoice_date or fields.Date.context_today(self))

        lines = []
        for line in self.invoice_line_ids:
            vat_rate = 0.0
            for tax in line.tax_ids:
                if tax.amount_type == "percent" and tax.amount > 0:
                    vat_rate += float(tax.amount)
            prod = line.product_id
            lines.append({
                "display_type": line.display_type or "product",
                "egs_code": (prod.product_tmpl_id.x_mizanseal_egs_code or "") if prod else "",
                "sku": (prod.default_code or "") if prod else "",
                "name": line.name or (prod.display_name if prod else ""),
                "quantity": float(line.quantity),
                "price_subtotal": float(line.price_subtotal),
                "price_total": float(line.price_total),
                "vat_rate": vat_rate,
                "unit_type": "EA",
            })

        return {
            "id": self.id,
            "name": self.name,
            "move_type": self.move_type,
            "invoice_date": self.invoice_date or self.date,
            "currency": currency_code,
            "exchange_rate": fx_rate,
            "amount_total": float(self.amount_total),
            "invoice_origin": self.invoice_origin or "",
            "ref": self.ref or "",
            "narration": self.narration or "",
            "reversed_eta_uuid": self.reversed_entry_id.mizanseal_queue_id if self.reversed_entry_id else "",
            "partner": {
                "name": partner.name or "",
                "vat": partner.vat or "",
                "is_company": bool(partner.is_company),
                "country_code": (partner.country_id.code or "EG") if partner.country_id else "EG",
                "state": (partner.state_id.name or "") if partner.state_id else "",
                "city": partner.city or "",
                "street": " ".join(filter(None, [partner.street, partner.street2])),
                "zip": partner.zip or "",
            },
            "lines": lines,
        }

    def action_mizanseal_push(self):
        icp = self.env["ir.config_parameter"].sudo()
        token = (icp.get_param("mizanseal_eta.api_token") or "").strip()
        endpoint = (icp.get_param("mizanseal_eta.endpoint_url") or "https://egphp.com/account/api/erp/v1/invoices.php").strip()
        settings = {
            "doc_kind": (icp.get_param("mizanseal_eta.doc_kind") or "invoice").strip(),
            "prefix": (icp.get_param("mizanseal_eta.prefix") or "").strip(),
        }
        if not token:
            raise UserError(_("Configure your MizanSeal API Token under Accounting > Configuration > Settings first."))

        for move in self:
            if move.move_type not in ("out_invoice", "out_refund") or move.state != "posted":
                continue
            payload = map_move_dict(move._mizanseal_serialize_move(), settings)
            raw_body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            req = urllib.request.Request(
                f"{endpoint}?action=ingest",
                data=raw_body,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json; charset=utf-8",
                    "Accept": "application/json",
                    "User-Agent": "MizanSeal-Odoo/1.0.0",
                },
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=25) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as err:
                err_body = redact_secrets(err.read().decode("utf-8", errors="replace"))
                move.write({"mizanseal_state": "error", "mizanseal_last_error": f"HTTP {err.code}: {err_body}"})
                continue
            except Exception as exc:
                move.write({"mizanseal_state": "error", "mizanseal_last_error": redact_secrets(exc)})
                continue

            if data.get("ok"):
                probs = data.get("problems") or []
                note = ", ".join(str(p) for p in probs) if probs else ""
                move.write({
                    "mizanseal_state": "staged",
                    "mizanseal_queue_id": str(data.get("id") or ""),
                    "mizanseal_last_error": note or False,
                })
            else:
                move.write({
                    "mizanseal_state": "error",
                    "mizanseal_last_error": redact_secrets(data.get("error") or json.dumps(data)),
                })

    def action_post(self):
        res = super().action_post()
        auto_push = self.env["ir.config_parameter"].sudo().get_param("mizanseal_eta.auto_push")
        if auto_push in ("1", "True", "true", True):
            self.filtered(lambda m: m.move_type in ("out_invoice", "out_refund") and m.state == "posted").action_mizanseal_push()
        return res
