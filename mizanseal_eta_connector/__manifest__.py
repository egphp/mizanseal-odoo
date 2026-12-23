# -*- coding: utf-8 -*-
{
    "name": "MizanSeal Egyptian ETA e-Invoice & e-Receipt Connector",
    "summary": "Stage Odoo customer invoices and credit notes directly to MizanSeal for Egyptian ETA USB e-Token signing (CAdES-BES) and SAP Form 10 reporting.",
    "description": """
MizanSeal Egyptian ETA Connector (ميزان سيل — الفاتورة والإيصال الإلكتروني)
==========================================================================

Automatically or manually stage posted Odoo Customer Invoices (`out_invoice`)
and Credit Notes (`out_refund`) to your MizanSeal cloud queue on `egphp.com`,
ready for one-click review and local USB e-Token signing (`CAdES-BES`) on Windows,
macOS, Ubuntu, Chrome, Edge, Firefox, or Safari.

Key Features:
- B2B (9-digit Egyptian Tax ID with Arabic-Indic digit normalization), B2C, and Foreign (`F`) buyer mapping.
- Per-product ETA `EGS` / `GS1` item code field (`x_mizanseal_egs_code`) with automatic fallback to Internal Reference (`SKU`).
- Instant Egyptian Taxpayer Lookup button on Customer (`res.partner`) cards.
- Credit Note reference linking and strict `source_total` verification before approval.
- Zero vendor lock-in: standard LGPL-3 open-source connector communicating over HTTPS TLS with your own MizanSeal API token.
""",
    "version": "17.0.1.0.0",
    "category": "Accounting/Localizations/EDI",
    "author": "EGPHP — MizanSeal",
    "website": "https://mizanseal.com",
    "support": "support@egphp.com",
    "license": "LGPL-3",
    "depends": ["account"],
    "data": [
        "security/ir.model.access.csv",
        "views/res_config_settings_views.xml",
        "views/account_move_views.xml",
        "views/product_partner_views.xml",
    ],
    "images": ["static/description/banner.png"],
    "installable": True,
    "application": False,
    "auto_install": False,
}
