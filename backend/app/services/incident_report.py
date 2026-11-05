"""Incident evidence report for one analysis: what was found and why, with a manifest of SHA-256 hashes.

The manifest does not make the evidence true. It lets anyone holding the stored result (or the original file) show
later that it has not changed since this report was made: recompute the hash with the stated canonicalisation and compare.
"""
from __future__ import annotations

import hashlib
import io
import json
from datetime import datetime, timezone
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

CANON = "JSON, UTF-8, keys sorted, separators ',' and ':', no ASCII escaping"
LEVEL_TEXT = {"high": "High risk signals", "medium": "Suspicious", "low": "A few warning signs",
              "insufficient_evidence": "No warning signs found (not proof of safety)"}


def canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str).encode("utf-8")


def sha256(value) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def manifest(job: dict, decisions: list[dict]) -> dict:
    """Hashes of what the report is built from. The request text itself is never included, only its hash."""
    result = job.get("result") or {}
    risk = result.get("risk_assessment") or {}
    return {
        "job_id": str(job["id"]), "status": job["status"], "submitted_at": str(job["created_at"]), "finished_at": str(job.get("finished_at")),
        "engine": risk.get("engine_version"), "canonicalisation": CANON,
        "request_sha256": sha256(job.get("request") or {}), "result_sha256": sha256(result),
        "evidence_file_sha256": (result.get("media") or {}).get("file_sha256"),
        "decisions": [{"decision": d["decision"], "actor": d["actor"], "at": str(d["created_at"]), "note_sha256": hashlib.sha256((d.get("note") or "").encode()).hexdigest()} for d in decisions],
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


def build_pdf(job: dict, decisions: list[dict], related_count: int) -> bytes:
    result = job.get("result") or {}
    risk = result.get("risk_assessment") or {}
    man = manifest(job, decisions)
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                            title=f"Incident report {str(job['id'])[:8]}", author="Satark Forensics")
    base = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=base["Heading1"], fontSize=17, spaceAfter=4)
    h2 = ParagraphStyle("h2", parent=base["Heading2"], fontSize=12, spaceBefore=10, spaceAfter=4)
    body = ParagraphStyle("b", parent=base["BodyText"], fontSize=9, leading=12)
    cell = ParagraphStyle("c", parent=body, fontSize=8, leading=10)
    mono = ParagraphStyle("m", parent=cell, fontName="Courier", fontSize=7, leading=9)

    def table(data, widths):
        t = Table(data, colWidths=widths, repeatRows=1)
        t.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 8), ("GRID", (0, 0), (-1, -1), 0.25, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                               ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8f5f1"))]))
        return t

    level = risk.get("risk_level") or "insufficient_evidence"
    intent = (((result.get("components") or {}).get("intent") or {}).get("predictions") or [{}])[0].get("label")
    story = [Paragraph("Satark Forensics: incident report", h1),
             Paragraph(f"Analysis {job['id']}. Submitted {str(job['created_at'])[:16]} UTC. Generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC. "
                       "A research assessment that needs human review; it never states that anything is safe.", body), Spacer(1, 6),
             Paragraph("Rating", h2), Paragraph(f"<b>{escape(LEVEL_TEXT.get(level, level))}</b>" + (f" · classifier names this: {escape(intent)} (uncalibrated model label)" if intent else ""), body)]
    story += [Paragraph("• " + escape(str(r)), body) for r in (risk.get("reasons") or [])[:8]]
    if risk.get("recommended_action"):
        story.append(Paragraph("<b>Advice shown to the person:</b> " + escape(str(risk["recommended_action"])), body))

    signals = risk.get("signals") or []
    story.append(Paragraph(f"Signals ({len(signals)})", h2))
    story.append(table([["Strength", "Family", "What was seen"]] + [[s.get("strength", ""), s.get("family", ""), Paragraph(escape(str(s.get("text", ""))), cell)] for s in signals[:40]],
                       [22 * mm, 24 * mm, 126 * mm]) if signals else Paragraph("No signals were found.", body))

    indicators = result.get("observed_indicators") or []
    story.append(Paragraph(f"Indicators found ({len(indicators)})", h2))
    story.append(table([["Type", "Value"]] + [[i.get("type", ""), Paragraph(escape(str(i.get("normalized") or i.get("value"))[:140]), cell)] for i in indicators[:40]],
                       [24 * mm, 148 * mm]) if indicators else Paragraph("None.", body))
    story.append(Paragraph(f"{related_count} other analysis(es) share at least one of these indicators. Reuse shows the same indicator was submitted more than once, not who is behind it.", body))

    story.append(Paragraph("Analyst decisions", h2))
    story.append(table([["Decision", "By", "When"]] + [[d["decision"].replace("_", " "), d["actor"], str(d["created_at"])[:16]] for d in decisions],
                       [60 * mm, 50 * mm, 62 * mm]) if decisions else Paragraph("No analyst decision has been recorded.", body))

    story.append(Paragraph("Limitations", h2))
    story += [Paragraph("• " + escape(str(t)), body) for t in (risk.get("limitations") or [])[:8]]

    story.append(Paragraph("Evidence manifest (SHA-256)", h2))
    rows = [["Item", "SHA-256"], ["Submitted request", man["request_sha256"]], ["Stored result", man["result_sha256"]]]
    if man["evidence_file_sha256"]:
        rows.append(["Original file", man["evidence_file_sha256"]])
    story.append(table([rows[0]] + [[Paragraph(a, cell), Paragraph(b, mono)] for a, b in rows[1:]], [34 * mm, 138 * mm]))
    story.append(Paragraph(f"How to check: serialise the stored object as {escape(CANON)}, hash it with SHA-256 and compare. "
                           "The same manifest is available as JSON from the service. A matching hash shows the stored record is unchanged since it was hashed; it does not show the content is true.", body))
    doc.build(story)
    return buf.getvalue()
