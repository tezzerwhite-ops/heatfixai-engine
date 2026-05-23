"""
PDF Quote Generation Service
Uses ReportLab to create professional, branded PDF quotes.
"""

import io
import os
from datetime import datetime, timedelta
from typing import Optional
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm, cm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_RIGHT, TA_CENTER
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    Image, HRFlowable, PageBreak
)
from reportlab.platypus.flowables import HRFlowable
from reportlab.graphics.shapes import Drawing, Rect


# Brand colours
NAVY = colors.HexColor("#0F172A")  # Dark navy
DARK_NAVY = colors.HexColor("#1E293B")
ORANGE = colors.HexColor("#F97316")  # Orange accent
LIGHT_GREY = colors.HexColor("#F1F5F9")
MEDIUM_GREY = colors.HexColor("#94A3B8")
WHITE = colors.white
BLACK = colors.black


def generate_quote_pdf(
    quote: dict,
    company_name: str = "Your Company",
    company_address: str = "",
    company_phone: str = "",
    company_email: str = "",
    company_registration: str = "",
    logo_path: Optional[str] = None,
) -> bytes:
    """Generate a professional PDF quote and return as bytes."""

    buffer = io.BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
    )

    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle(
        "QuoteTitle",
        parent=styles["Heading1"],
        fontSize=20,
        textColor=NAVY,
        spaceAfter=6,
        fontName="Helvetica-Bold",
    )
    subtitle_style = ParagraphStyle(
        "QuoteSubtitle",
        parent=styles["Normal"],
        fontSize=11,
        textColor=MEDIUM_GREY,
        spaceAfter=12,
    )
    section_style = ParagraphStyle(
        "SectionHeader",
        parent=styles["Heading2"],
        fontSize=14,
        textColor=NAVY,
        spaceBefore=16,
        spaceAfter=8,
        fontName="Helvetica-Bold",
    )
    company_name_style = ParagraphStyle(
        "CompanyName",
        parent=styles["Normal"],
        fontSize=16,
        textColor=ORANGE,
        fontName="Helvetica-Bold",
    )
    label_style = ParagraphStyle(
        "Label",
        parent=styles["Normal"],
        fontSize=9,
        textColor=MEDIUM_GREY,
        fontName="Helvetica",
    )
    value_style = ParagraphStyle(
        "Value",
        parent=styles["Normal"],
        fontSize=10,
        textColor=NAVY,
        fontName="Helvetica",
    )
    normal_style = ParagraphStyle(
        "NormalText",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#334155"),
        fontName="Helvetica",
        leading=14,
    )

    # Build story
    story = []

    # --- HEADER ---
    header_data = []
    if logo_path and os.path.exists(logo_path):
        left_col = [Image(logo_path, width=50 * mm, height=15 * mm, kind="proportional")]
    else:
        left_col = [Paragraph(f"<font color='{ORANGE}'>⚡</font>", ParagraphStyle("logo", fontSize=28))]

    right_col = [
        Paragraph(f"<b>{company_name}</b>" if company_name else "<b>Trade Professional</b>", company_name_style),
    ]
    if company_address:
        right_col.append(Paragraph(company_address, value_style))
    if company_phone:
        right_col.append(Paragraph(company_phone, value_style))
    if company_email:
        right_col.append(Paragraph(company_email, value_style))
    if company_registration:
        right_col.append(Paragraph(f"Company Reg: {company_registration}", label_style))

    header_table = Table(
        [[left_col, right_col]],
        colWidths=[80 * mm, 90 * mm],
    )
    header_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ALIGN", (1, 0), (1, 0), "RIGHT"),
    ]))
    story.append(header_table)

    story.append(HRFlowable(
        width="100%",
        thickness=1,
        color=ORANGE,
        spaceBefore=8,
        spaceAfter=16,
    ))

    # --- QUOTE TITLE ---
    story.append(Paragraph(f"<font color='{ORANGE}'>QUOTATION</font>", title_style))
    story.append(Paragraph(f"<b>{quote.get('job_title', 'Job Quote')}</b>", subtitle_style))

    # --- QUOTE DETAILS TABLE ---
    quote_ref = quote.get("reference", "QT-0001")
    created = quote.get("created_at", datetime.utcnow())
    if isinstance(created, str):
        try:
            created = datetime.fromisoformat(created)
        except:
            created = datetime.utcnow()
    valid_until = created + timedelta(days=quote.get("valid_until_days", 30))
    customer_name = quote.get("customer_name", "")

    details = [
        ["Quote Reference:", quote_ref],
        ["Date:", created.strftime("%d %B %Y")],
        ["Valid Until:", valid_until.strftime("%d %B %Y")],
    ]
    if customer_name:
        details.insert(0, ["Customer:", customer_name])

    detail_table = Table(details, colWidths=[40 * mm, 80 * mm])
    detail_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("TEXTCOLOR", (0, 0), (0, -1), NAVY),
        ("TEXTCOLOR", (1, 0), (1, -1), colors.HexColor("#334155")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("ALIGN", (0, 0), (0, -1), "RIGHT"),
        ("RIGHTPADDING", (0, 0), (0, -1), 8),
    ]))
    story.append(detail_table)
    story.append(Spacer(1, 8 * mm))

    # --- SCOPE OF WORK ---
    if quote.get("job_description"):
        story.append(Paragraph("Scope of Work", section_style))
        story.append(Paragraph(quote["job_description"], normal_style))
        story.append(Spacer(1, 4 * mm))

    # --- LINE ITEMS TABLE ---
    story.append(Paragraph("Price Breakdown", section_style))

    # Build table data
    table_header = ["Description", "Category", "Qty/Hrs", "Unit Price", "Total"]
    table_data = [table_header]

    line_items = quote.get("line_items", [])
    if not line_items:
        # Build from labour and materials if line_items empty
        for item in quote.get("labour_items", []):
            line_items.append({
                "description": item.get("description", ""),
                "category": "labour",
                "quantity": item.get("hours", 0),
                "unit_price": item.get("rate", 0),
                "total": item.get("total", 0),
            })
        for item in quote.get("materials_items", []):
            line_items.append({
                "description": item.get("description", ""),
                "category": "materials",
                "quantity": item.get("quantity", 1),
                "unit_price": item.get("unit_price", 0),
                "total": item.get("total", 0),
            })

    for item in line_items:
        cat = item.get("category", "labour")
        cat_display = "Labour" if cat == "labour" else "Materials"
        table_data.append([
            item.get("description", ""),
            cat_display,
            f"{item.get('quantity', 0):.1f}",
            f"£{item.get('unit_price', 0):,.2f}",
            f"£{item.get('total', 0):,.2f}",
        ])

    col_widths = [65 * mm, 25 * mm, 20 * mm, 30 * mm, 30 * mm]

    t = Table(table_data, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle([
        # Header
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 9),
        # Body
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 1), (-1, -1), 9),
        ("TEXTCOLOR", (0, 1), (-1, -1), colors.HexColor("#334155")),
        # Alternating row colours
        ("BACKGROUND", (0, 1), (-1, 1), LIGHT_GREY),
        # Alignment
        ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
        ("ALIGN", (0, 0), (1, -1), "LEFT"),
        # Padding
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        # Grid lines
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("LINEBELOW", (0, 0), (-1, 0), 1.5, ORANGE),
    ]))
    story.append(t)

    # --- TOTALS ---
    story.append(Spacer(1, 6 * mm))

    total_labour = quote.get("total_labour", 0)
    total_materials = quote.get("total_materials", 0)
    subtotal = quote.get("subtotal", total_labour + total_materials)
    vat_amount = quote.get("vat_amount", 0)
    total = quote.get("total", subtotal + vat_amount)
    vat_rate = quote.get("vat_rate", 20)

    totals_data = [
        ["Labour:", f"£{total_labour:,.2f}"],
        ["Materials:", f"£{total_materials:,.2f}"],
        ["Subtotal:", f"£{subtotal:,.2f}"],
        [f"VAT ({vat_rate:.0f}%):", f"£{vat_amount:,.2f}"],
    ]

    totals_table = Table(totals_data, colWidths=[120 * mm, 50 * mm])
    totals_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("TEXTCOLOR", (0, 0), (0, -1), NAVY),
        ("TEXTCOLOR", (1, 0), (1, -1), colors.HexColor("#334155")),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LINEBELOW", (0, 2), (-1, 2), 0.5, colors.HexColor("#CBD5E1")),
    ]))
    story.append(totals_table)

    # Grand Total
    story.append(Spacer(1, 3 * mm))
    grand_total_data = [["TOTAL:", f"£{total:,.2f}"]]
    gt = Table(grand_total_data, colWidths=[120 * mm, 50 * mm])
    gt.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, 0), "Helvetica-Bold"),
        ("FONTNAME", (1, 0), (1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 13),
        ("TEXTCOLOR", (0, 0), (0, 0), NAVY),
        ("TEXTCOLOR", (1, 0), (1, 0), ORANGE),
        ("ALIGN", (1, 0), (1, 0), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT_GREY),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(gt)

    # --- TERMS ---
    if quote.get("terms"):
        story.append(Spacer(1, 10 * mm))
        story.append(Paragraph("Terms & Conditions", section_style))
        story.append(Paragraph(quote["terms"], normal_style))

    # --- FOOTER ---
    story.append(Spacer(1, 15 * mm))
    story.append(HRFlowable(width="100%", thickness=0.5, color=MEDIUM_GREY))
    story.append(Spacer(1, 3 * mm))

    footer_text = f"Generated by {company_name or 'Trade Professional'} | "
    footer_text += f"This quote is valid until {valid_until.strftime('%d/%m/%Y')}"
    if company_registration:
        footer_text += f" | Company Registration: {company_registration}"

    footer_style = ParagraphStyle(
        "Footer",
        parent=styles["Normal"],
        fontSize=8,
        textColor=MEDIUM_GREY,
        alignment=TA_CENTER,
    )
    story.append(Paragraph(footer_text, footer_style))

    # Build PDF
    doc.build(story)
    pdf_bytes = buffer.getvalue()
    buffer.close()

    return pdf_bytes
