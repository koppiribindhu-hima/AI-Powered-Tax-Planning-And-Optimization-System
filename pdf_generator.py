"""ReportLab PDF tax report generator for Tax Saving Assistant."""

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

NAVY = colors.HexColor("#0B2545")
NAVY_LIGHT = colors.HexColor("#134074")
ICE_BG = colors.HexColor("#EEF4FA")
SUCCESS_BG = colors.HexColor("#E8F5E9")
SUCCESS_TEXT = colors.HexColor("#1B5E20")
BORDER = colors.HexColor("#CBD5E1")
MUTED = colors.HexColor("#475569")


def _rs(amount: float) -> str:
    """Format INR using ASCII 'Rs.' so built-in PDF Helvetica renders cleanly."""
    sign = "-" if amount < 0 else ""
    value = abs(round(float(amount or 0)))
    s = str(value)
    if len(s) <= 3:
        return f"{sign}Rs. {s}"
    last3 = s[-3:]
    rest = s[:-3]
    groups = []
    while len(rest) > 2:
        groups.insert(0, rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.insert(0, rest)
    return f"{sign}Rs. {','.join(groups)},{last3}"


def _esc(text: str) -> str:
    return (
        str(text or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("₹", "Rs. ")
    )


def generate_tax_report_pdf(
    output_path: Path,
    user: Dict[str, Any],
    income: Dict[str, Any],
    deductions: Dict[str, Any],
    comparison: Dict[str, Any],
    recommendations: List[Dict[str, Any]],
    ai_summary: str,
) -> Path:
    """Generate a clean, professional PDF tax planning report."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=1.6 * cm,
        leftMargin=1.6 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
        title=f"Tax Planning Report FY {comparison['financial_year']}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "BannerTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=19,
        textColor=colors.white,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "BannerSub",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        textColor=colors.HexColor("#DBEAFE"),
    )
    section_style = ParagraphStyle(
        "SectionTitle",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12.5,
        textColor=NAVY,
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#1E293B"),
    )
    muted_style = ParagraphStyle(
        "Muted",
        parent=styles["Normal"],
        fontName="Helvetica-Oblique",
        fontSize=7.8,
        leading=11,
        textColor=MUTED,
    )

    fy = comparison["financial_year"]
    ay = comparison["assessment_year"]
    old_r = comparison["old"]
    new_r = comparison["new"]
    generated_str = datetime.now().strftime("%d %b %Y, %I:%M %p")

    story: List[Any] = []

    # Header banner
    banner_data = [
        [
            Paragraph("Tax Saving Assistant", title_style),
        ],
        [
            Paragraph(
                f"AI-Powered Indian Income Tax Planning Report  |  FY {fy} (AY {ay})  |  Generated: {generated_str}",
                subtitle_style,
            )
        ],
    ]
    banner = Table(banner_data, colWidths=[17.8 * cm])
    banner.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), NAVY),
                ("LEFTPADDING", (0, 0), (-1, -1), 14),
                ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                ("TOPPADDING", (0, 0), (0, 0), 12),
                ("BOTTOMPADDING", (0, 1), (0, 1), 12),
            ]
        )
    )
    story.append(banner)
    story.append(Spacer(1, 10))

    # Taxpayer summary strip
    age_map = {
        "below_60": "Below 60 yrs",
        "senior_60_80": "Senior (60–79 yrs)",
        "super_senior_80_plus": "Super Senior (80+ yrs)",
    }
    meta_table = Table(
        [
            [
                Paragraph(f"<b>Taxpayer:</b> {_esc(user.get('full_name', 'Taxpayer'))}", body_style),
                Paragraph(f"<b>Age Category:</b> {age_map.get(user.get('age_group', 'below_60'), 'Below 60 yrs')}", body_style),
            ],
            [
                Paragraph(f"<b>Employment:</b> {_esc(str(user.get('employment_type', 'private')).title())} Sector", body_style),
                Paragraph(f"<b>City:</b> {_esc(user.get('city', '-'))}", body_style),
            ],
        ],
        colWidths=[8.9 * cm, 8.9 * cm],
    )
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), ICE_BG),
                ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 8))

    # Recommendation highlight box
    rec_box = Table(
        [
            [
                Paragraph(
                    f"<b>Recommended Regime: {_esc(comparison['recommended_name'])}</b><br/>"
                    f"{_esc(comparison['reason'])}",
                    ParagraphStyle("RecTxt", parent=body_style, textColor=SUCCESS_TEXT, fontSize=9.5, leading=13.5),
                ),
                Paragraph(
                    f"<b>Potential Tax Savings</b><br/><font size='14'>{_rs(comparison['potential_savings'])}</font>",
                    ParagraphStyle("RecAmt", parent=body_style, textColor=SUCCESS_TEXT, alignment=1),
                ),
            ]
        ],
        colWidths=[12.6 * cm, 5.2 * cm],
    )
    rec_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), SUCCESS_BG),
                ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#81C784")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(rec_box)

    # 1. Income Details
    story.append(Paragraph("1. Annual Income Details", section_style))
    inc_rows = [
        ["Income Head", "Amount (INR)"],
        ["Annual Salary", _rs(income.get("annual_salary", 0))],
        ["Annual Bonus", _rs(income.get("annual_bonus", 0))],
        ["Income from House Property", _rs(income.get("house_property_income", 0))],
        ["Business / Professional Income", _rs(income.get("business_income", 0))],
        [f"Capital Gains ({_esc(str(income.get('capital_gains_type', 'slab')).upper())})", _rs(income.get("capital_gains", 0))],
        ["Other Sources of Income", _rs(income.get("other_sources_income", 0))],
        ["Interest Income", _rs(income.get("interest_income", 0))],
        ["Gross Total Income", _rs(old_r["gross_total_income"])],
    ]
    inc_table = Table(inc_rows, colWidths=[12.8 * cm, 5.0 * cm], repeatRows=1)
    inc_table.setStyle(_standard_table_style(highlight_last=True))
    story.append(inc_table)

    # 2. Deductions Breakdown
    story.append(Paragraph("2. Deductions &amp; Exemptions Summary", section_style))
    old_d_map = {d["key"]: d for d in old_r["deduction_details"]}
    new_d_map = {d["key"]: d for d in new_r["deduction_details"]}
    ded_rows = [["Deduction / Exemption", "Entered", "Old Regime Eligible", "New Regime Eligible"]]
    for d in old_r["deduction_details"]:
        key = d["key"]
        nd = new_d_map.get(key, {"eligible": 0})
        if d["entered"] > 0 or d["eligible"] > 0 or nd["eligible"] > 0:
            ded_rows.append(
                [
                    _esc(d["label"]),
                    _rs(d["entered"]),
                    _rs(d["eligible"]),
                    _rs(nd["eligible"]),
                ]
            )
    ded_rows.append(
        [
            "Total Eligible Deductions",
            "",
            _rs(old_r["total_deductions"]),
            _rs(new_r["total_deductions"]),
        ]
    )
    ded_table = Table(ded_rows, colWidths=[8.0 * cm, 3.2 * cm, 3.3 * cm, 3.3 * cm], repeatRows=1)
    ded_table.setStyle(_standard_table_style(highlight_last=True))
    story.append(ded_table)

    # 3. Old vs New Regime Tax Calculation & Comparison
    story.append(Paragraph("3. Old vs New Tax Regime Calculation &amp; Comparison", section_style))
    cmp_rows = [
        ["Tax Component", "Old Tax Regime", "New Tax Regime (Default)"],
        ["Gross Total Income", _rs(old_r["gross_total_income"]), _rs(new_r["gross_total_income"])],
        ["Less: Eligible Deductions", _rs(-old_r["total_deductions"]), _rs(-new_r["total_deductions"])],
        ["Taxable Income (rounded u/s 288A)", _rs(old_r["taxable_income"]), _rs(new_r["taxable_income"])],
        ["Tax at Slab Rates", _rs(old_r["slab_tax"]), _rs(new_r["slab_tax"])],
        ["Special Capital Gains Tax", _rs(old_r["special_cg_tax"]), _rs(new_r["special_cg_tax"])],
        ["Less: Section 87A Rebate", _rs(-old_r["rebate_87a"]), _rs(-new_r["rebate_87a"])],
        ["Less: Marginal Relief", _rs(-(old_r["rebate_marginal_relief"] + old_r["surcharge_marginal_relief"])), _rs(-(new_r["rebate_marginal_relief"] + new_r["surcharge_marginal_relief"]))],
        ["Add: Surcharge", _rs(old_r["surcharge"]), _rs(new_r["surcharge"])],
        ["Add: Health & Education Cess (4%)", _rs(old_r["cess"]), _rs(new_r["cess"])],
        ["Final Tax Payable (rounded u/s 288B)", _rs(old_r["final_tax_payable"]), _rs(new_r["final_tax_payable"])],
        ["Effective Tax Rate", f"{old_r['effective_tax_rate']:.2f}%", f"{new_r['effective_tax_rate']:.2f}%"],
    ]
    cmp_table = Table(cmp_rows, colWidths=[8.6 * cm, 4.6 * cm, 4.6 * cm], repeatRows=1)
    cmp_table.setStyle(_standard_table_style(highlight_row_index=10))
    story.append(cmp_table)

    # 4. Slab Breakdown side by side (stacked cleanly)
    story.append(Paragraph("4. Tax Slab Breakdown", section_style))
    for label, res in [("New Tax Regime Slabs", new_r), ("Old Tax Regime Slabs", old_r)]:
        story.append(Paragraph(f"<b>{label}</b> (Normal Taxable Income: {_rs(res['normal_taxable_income'])})", body_style))
        s_rows = [["Income Slab", "Rate", "Taxable in Slab", "Tax"]]
        for s in res["slab_breakdown"]:
            if s["taxable_in_slab"] > 0 or s["rate_pct"] == 0:
                s_rows.append([_esc(s["range"]), f"{s['rate_pct']}%", _rs(s["taxable_in_slab"]), _rs(s["tax"])])
        st = Table(s_rows, colWidths=[6.8 * cm, 2.2 * cm, 4.4 * cm, 4.4 * cm], repeatRows=1)
        st.setStyle(_standard_table_style())
        story.append(st)
        story.append(Spacer(1, 6))

    # 5. AI & Personalised Recommendations
    story.append(Paragraph("5. AI-Generated Summary &amp; Personalised Recommendations", section_style))
    for line in (ai_summary or "").splitlines():
        clean = line.strip()
        if clean:
            story.append(Paragraph(_esc(clean), body_style))
    story.append(Spacer(1, 6))

    if recommendations:
        rec_rows = [["Category", "Recommendation", "Eligibility / Notes"]]
        for rec in recommendations[:6]:
            rec_rows.append(
                [
                    Paragraph(_esc(rec.get("category", "")), body_style),
                    Paragraph(f"<b>{_esc(rec.get('title', ''))}</b><br/>{_esc(rec.get('summary', ''))}", body_style),
                    Paragraph(_esc(rec.get("eligibility", "")), body_style),
                ]
            )
        rt = Table(rec_rows, colWidths=[3.2 * cm, 8.6 * cm, 6.0 * cm], repeatRows=1)
        rt.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), NAVY_LIGHT),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 8.5),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ICE_BG]),
                    ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(rt)

    story.append(Spacer(1, 12))
    story.append(
        Paragraph(
            "Disclaimer: This report is generated by Tax Saving Assistant for educational and tax-planning "
            "purposes using verified statutory slabs and deduction limits for FY "
            f"{fy}. It does not constitute formal tax, legal, or investment advice. Please verify all "
            "eligibility conditions, supporting documents, and statutory updates before filing your return.",
            muted_style,
        )
    )

    doc.build(story)
    return output_path


def _standard_table_style(highlight_last: bool = False, highlight_row_index: int = -1) -> TableStyle:
    cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), NAVY_LIGHT),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 9),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 1), (-1, -1), 8.8),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ICE_BG]),
        ("GRID", (0, 0), (-1, -1), 0.45, BORDER),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("ALIGN", (0, 0), (0, -1), "LEFT"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]
    if highlight_last:
        cmds.extend(
            [
                ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#DCE7F3")),
                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ("TEXTCOLOR", (0, -1), (-1, -1), NAVY),
            ]
        )
    if highlight_row_index > 0:
        cmds.extend(
            [
                ("BACKGROUND", (0, highlight_row_index), (-1, highlight_row_index), colors.HexColor("#DCE7F3")),
                ("FONTNAME", (0, highlight_row_index), (-1, highlight_row_index), "Helvetica-Bold"),
                ("TEXTCOLOR", (0, highlight_row_index), (-1, highlight_row_index), NAVY),
            ]
        )
    return TableStyle(cmds)
