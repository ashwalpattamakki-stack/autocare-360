"""Invoice and vehicle history PDFs."""

import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

_STYLES = getSampleStyleSheet()


def _text(value, style: str = "BodyText") -> Paragraph:
    # Paragraph reads its input as markup, so user text must be escaped.
    return Paragraph(escape(str(value)), _STYLES[style])


def _table(header: list[str], rows: list[list], widths: list[int]) -> Table:
    table = Table(
        [header, *[[_text(cell) for cell in row] for row in rows]], colWidths=widths, repeatRows=1
    )
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0b4ea2")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("LINEBELOW", (0, 1), (-1, -1), 0.5, colors.lightgrey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    return table


def _build(title: str, parts: list) -> bytes:
    buffer = io.BytesIO()
    SimpleDocTemplate(buffer, pagesize=A4, title=title).build([_text(title, "Title"), *parts])
    return buffer.getvalue()


def invoice(job: dict, garage: dict, number: str, issued: str, net, vat, total) -> bytes:
    rows = [
        [l["description"], l["quantity"], f"€{l['unit_price']:.2f}", f"{l['vat_rate']}%"]
        for l in job["lines"]
    ]
    return _build(f"Invoice {number}", [
        _text(garage["name"], "Heading3"), _text(garage["address"]),
        _text(f"Date: {issued}"), _text(f"Customer: {job['owner_name']}"),
        _text(f"Vehicle: {job['vehicle_label']}"), Spacer(1, 12),
        _table(["Item", "Quantity", "Unit price", "VAT rate"], rows, [220, 70, 80, 70]),
        Spacer(1, 12), _text(f"Net: €{net:.2f}"), _text(f"VAT: €{vat:.2f}"),
        _text(f"Total: €{total:.2f}", "Heading3"),
    ])


def history(vehicle: dict, services: list[dict]) -> bytes:
    rows = [
        [s["on"], f"{int(s['km']):,} km", s["type"], s["garage"], s["notes"]]
        for s in sorted(services, key=lambda s: s["on"])
    ]
    return _build(f"Service history: {vehicle['reg']}", [
        _text(f"{vehicle['make']} {vehicle['model']}, {vehicle['year']}"),
        _text(f"VIN: {vehicle['vin'] or 'not recorded'}"), Spacer(1, 12),
        _table(["Date", "Mileage", "Service", "Garage", "Notes"], rows, [65, 70, 100, 95, 120])
        if rows else _text("No services recorded."),
    ])
