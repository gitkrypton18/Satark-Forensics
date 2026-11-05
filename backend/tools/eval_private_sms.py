"""Local evaluation of the deployed engine on a private SMS backup. Nothing leaves this machine.

    python tools/eval_private_sms.py run   --inputs a.xml b.xml --out /private_out
    python tools/eval_private_sms.py score --out /private_out        # after labelling in the HTML page

`run` analyses each kept message in memory with URL fetching off and no LLM, then writes only masked text, masked
sender, the verdict and signal codes. Console output is aggregate counts. `score` joins the human labels you saved
from label.html and reports precision, recall and false-alarm rate on the labelled messages only.
Private messages are for testing; this script never trains anything.
"""
from __future__ import annotations

import argparse
import collections
import html
import json
import os
import random
import re
import sys
from pathlib import Path

os.environ["URL_CHECKS_ENABLED"] = "false"       # never contact a link found in a private message
os.environ["COPILOT_LLM_ENABLED"] = ""           # never send private text to a provider
os.environ["PUBLIC_CHECK_ENABLED"] = "false"

sys.path.insert(0, os.environ.get("ML_SOURCE_DIR", "/srv/ml"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import private_sms as ps  # noqa: E402

ALERT = {"medium", "high"}
OTP = re.compile(r"(?i)\botp\b|one[\s-]?time|ओटीपी|ઓટીપી")
LINK = re.compile(r"(?i)https?://|www\.|\b[a-z0-9-]+\.(?:com|in|co|net|org|me|ly|link|xyz|top)\b")
BANKY = re.compile(r"(?i)\ba/c\b|account|upi|debit|credit|bank|neft|imps|rtgs|card|txn|transaction|payment|kyc")


def _summary_row(message: ps.Message, result: dict) -> dict:
    assessment = result["risk_assessment"]
    lang = ((result.get("language_identification") or {}).get("predictions") or [{}])[0].get("language")
    intent = (((result.get("components") or {}).get("intent") or {}).get("predictions") or [{}])[0].get("label")
    return {
        "key": message.key[:16],
        "sender": ps.mask_sender(message.sender),
        "sender_kind": message.sender_kind,
        "month": message.date_ms and __import__("datetime").datetime.fromtimestamp(message.date_ms / 1000).strftime("%Y-%m"),
        "text": ps.mask_text(message.body),
        "level": assessment["risk_level"],
        "signals": sorted({s["code"] for s in assessment.get("signals", [])}),
        "language": lang,
        "intent": intent,
        "has_otp": bool(OTP.search(message.body)),
        "has_link": bool(LINK.search(message.body)),
        "banky": bool(BANKY.search(message.body)),
    }


def run(args: argparse.Namespace) -> None:
    from app.services import analysis_service
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    stats: dict = {}
    messages = list(ps.iter_messages([Path(p) for p in args.inputs], stats=stats))
    if args.limit:
        random.Random(7).shuffle(messages)
        messages = messages[: args.limit]
    rows, failed = [], 0
    for index, message in enumerate(messages, 1):
        try:
            rows.append(_summary_row(message, analysis_service.run({"kind": "message", "text": message.body[:4000]})))
        except Exception as error:  # noqa: BLE001  record the type only, never the text
            failed += 1
            print("analysis error:", type(error).__name__, file=sys.stderr)
        if index % 250 == 0:
            print(f"  analysed {index}/{len(messages)}", flush=True)
    with open(out / "analysed.jsonl", "w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    summary = aggregate(rows, stats, failed)
    (out / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    write_review(rows, out)
    print(json.dumps(summary, indent=2, ensure_ascii=False))


def _rate(rows: list[dict]) -> dict:
    n = len(rows)
    alerts = sum(1 for r in rows if r["level"] in ALERT)
    return {"n": n, "alerts": alerts, "alert_rate": round(alerts / n, 4) if n else None}


def aggregate(rows: list[dict], stats: dict, failed: int) -> dict:
    by = lambda key: {k: _rate([r for r in rows if r[key] == k]) for k in sorted({str(r[key]) for r in rows}, key=str)}  # noqa: E731
    top_senders = collections.Counter(r["sender"] for r in rows).most_common(15)
    return {
        "ingest": stats,
        "analysed": len(rows),
        "analysis_failures": failed,
        "levels": dict(collections.Counter(r["level"] for r in rows)),
        "overall": _rate(rows),
        "otp_without_link": _rate([r for r in rows if r["has_otp"] and not r["has_link"]]),
        "otp_with_link": _rate([r for r in rows if r["has_otp"] and r["has_link"]]),
        "bank_payment_wording": _rate([r for r in rows if r["banky"]]),
        "with_link": _rate([r for r in rows if r["has_link"]]),
        "by_sender_kind": by("sender_kind"),
        "by_language": by("language"),
        "by_intent": by("intent"),
        "top_senders": {s: _rate([r for r in rows if r["sender"] == s]) for s, _ in top_senders},
        "signal_counts_on_alerts": dict(collections.Counter(c for r in rows if r["level"] in ALERT for c in r["signals"]).most_common(20)),
        "note": "Most inbox messages are legitimate, so the alert rate is an upper bound on the false-alarm rate. "
                "Label the review set to get exact figures; recall cannot be measured from this inbox.",
    }


def write_review(rows: list[dict], out: Path) -> None:
    rng = random.Random(11)
    alerts = [r for r in rows if r["level"] in ALERT]
    phones = [r for r in rows if r["sender_kind"] == "phone_number" and r["level"] not in ALERT]
    quiet = [r for r in rows if r["level"] not in ALERT and r["sender_kind"] != "phone_number"]
    picked = alerts[:250] + phones[:80] + rng.sample(quiet, min(80, len(quiet)))
    seen, review = set(), []
    for r in picked:
        if r["key"] not in seen:
            seen.add(r["key"])
            review.append({k: r[k] for k in ("key", "sender", "sender_kind", "text", "level", "signals", "intent")})
    (out / "review.json").write_text(json.dumps(review, ensure_ascii=False), encoding="utf-8")
    cards = json.dumps(review, ensure_ascii=False).replace("</", "<\\/")
    (out / "label.html").write_text(LABEL_PAGE.replace("__DATA__", cards), encoding="utf-8")


def score(args: argparse.Namespace) -> None:
    out = Path(args.out)
    labels = json.loads((out / "labels.json").read_text(encoding="utf-8"))
    rows = {json.loads(line)["key"]: json.loads(line) for line in open(out / "analysed.jsonl", encoding="utf-8")}
    tp = fp = fn = tn = unsure = 0
    misses, false_alarms = collections.Counter(), collections.Counter()
    for key, label in labels.items():
        row = rows.get(key)
        if row is None or label == "unsure":
            unsure += label == "unsure"
            continue
        alert, scam = row["level"] in ALERT, label == "scam"
        tp += alert and scam
        fp += alert and not scam
        fn += (not alert) and scam
        tn += (not alert) and not scam
        if alert and not scam:
            false_alarms.update(row["signals"] or ["(model only)"])
        if scam and not alert:
            misses[row["sender_kind"]] += 1
    div = lambda a, b: round(a / b, 4) if b else None  # noqa: E731
    report = {"labelled": tp + fp + fn + tn, "unsure_skipped": unsure, "tp": tp, "fp": fp, "fn": fn, "tn": tn,
              "precision": div(tp, tp + fp), "recall": div(tp, tp + fn), "false_alarm_rate_on_labelled_legit": div(fp, fp + tn),
              "false_alarm_signals": dict(false_alarms.most_common(10)), "missed_scams_by_sender_kind": dict(misses),
              "caution": "The review set over-samples alerts, so rates here are not inbox-wide rates; with a small number of "
                         "labels the intervals are wide."}
    (out / "scored.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


LABEL_PAGE = """<!doctype html><meta charset="utf-8"><title>Label messages (local)</title>
<style>body{font:15px system-ui;max-width:760px;margin:20px auto;padding:0 12px}
.c{border:1px solid #8884;border-radius:8px;padding:10px;margin:10px 0}.t{white-space:pre-wrap;margin:6px 0}
small{opacity:.7}button{margin-right:6px;padding:4px 10px}.on{outline:2px solid #0a7}</style>
<h2>Label messages</h2><p>Everything stays in this browser tab. Masked text only. Press Save when done.</p>
<p><b id=n></b> <button onclick=save()>Save labels.json</button></p><div id=list></div>
<script>
const DATA=__DATA__;const L={};
document.getElementById('list').innerHTML=DATA.map((m,i)=>`<div class=c><small>${m.sender} · system said: ${m.level}</small>
<div class=t id=t${i}></div><button onclick="set('${m.key}','scam',this)">Scam</button>
<button onclick="set('${m.key}','legit',this)">Legitimate</button><button onclick="set('${m.key}','unsure',this)">Not sure</button></div>`).join('');
DATA.forEach((m,i)=>document.getElementById('t'+i).textContent=m.text);
function set(k,v,b){L[k]=v;[...b.parentNode.querySelectorAll('button')].forEach(x=>x.classList.remove('on'));b.classList.add('on');
document.getElementById('n').textContent=Object.keys(L).length+' / '+DATA.length+' labelled'}
function save(){const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(L)],{type:'application/json'}));a.download='labels.json';a.click()}
</script>"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--inputs", nargs="+", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--limit", type=int, default=0)
    s = sub.add_parser("score")
    s.add_argument("--out", required=True)
    parsed = parser.parse_args()
    {"run": run, "score": score}[parsed.cmd](parsed)
