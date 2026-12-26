"""Build a polished executive PDF report: reports/zippto_final_report.pdf."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm, inch
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from src.config import FIGURES_DIR, PROCESSED_DATA_DIR, REPORTS_DIR, ensure_output_dirs

INDIGO = colors.HexColor("#312E81")
ACCENT = colors.HexColor("#4F46E5")
DARK = colors.HexColor("#0F172A")
SLATE = colors.HexColor("#475569")
LIGHT_BG = colors.HexColor("#F1F5F9")
GRID = colors.HexColor("#CBD5E1")
WARN_BG = colors.HexColor("#FEF2F2")
OK_BG = colors.HexColor("#ECFDF5")


def _safe_inr(text: str) -> str:
    """Replace Unicode Rupee symbol with INR for built-in PDF Type1 Helvetica compatibility."""
    return str(text).replace("₹", "INR ").replace("≥", ">=").replace("≤", "<=").replace("−", "-")


def _make_table(data: list[list[str]], col_widths: list[float], header_bg=INDIGO, font_size: float = 8.0) -> Table:
    hdr_style = ParagraphStyle(
        "TblHdr",
        fontName="Helvetica-Bold",
        fontSize=font_size,
        leading=font_size + 2.5,
        textColor=colors.white,
    )
    cell_style = ParagraphStyle(
        "TblCell",
        fontName="Helvetica",
        fontSize=font_size,
        leading=font_size + 2.8,
        textColor=DARK,
    )

    def _fmt_cell(val: str, style: ParagraphStyle) -> Paragraph:
        # Preserve intentional <br/> breaks while escaping XML special chars safely
        safe = _safe_inr(val).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        safe = safe.replace("&lt;br/&gt;", "<br/>")
        return Paragraph(safe, style)

    clean_data = [
        [_fmt_cell(c, hdr_style) if r_idx == 0 else _fmt_cell(c, cell_style) for c in row]
        for r_idx, row in enumerate(data)
    ]
    t = Table(clean_data, colWidths=col_widths, repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), header_bg),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
                ("GRID", (0, 0), (-1, -1), 0.4, GRID),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
            ]
        )
    )
    return t


def _add_fig(story: list, filename: str, width_cm: float = 17.0, caption: str = "", cap_style=None) -> None:
    path = FIGURES_DIR / filename
    if path.is_file():
        img = Image(str(path))
        aspect = img.imageHeight / float(img.imageWidth)
        img.drawWidth = width_cm * cm
        img.drawHeight = width_cm * cm * aspect
        story.append(img)
        if caption and cap_style:
            story.append(Paragraph(_safe_inr(caption), cap_style))
        story.append(Spacer(1, 0.25 * cm))


def build_pdf(out_path: Path | None = None) -> Path:
    ensure_output_dirs()
    pdf_path = out_path or (REPORTS_DIR / "zippto_final_report.pdf")

    styles = getSampleStyleSheet()
    title_s = ParagraphStyle("TitleZ", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=24, textColor=INDIGO, leading=28, spaceAfter=8)
    sub_s = ParagraphStyle("SubZ", parent=styles["Normal"], fontSize=11, textColor=SLATE, leading=15, spaceAfter=14)
    h1_s = ParagraphStyle("H1Z", parent=styles["Heading1"], fontName="Helvetica-Bold", fontSize=14, textColor=INDIGO, spaceBefore=10, spaceAfter=5)
    h2_s = ParagraphStyle("H2Z", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=10.5, textColor=DARK, spaceBefore=6, spaceAfter=3)
    body_s = ParagraphStyle("BodyZ", parent=styles["Normal"], fontSize=9.2, textColor=DARK, leading=13, spaceAfter=5)
    cap_s = ParagraphStyle("CapZ", parent=styles["Normal"], fontSize=7.8, textColor=SLATE, alignment=1, spaceBefore=2)

    ans_df = pd.read_csv(PROCESSED_DATA_DIR / "business_answers.csv")
    nd_df = pd.read_csv(PROCESSED_DATA_DIR / "unit_economics_night_day.csv")
    be_df = pd.read_csv(PROCESSED_DATA_DIR / "unit_economics_breakeven.csv")
    exp_df = pd.read_csv(PROCESSED_DATA_DIR / "experiment_summary.csv")
    wk_exp = pd.read_csv(PROCESSED_DATA_DIR / "experiment_weekly.csv")
    sp_df = pd.read_csv(PROCESSED_DATA_DIR / "spillover_analysis.csv")
    fc_eval = pd.read_csv(PROCESSED_DATA_DIR / "forecast_eval.csv")
    fc_wk = pd.read_csv(PROCESSED_DATA_DIR / "forecast_next_4w_weekly.csv")
    dq_df = pd.read_csv(PROCESSED_DATA_DIR / "cleaning_summary.csv")
    diag = json.loads((PROCESSED_DATA_DIR / "cleaning_diagnostics.json").read_text(encoding="utf-8"))

    story: list = []

    # ---- PAGE 1: COVER & EXECUTIVE CFO SUMMARY ----
    story.append(Spacer(1, 0.8 * cm))
    story.append(Paragraph("ZIPTTO NIGHT OWL", ParagraphStyle("Eyebrow", fontName="Helvetica-Bold", fontSize=10, textColor=ACCENT, spaceAfter=4)))
    story.append(Paragraph("End-to-End Business Analytics<br/>&amp; Strategy Report", title_s))
    story.append(Paragraph("16-Week Dark-Store Grocery Delivery Case Study (3 Aug - 22 Nov 2026) | 4 Cities | 42,000 Randomized Users | DuckDB + Python + Statistical Testing", sub_s))

    verdict_tbl = Table(
        [[Paragraph("<b>STRATEGIC RECOMMENDATION: MODIFY (DO NOT EXPAND · DO NOT BLANKET-KILL)</b><br/>"
                    "End the free-delivery subsidy immediately, restore the INR 25 night delivery fee, keep Bengaluru &amp; Mumbai live "
                    "(both flip profitable at INR 25 fee), and consolidate Hyderabad &amp; Gurugram from 4 to 2 night hub stores each "
                    "(break-even requires >=80-81% retention). Projected 8-wk swing (85% H/G retention assumption): <b>INR -6.32 L loss to +INR 1.82 L profit</b> "
                    "(annualized <b>+INR 11.81 L</b> vs -INR 41.05 L run-rate; conservative Wk 8 / control-scaled range: +INR 0.58 L to +1.38 L / 8 wks).",
                    ParagraphStyle("V", fontSize=9.5, leading=13.5, textColor=DARK))]],
        colWidths=[17.0 * cm],
    )
    verdict_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), OK_BG),
        ("LINEBEFORE", (0, 0), (0, -1), 4, colors.HexColor("#10B981")),
        ("LEFTPADDING", (0, 0), (-1, -1), 12), ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 10), ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(verdict_tbl)
    story.append(Spacer(1, 0.45 * cm))

    # Headline KPI Grid
    kpi_data = [
        ["Clean Delivered Orders", "Night Order Share", "Night CM / Order", "Day CM / Order", "Free-Delivery Lift (Wk 8)"],
        [f"{diag['delivered_orders_clean']:,}", "16.89% (29,343)", "INR -21.52", "INR +97.17", "-0.03% (p = 0.994)"],
    ]
    kpi_t = Table(kpi_data, colWidths=[3.4 * cm] * 5)
    kpi_t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), LIGHT_BG),
        ("TEXTCOLOR", (0, 0), (-1, 0), SLATE),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 7.4),
        ("FONTSIZE", (0, 1), (-1, 1), 10.5),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.5, GRID),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    story.append(kpi_t)
    story.append(Spacer(1, 0.45 * cm))

    story.append(Paragraph("Three Strongest Pieces of Evidence", h2_s))
    story.append(Paragraph(
        "<b>1. Two-Speed City Profitability:</b> Variable margin before fixed store cost is nearly identical across cities "
        "(INR 47.68 - 49.65/order). Bengaluru (45.0 orders/store-night, INR -1.77/order) and Mumbai (40.1, INR -9.41/order) "
        "sit near break-even (~47.2), while Hyderabad (22.6, INR -52.14) and Gurugram (23.4, INR -50.65) drive <b>83.8% (INR -5.29 L)</b> of total losses.",
        body_s,
    ))
    story.append(Paragraph(
        "<b>2. Novelty Effect Fully Decayed:</b> Free delivery lifted night orders/user by +14.85% overall (0.7467 vs 0.6501, p=1.66e-10) "
        "via higher frequency among existing buyers (+12.97%), NOT conversion (21.53% vs 21.18%, p=0.377). Weekly lift collapsed from "
        "<b>+36.6% (Wk 1) to +7.5% (Wk 7, n.s.) to -0.03% (Wk 8, p=0.994)</b> while destroying 4.5x more margin per user (INR -24.58 vs -5.41).",
        body_s,
    ))
    story.append(Paragraph(
        "<b>3. Zero Daytime Habit Spillover:</b> Growth's habit thesis is not supported. Randomized ITT DiD finds no significant gain "
        "in daytime orders (+0.039 delta orders, p=0.125), nor does any pre-launch frequency stratum (p >= 0.155).",
        body_s,
    ))
    story.append(Spacer(1, 0.35 * cm))
    _add_fig(story, "07_weekly_orders_16w.png", width_cm=16.8, caption="Figure 1: 16-week delivered order trend showing Week 9 Night Owl launch (28 Sep 2026).", cap_style=cap_s)

    story.append(PageBreak())

    # ---- PAGE 2: 12 BUSINESS QUESTIONS ----
    story.append(Paragraph("1. Verified Answers to All 12 Business Questions", h1_s))
    story.append(Paragraph(
        "All metrics computed on cleaned, deduplicated, non-test DELIVERED orders in IST. "
        "Every answer reconciled independently between DuckDB SQL (sql/business_questions.sql) and Pandas Python (21/21 checks passed).",
        body_s,
    ))
    q_rows = [["ID", "Business Question", "Verified Answer"]]
    for r in ans_df.itertuples():
        ans_text = str(r.answer)
        if r.question_id == "Q2":
            # Stack the 4 ranked cities cleanly on separate lines inside the table cell
            ans_text = ans_text.replace(" | ", "<br/>")
        q_rows.append([r.question_id, r.question, ans_text])
    story.append(_make_table(q_rows, [1.2 * cm, 7.0 * cm, 8.8 * cm], font_size=7.8))
    story.append(Spacer(1, 0.35 * cm))

    story.append(Paragraph("2. Data Quality &amp; Cleaning Waterfall", h1_s))
    _add_fig(story, "08_data_cleaning_waterfall.png", width_cm=12.6, caption="Figure 2: Reconciliation from 340,249 raw CSV rows to 316,981 clean delivered orders.", cap_style=cap_s)
    dq_rows = [["ID", "Data Quality Issue", "Affected", "Before -> After"]]
    for r in dq_df.itertuples():
        dq_rows.append([r.issue_id, r.issue, f"{int(r.rows_affected):,}", f"{int(r.before_count):,} -> {int(r.after_count):,}"])
    story.append(_make_table(dq_rows, [1.4 * cm, 9.2 * cm, 2.2 * cm, 4.2 * cm], font_size=6.9))

    story.append(PageBreak())

    # ---- PAGE 3: UNIT ECONOMICS & CITY BREAK-EVEN ----
    story.append(Paragraph("3. Unit Economics &amp; Contribution Margin Model", h1_s))
    story.append(Paragraph(
        "Formula (cost_sheet.json): Net Revenue = 22% x (GMV - Discount) + Delivery Fee. "
        "Packaging = INR 7/order. Rider cost = INR 58 (00-03h), INR 42 (04-05h, 22-23h), INR 34 (06-21h). "
        "Night store fixed cost = INR 2,300 x 16 night-enabled stores x 56 nights = INR 20,60,800 (896 store-nights; 0 zero-order nights).",
        body_s,
    ))
    _add_fig(story, "01_unit_economics_bridge.png", width_cm=16.8, caption="Figure 3: Per-order contribution margin bridge comparing Night (INR -21.52) vs Day (INR +97.17).", cap_style=cap_s)

    nd_rows = [["Period", "Orders", "AOV", "Net Rev/Ord", "Rider/Ord", "Pkg/Ord", "Store/Ord", "CM/Ord", "Total CM"]]
    for r in nd_df.itertuples():
        nd_rows.append([
            r.period, f"{int(r.orders):,}", f"INR {r.aov_gmv:.2f}", f"INR {r.net_rev_per_order:.2f}",
            f"INR {r.rider_cost_per_order:.2f}", f"INR {r.packaging_cost_per_order:.2f}",
            f"INR {r.night_store_cost_per_order:.2f}", f"INR {r.cm_per_order:.2f}", f"INR {r.contribution_margin:,.0f}"
        ])
    story.append(_make_table(nd_rows, [1.5*cm, 1.6*cm, 1.8*cm, 2.0*cm, 1.8*cm, 1.6*cm, 1.8*cm, 1.9*cm, 3.0*cm], font_size=7.3))
    story.append(Spacer(1, 0.3 * cm))

    story.append(Paragraph("City Break-even &amp; Store-Night Density", h2_s))
    _add_fig(story, "02_city_profitability_breakeven.png", width_cm=16.5, caption="Figure 4: Actual vs break-even orders per store-night and resulting CM per night order.", cap_style=cap_s)
    be_rows = [["City", "Act Ord/SN", "Var CM/Ord", "BE Ord/SN", "Gap %", "CM/Ord", "Total Night CM"]]
    for r in be_df.itertuples():
        be_rows.append([r.city, f"{r.current_orders_per_store_night:.1f}", f"INR {r.var_cm_per_order:.2f}",
                        f"{r.breakeven_orders_per_store_night:.1f}", f"+{r.volume_gap_pct:.1f}%",
                        f"INR {r.current_cm_per_order:.2f}", f"INR {r.total_night_cm:,.0f}"])
    story.append(_make_table(be_rows, [3.3*cm, 2.1*cm, 2.2*cm, 2.1*cm, 1.8*cm, 2.3*cm, 3.2*cm], font_size=7.5))

    story.append(PageBreak())

    # ---- PAGE 4: EXPERIMENT ANALYSIS & NOVELTY EFFECT ----
    story.append(Paragraph("4. Free-Delivery Experiment (ITT) &amp; Novelty Decay", h1_s))
    _add_fig(story, "04_experiment_novelty_decay.png", width_cm=16.8, caption="Figure 5: Weekly night orders per user and percentage lift decaying from +36.6% (Wk 1) to -0.03% (Wk 8).", cap_style=cap_s)

    exp_rows = [["Metric", "Free (INR 0)", "Control (INR 25)", "Lift %", "p-value", "Sig?"]]
    for r in exp_df.itertuples():
        p_txt = f"{r.p_value:.2e}" if r.p_value < 0.001 else f"{r.p_value:.4f}"
        exp_rows.append([r.metric, f"{r.free_delivery:.4f}", f"{r.control:.4f}", f"{r.pct_lift:+.2f}%", p_txt, "Yes" if r.statistically_significant else "No"])
    story.append(_make_table(exp_rows, [6.4*cm, 2.3*cm, 2.5*cm, 2.0*cm, 2.3*cm, 1.5*cm], font_size=7.3))
    story.append(Spacer(1, 0.35 * cm))
    _add_fig(story, "05_experiment_city_cm.png", width_cm=15.0, caption="Figure 6: Night CM per assigned user by city — Bengaluru (+7.0) and Mumbai (+2.8) are profitable at INR 25 fee.", cap_style=cap_s)

    story.append(PageBreak())

    # ---- PAGE 5: BONUS ANALYSES, FORECAST & AI JUDGMENT ----
    story.append(Paragraph("5. Bonus A: Daytime Spillover Analysis", h1_s))
    sp_rows = [["Analysis", "Group A", "Group B", "Diff", "p-value", "Sig?"]]
    for r in sp_df.itertuples():
        sp_rows.append([r.analysis, f"{r.group_a_mean:.4f}", f"{r.group_b_mean:.4f}", f"{r.difference:+.4f}", f"{r.p_value:.4f}", "Yes" if r.significant_005 else "No"])
    story.append(_make_table(sp_rows, [8.2*cm, 1.9*cm, 1.9*cm, 1.8*cm, 1.9*cm, 1.3*cm], font_size=7.1))
    story.append(Spacer(1, 0.3 * cm))

    story.append(Paragraph("6. Bonus B: Four-Week Night Demand Forecast (Weeks 17-20)", h1_s))
    _add_fig(story, "06_night_demand_forecast.png", width_cm=16.5, caption="Figure 7: Daily night orders history and 28-day Ridge Regression (Trend + DoW) forecast with 80%/95% intervals.", cap_style=cap_s)

    fc_rows = [["Model (14-Day Holdout)", "MAE", "RMSE", "MAPE %", "Selected"]]
    for r in fc_eval.itertuples():
        fc_rows.append([r.model, f"{r.mae:.2f}", f"{r.rmse:.2f}", f"{r.mape_pct:.2f}%", "YES" if r.selected else "No"])
    story.append(_make_table(fc_rows, [7.0*cm, 2.5*cm, 2.5*cm, 2.5*cm, 2.5*cm], font_size=7.6))
    story.append(Spacer(1, 0.25 * cm))

    fw_rows = [["Forecast Week", "Start", "End", "Forecast Orders", "95% Lower", "95% Upper"]]
    for r in fc_wk.itertuples():
        fw_rows.append([r.forecast_week, r.start_date, r.end_date, f"{int(r.forecast_orders):,}", f"{int(r.lower_95):,}", f"{int(r.upper_95):,}"])
    story.append(_make_table(fw_rows, [3.0*cm, 2.8*cm, 2.8*cm, 3.0*cm, 2.7*cm, 2.7*cm], font_size=7.6))
    story.append(Spacer(1, 0.35 * cm))

    story.append(Paragraph("7. AI Judgment &amp; Self-Correction Summary", h1_s))
    story.append(Paragraph(
        "<b>Key mistake caught and fixed:</b> Computing max(created_at_ist) over all non-test rows initially gave 2026-11-23 "
        "(suggesting 57 nights / 912 store-nights and 16 zero-order nights = INR 36,800 overcount). Direct row inspection revealed "
        "all 36 rows on 2026-11-23 were REFUNDED adjustment rows with an exact +360-minute (+6-hour) timestamp lag! Anchoring "
        "the spine to the 16-week calendar (896 store-nights) and linking every refund to its parent DELIVERED order fixed this "
        "and prevented 4,303 refunds from crossing Night/Day boundaries and 33 from crossing the launch cutoff.",
        body_s,
    ))
    story.append(Paragraph(
        "<b>Limitations:</b> Store consolidation retention (~85% assumed for 4 -> 2 hubs in Hyd/Gur; break-even is 80.2% Gur / 81.1% Hyd) "
        "requires pilot validation; post-experiment fee-restoration churn may occur briefly; account tenure showed a small 3-day statistical "
        "imbalance (p=0.0088) out of ~255 days due to N=42,000 power; weekly summed forecast PIs assume perfect residual correlation "
        "(independent-error 28-day sum PI is ~+/-247 orders); raw CSV pct_lift on negative CM values indicates % larger loss.",
        body_s,
    ))

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=2.0 * cm,
        rightMargin=2.0 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
        title="Zippto Night Owl Analytics Report",
        author="Zippto Analytics Team",
    )
    doc.build(story)
    print(f"PDF report written to: {pdf_path} ({pdf_path.stat().st_size:,} bytes)")
    return pdf_path


if __name__ == "__main__":
    build_pdf()
