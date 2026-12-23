# -*- coding: utf-8 -*-
"""Pure Python mapper from Odoo account.move dicts/records to MizanSeal ETA ingest payloads.

Kept framework-independent so unit and round-trip integration tests run without booting an Odoo server.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional

_DIGIT_TRANS = str.maketrans(
    "٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹",
    "01234567890123456789",
)
_SECRET_RE = re.compile(r"\b(?:mzs|whsec|msync|ck|cs)_[A-Za-z0-9]{6,}\b")


def ascii_digits(value: Any) -> str:
    return str(value or "").translate(_DIGIT_TRANS)


def clean_tax_id(value: Any) -> str:
    return re.sub(r"\D+", "", ascii_digits(value))


def redact_secrets(text: Any) -> str:
    return _SECRET_RE.sub("mzs_***", str(text or ""))


def format_iso_date(value: Any) -> str:
    if isinstance(value, datetime):
        dt = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if isinstance(value, date):
        return value.strftime("%Y-%m-%d")
    raw = ascii_digits(str(value or "")).strip()
    return raw[:32]


def map_move_dict(move: Dict[str, Any], settings: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Map an Odoo account.move dictionary into MizanSeal's normalized ingest payload."""
    cfg = settings or {}
    prefix = str(cfg.get("prefix") or "").strip()
    default_doc_kind = str(cfg.get("doc_kind") or "invoice").strip().lower()
    if default_doc_kind not in ("invoice", "receipt"):
        default_doc_kind = "invoice"

    raw_number = str(move.get("name") or move.get("id") or "").strip()
    number = f"{prefix}{raw_number}" if prefix and not raw_number.startswith(prefix) else raw_number

    move_type = str(move.get("move_type") or "out_invoice").strip().lower()
    doc_type = "credit" if move_type == "out_refund" else "invoice"

    currency = str(move.get("currency") or "EGP").strip().upper()[:3] or "EGP"
    exchange_rate = float(move.get("exchange_rate") or 0.0)

    partner = move.get("partner") or {}
    country = str(partner.get("country_code") or "EG").strip().upper()[:2]
    if not re.match(r"^[A-Z]{2}$", country):
        country = "EG"

    raw_vat = str(partner.get("vat") or "").strip()
    digits_vat = clean_tax_id(raw_vat)
    is_company = bool(partner.get("is_company"))
    if country != "EG":
        buyer_type = "F"
        buyer_id = re.sub(r"[^A-Za-z0-9\-_./]", "", ascii_digits(raw_vat))[:50]
    elif len(digits_vat) == 9:
        buyer_type = "B"
        buyer_id = digits_vat
    elif is_company and digits_vat:
        buyer_type = "B"
        buyer_id = digits_vat
    else:
        buyer_type = "P"
        buyer_id = digits_vat if len(digits_vat) == 14 else ""

    buyer = {
        "type": buyer_type,
        "name": str(partner.get("name") or "Cash Customer").strip()[:200],
        "id": buyer_id,
        "country": country,
        "governate": str(partner.get("state") or "").strip()[:100],
        "region_city": str(partner.get("city") or "").strip()[:100],
        "street": str(partner.get("street") or "").strip()[:200],
        "postal_code": str(partner.get("zip") or "").strip()[:30],
    }

    lines: List[Dict[str, Any]] = []
    extra_discount = 0.0
    for idx, line in enumerate(move.get("lines") or [], start=1):
        display_type = str(line.get("display_type") or "product")
        if display_type not in ("product", ""):
            continue
        subtotal = round(float(line.get("price_subtotal") or 0.0), 5)
        qty = float(line.get("quantity") or 0.0)
        if subtotal < 0:
            extra_discount += abs(float(line.get("price_total") or subtotal))
            continue
        if subtotal <= 0 or qty <= 0:
            continue

        egs_code = str(line.get("egs_code") or "").strip()
        sku = str(line.get("sku") or "").strip()
        code = egs_code or sku or f"ODOO-LINE-{idx}"

        vat_rate = round(float(line.get("vat_rate") if line.get("vat_rate") is not None else 0.0), 4)
        if vat_rate < 0:
            vat_rate = 0.0

        unit_price = round(subtotal / qty, 5)
        lines.append({
            "code": code,
            "name": str(line.get("name") or code).strip()[:200],
            "qty": round(qty, 5),
            "unit_price": unit_price,
            "net": subtotal,
            "vat_rate": vat_rate,
            "unit_type": str(line.get("unit_type") or "EA").strip()[:12] or "EA",
        })

    payload: Dict[str, Any] = {
        "number": number,
        "date": format_iso_date(move.get("invoice_date") or move.get("date")),
        "currency": currency,
        "type": doc_type,
        "doc_kind": "invoice" if buyer_type == "B" else default_doc_kind,
        "source_total": round(abs(float(move.get("amount_total") or 0.0)), 2),
        "buyer": buyer,
        "lines": lines,
    }

    if currency != "EGP" and exchange_rate > 0:
        payload["exchange_rate"] = round(exchange_rate, 6)
    if extra_discount > 0:
        payload["extra_discount"] = round(extra_discount, 5)
    if move.get("invoice_origin"):
        payload["sales_order_reference"] = str(move["invoice_origin"]).strip()[:100]
    if move.get("ref"):
        payload["purchase_order_reference"] = str(move["ref"]).strip()[:100]
    if move.get("narration"):
        payload["notes"] = re.sub(r"<[^>]+>", " ", str(move["narration"])).strip()[:1000]
    if doc_type == "credit" and move.get("reversed_eta_uuid"):
        payload["references"] = [str(move["reversed_eta_uuid"]).strip()]

    return payload
