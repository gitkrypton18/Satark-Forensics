"""Summary report (PDF) for a case: what was analysed, how it was rated, what analysts decided, what is reused.

Built only from stored results. It states its limitations on the page and never calls anything safe.
"""
from __future__ import annotations

import io
from collections import Counter
from datetime import datetime, timezone
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.core.database import connect
from app.services import graph_service

LEVELS = ("high", "medium", "low", "insufficient_evidence")
LEVEL_TEXT = {"high": "High risk signals", "medium": "Suspicious", "low": "A few warning signs", "insufficient_evidence": "No warning signs found (not proof of safety)"}
LIMITS = ("Scores come from uncalibrated research models and are not probabilities of fraud.",
          "A rating of 'no warning signs found' is not evidence that anything is safe.",
          "Shared indicators show reuse across analyses, not who is behind them; linked groups are proposals until an analyst confirms them.",
          "Hindi and Gujarati detection is not independently validated.")


def _rows(case_id, scope=None):
    """Linked analyses for the summary. `scope` limits a non-administrator to analyses they own."""
    with connect() as c:
        return c.execute(
            """SELECT j.id, j.request->>'kind', coalesce(j.result->'risk_assessment'->>'risk_level','insufficient_evidence'),
                      j.result->'components'->'intent'->'predictions'->0->>'label',
                      (SELECT d.decision FROM decisions d WHERE d.job_id=j.id ORDER BY d.created_at DESC LIMIT 1),
                      j.result->'risk_assessment'->'reasons'->>0, j.status, j.created_at
               FROM case_jobs cj JOIN analysis_jobs j ON j.id=cj.job_id
               WHERE cj.case_id=%s AND (%s::text IS NULL OR j.owner=%s) ORDER BY j.created_at""", (case_id, scope, scope)).fetchall()


def build_pdf(case: dict, owner_scope: str | None) -> bytes:
    rows = _rows(case["id"], owner_scope)
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                            title=f"Case summary: {case['title']}", author="Satark Forensics")
    base = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=base["Heading1"], fontSize=17, spaceAfter=4)
    h2 = ParagraphStyle("h2", parent=base["Heading2"], fontSize=12, spaceBefore=10, spaceAfter=4)
    body = ParagraphStyle("b", parent=base["BodyText"], fontSize=9, leading=12)
    cell = ParagraphStyle("c", parent=body, fontSize=8, leading=10)
    story = [Paragraph("Satark Forensics: case summary", h1), Paragraph(escape(case["title"]), base["Heading3"]),
             Paragraph(f"Generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC. Case status: {escape(case['status'])}. "
                       f"Items: {len(rows)}. This is a research assessment that needs human review.", body), Spacer(1, 6)]
    levels, types, decisions = Counter(r[2] for r in rows), Counter(r[3] for r in rows if r[3] and r[2] != "insufficient_evidence"), Counter(r[4] for r in rows if r[4])

    def table(data, widths, header=True):
        t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
        t.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 8), ("GRID", (0, 0), (-1, -1), 0.25, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                               ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8f5f1") if header else colors.white)]))
        return t

    story += [Paragraph("Ratings", h2), table([["Rating", "Items"]] + [[LEVEL_TEXT[k], str(levels.get(k, 0))] for k in LEVELS], [120 * mm, 30 * mm])]
    if types:
        story += [Paragraph("Suspected scam types", h2), table([["Type", "Items"]] + [[escape(k), str(v)] for k, v in types.most_common(8)], [120 * mm, 30 * mm])]
    story += [Paragraph("Analyst decisions", h2)]
    story += [table([["Decision", "Items"]] + [[k.replace("_", " "), str(v)] for k, v in decisions.most_common()], [120 * mm, 30 * mm])] if decisions \
        else [Paragraph("No analyst decision has been recorded.", body)]
    g = graph_service.build(owner_scope, include_reports=False)
    job_nodes = {f"job:{r[0]}" for r in rows}
    reused = [(g.nodes[n]["label"], sum(1 for m in g.neighbors(n) if m in job_nodes)) for n in g.nodes
              if g.nodes[n].get("kind") not in ("job", "case", "report") and sum(1 for m in g.neighbors(n) if m in job_nodes) >= 2]
    story += [Paragraph("Indicators reused within this case", h2)]
    story += [table([["Indicator", "Items"]] + [[Paragraph(escape(str(lbl))[:120], cell), str(n)] for lbl, n in sorted(reused, key=lambda x: -x[1])[:15]], [135 * mm, 25 * mm])] \
        if reused else [Paragraph("No link, number or handle appears in more than one item.", body)]
    story += [Paragraph("Items", h2), table([["Id", "Type", "Rating", "Scam type", "Decision", "Main reason"]] + [
        [str(r[0])[:8], r[1] or "", r[2].replace("_", " "), Paragraph(escape(r[3] or "-"), cell), (r[4] or "-").replace("_", " "), Paragraph(escape((r[5] or "-")[:90]), cell)]
        for r in rows[:150]], [16 * mm, 16 * mm, 24 * mm, 30 * mm, 26 * mm, 62 * mm])]
    if len(rows) > 150:
        story.append(Paragraph(f"Only the first 150 of {len(rows)} items are listed.", body))
    story += [Paragraph("Limitations", h2)] + [Paragraph("• " + escape(t), body) for t in LIMITS]
    doc.build(story)
    return buf.getvalue()
