"""Intelligence report (PDF): the figures on the Command Centre and Intelligence pages, written down for a meeting or a file.

Built from insight_service.overview(), so every number matches the screen. It describes what was submitted; it does not
name anyone, and it states its limitations on the page.
"""
from __future__ import annotations

import io
from datetime import datetime, timezone
from xml.sax.saxutils import escape

from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

LEVELS = ("high", "medium", "low", "insufficient_evidence")
LEVEL_TEXT = {"high": "High risk signals", "medium": "Suspicious", "low": "A few warning signs", "insufficient_evidence": "Insufficient evidence"}
LEVEL_COLOR = {"high": "#f43f5e", "medium": "#f59e0b", "low": "#38bdf8", "insufficient_evidence": "#71717a"}
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
LIMITS = ("Scores come from uncalibrated research models and are not probabilities of fraud.",
          "'Insufficient evidence' means no warning signal was found; it is not evidence that anything is safe.",
          "Shared indicators show reuse across analyses, not who is behind them. Proposed campaigns need an analyst to confirm them.",
          "Scam types are labels from a message classifier and can be wrong. Hindi and Gujarati detection is not independently validated.")


def build_pdf(data: dict, demo: bool) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                            title="Satark Forensics: intelligence report", author="Satark Forensics")
    base = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=base["Heading1"], fontSize=17, spaceAfter=4)
    h2 = ParagraphStyle("h2", parent=base["Heading2"], fontSize=12, spaceBefore=10, spaceAfter=4)
    body = ParagraphStyle("b", parent=base["BodyText"], fontSize=9, leading=12)
    cell = ParagraphStyle("c", parent=body, fontSize=8, leading=10)

    def table(rows, widths):
        t = Table(rows, colWidths=widths, repeatRows=1)
        t.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 8), ("GRID", (0, 0), (-1, -1), 0.25, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                               ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8f5f1"))]))
        return t

    k = data["kpis"]
    story = [Paragraph("Satark Forensics: intelligence report", h1),
             Paragraph(f"Last {data['period_days']} days. Generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC. Scope: "
                       f"{'all investigators and citizen reports' if data['scope'] == 'all' else 'one investigator'}.", body)]
    if demo:
        story.append(Paragraph("<b>Demonstration data.</b> Every record in this report was invented for a demonstration.", body))
    story += [Spacer(1, 6), Paragraph("Headline figures", h2),
              table([["Figure", "Value"], ["Assessments completed", str(k["analyses"])], ["Rated high", str(k["by_level"]["high"])],
                     ["Reviewed by an analyst", str(k["decided"])], ["Marked confirmed fraud by an analyst", str(k["confirmed_fraud"])],
                     ["Indicators seen in two or more assessments", str(k["reused_indicators"])], ["Open cases", str(k["open_cases"])]]
                    + ([["New citizen reports", str(k["reports_new"])]] if k.get("reports_new") is not None else []), [120 * mm, 40 * mm])]

    d = Drawing(170 * mm, 55 * mm)
    chart = VerticalBarChart()
    chart.x, chart.y, chart.width, chart.height = 8 * mm, 6 * mm, 158 * mm, 44 * mm
    chart.data = [[day[level] for day in data["trend"]] for level in LEVELS]
    chart.categoryAxis.categoryNames = [day["day"][5:] if i % 5 == 0 else "" for i, day in enumerate(data["trend"])]
    chart.categoryAxis.labels.fontSize = 6
    chart.valueAxis.labels.fontSize = 6
    chart.valueAxis.valueMin = 0
    chart.bars.strokeWidth = 0
    for i, level in enumerate(LEVELS):
        chart.bars[i].fillColor = colors.HexColor(LEVEL_COLOR[level])
    chart.categoryAxis.style = 'stacked'
    chart.groupSpacing = 0.6
    d.add(chart)
    story += [Paragraph("Assessments per day (red high, amber medium, blue low, grey insufficient evidence)", h2), d]

    story += [Paragraph("Scam types", h2), table([["Type named by the classifier", "Assessments", "Rated high"]] +
              [[escape(s["label"]), str(s["count"]), str(s["high"])] for s in data["scam_types"]], [100 * mm, 30 * mm, 30 * mm])]
    story += [Paragraph("Where checks come from", h2), table([["Source", "Assessments"]] + [[s["source"], str(s["count"])] for s in data["sources"]], [100 * mm, 30 * mm])]

    cells = data["heatmap"]["cells"]
    busiest = max(((cells[r][c], r, c) for r in range(7) for c in range(24)), default=(0, 0, 0))
    peak = sorted(range(24), key=lambda h: -sum(cells[r][h] for r in range(7)))[:3]
    story += [Paragraph("Time of day", h2), Paragraph(
        f"Medium and high rated assessments by weekday and hour ({data['heatmap']['timezone']}). " +
        (f"Busiest single slot: {DAYS[busiest[1]]} {busiest[2]:02d}:00 ({busiest[0]}). Busiest hours overall: " + ", ".join(f"{h:02d}:00" for h in peak) + "." if busiest[0] else "No medium or high rated items."), body)]

    story.append(Paragraph("Proposed campaigns (analyst confirmation needed)", h2))
    rows = [["#", "Type", "Items", "First", "Last", "Shared indicators"]]
    for i, c in enumerate(data["campaigns"], 1):
        rows.append([str(i), Paragraph(escape(c["dominant_type"] or "Mixed"), cell), str(c["analyses"] + c["reports"]), (c["first_seen"] or "")[:10], (c["last_seen"] or "")[:10],
                     Paragraph(escape(", ".join(i_["label"] for i_ in c["indicators"][:3])), cell)])
    story.append(table(rows, [8 * mm, 34 * mm, 14 * mm, 20 * mm, 20 * mm, 76 * mm]) if len(rows) > 1 else Paragraph("None.", body))

    story.append(Paragraph("Most reused indicators", h2))
    story.append(table([["Kind", "Indicator", "Assessments"]] + [[h["kind"], Paragraph(escape(str(h["label"]))[:90], cell), str(h["analyses"])] for h in data["hubs"]],
                       [20 * mm, 120 * mm, 30 * mm]) if data["hubs"] else Paragraph("None.", body))
    if data.get("reports"):
        r = data["reports"]
        story += [Paragraph("Citizen reports", h2), Paragraph(f"{r['total']} reports; {r['reporting_a_loss']} mention a loss. By status: " +
                  ", ".join(f"{k} {v}" for k, v in r["by_status"].items()) + ". By channel: " + ", ".join(f"{c['channel']} {c['count']}" for c in r["by_channel"]) + ".", body)]
    story += [Paragraph("Limitations", h2)] + [Paragraph("• " + escape(t), body) for t in LIMITS]
    doc.build(story)
    return buf.getvalue()
