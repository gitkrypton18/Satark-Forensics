"""Fill a SEPARATE demonstration database with synthetic incidents so the staff screens have something to show.

Everything here is invented: the messages, the domains, the phone numbers, the UPI handles and the people. The
ratings are NOT invented: each message is run through the real analysis pipeline, and the stored result is
what the system produced. Only timestamps, channels, owners and analyst decisions are scripted.

Safety rails (the script refuses to run otherwise):
  * DEMO_MODE=true must be set, so the interface carries its "synthetic demonstration data" notice;
  * the database name must contain "demo", so it can never write into the real database.

Run inside the backend container, with the backend started against the demo database:
    POSTGRES_DB=sfic_demo DEMO_MODE=true docker compose up -d --no-build --force-recreate backend
    docker exec <backend> python -m tools.demo_seed
Re-running wipes the demo database's records first and seeds again (same seed, same data).
"""
from __future__ import annotations

import json
import random
import sys
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from app.core.config import settings
from app.core.database import connect
from app.services import analysis_service, auth_service, auth_store, case_store, job_store, public_store

# Local demonstration accounts. They exist only in the demo database.
DEMO_PASSWORD = "Satark-Demo-2026!"
ACCOUNTS = [("demo.admin", "admin"), ("demo.officer1", "analyst"), ("demo.officer2", "analyst")]
DAYS = 30
RNG = random.Random(20261104)

# --- invented indicators, one set per campaign ----------------------------------------------------------------
# Phone numbers use a 90000 000xx pattern and domains are invented names; none is meant to identify a real party.
CAMPAIGNS = {
    "dgvcl": {
        "label": "Electricity disconnection (Gujarat)", "scam": "Utility bill scam", "window": (2, 14), "weight": 34,
        "domains": ["dgvcl-bill-update.top", "dgvcl-paynow.xyz"], "phones": ["9000000011", "9000000012"], "upi": ["dgvcl.billdesk88@okaxis"],
        "texts": [
            "Dear consumer, your electricity connection will be disconnected tonight at 9:30 PM because your previous month bill is unpaid. Pay now: http://{d}/pay or call {p}",
            "DGVCL ALERT: Bill not updated. Power cut tonight. Update immediately at http://{d} and share the OTP you receive. Helpline {p}",
            "પ્રિય ગ્રાહક, તમારું વીજ જોડાણ આજે રાત્રે કપાઈ જશે. બિલ તરત અપડેટ કરો: http://{d} અથવા {p} પર કૉલ કરો",
            "Bijli ka bill pending hai, connection aaj raat 9:30 baje kat jayega. Turant http://{d} par payment karein ya {p} par WhatsApp karein.",
            "Your electricity meter will be blocked. Pay Rs 10 verification fee to {u} and send screenshot to {p} to keep supply.",
        ],
    },
    "sbi": {
        "label": "Bank KYC update", "scam": "Fake KYC", "window": (0, 20), "weight": 30,
        "domains": ["sbi-kyc-update.top", "onlinesbi-secure.icu"], "phones": ["9000000021"], "upi": [],
        "texts": [
            "Dear SBI customer, your account will be blocked today. Complete KYC now: http://{d} and enter your card number, PIN and OTP.",
            "SBI YONO: KYC expired. Account suspended in 24 hours. Verify at http://{d}. Share the OTP to reactivate. Call {p}",
            "आपका SBI खाता आज बंद हो जाएगा। KYC अपडेट करने के लिए http://{d} पर क्लिक करें और OTP साझा करें।",
            "Your bank account is on hold due to pending KYC. Click http://{d} to avoid penalty of Rs 5000.",
        ],
    },
    "arrest": {
        "label": "Digital arrest / agency impersonation", "scam": "Impersonation", "window": (3, 25), "weight": 18,
        "domains": ["cbi-verification-desk.top"], "phones": ["9000000031", "9000000032", "9000000033"], "upi": ["case.clearance07@okicici"],
        "texts": [
            "This is from CBI cyber cell. A parcel in your name contains illegal items. You are under digital arrest. Do not disconnect this video call. Call {p} immediately.",
            "Mumbai Cyber Police notice: your Aadhaar is linked to money laundering. Transfer Rs 85,000 to {u} for verification or you will be arrested today. Contact {p}",
            "Your SIM will be blocked within 2 hours by TRAI for illegal activity. Press 1 to speak to an officer or visit http://{d}",
        ],
    },
    "cashback": {
        "label": "UPI refund / cashback", "scam": "UPI collect scam", "window": (0, 12), "weight": 22,
        "domains": ["upi-refund-claim.xyz"], "phones": ["9000000041"], "upi": ["refund.claimdesk21@oksbi", "cashback.center55@ybl"],
        "texts": [
            "Congratulations! You have won cashback of Rs 2,500. Accept the request sent to {u} and enter your UPI PIN to receive the money.",
            "Refund pending Rs 1,299. To receive it, scan the QR or pay Re 1 to {u}. Claim at http://{d}",
            "Your electricity refund is ready. Approve the collect request from {u}. For help WhatsApp {p}",
        ],
    },
    "job": {
        "label": "Part-time task job", "scam": "Job scam", "window": (1, 18), "weight": 20,
        "domains": ["wfh-taskpay.top"], "phones": ["9000000051", "9000000052"], "upi": ["task.rewards09@okhdfcbank"],
        "texts": [
            "Part time job: earn Rs 5,000 daily by liking videos. Join our Telegram group: http://{d}. First task payment guaranteed. Contact {p}",
            "Hi, we are hiring for work from home. Salary Rs 30,000 per week. Deposit Rs 500 registration to {u} to start tasks. WhatsApp {p}",
            "घर बैठे कमाएं 4000 रुपये रोज़। अभी जुड़ें http://{d} या {p} पर संपर्क करें। रजिस्ट्रेशन फीस {u} पर भेजें।",
        ],
    },
    "post": {
        "label": "Parcel / customs fee", "scam": "Parcel fee scam", "window": (4, 22), "weight": 16,
        "domains": ["indiapost-redeliver.top", "courier-customs-fee.xyz"], "phones": [], "upi": [],
        "texts": [
            "India Post: your parcel could not be delivered due to an incomplete address. Update details and pay Rs 25 redelivery fee at http://{d}",
            "Your courier is held at customs. Pay clearance charge Rs 1,850 at http://{d} within 12 hours or it will be returned.",
        ],
    },
}

# One-off scams that do not share anything with the campaigns.
SINGLES = [
    "Congratulations, you are selected for a free iPhone. Claim now at http://prize-winner-today{n}.icu and pay Rs 99 delivery.",
    "Your Netflix subscription failed. Update payment method at http://netflix-billing-help{n}.top to avoid cancellation.",
    "Loan approved Rs 2,00,000 instantly without documents. Pay processing fee Rs 1,500 at http://instant-loan-approve{n}.xyz",
    "Your Amazon order is on hold. Confirm your card details at http://amzn-order-verify{n}.top",
    "Dear customer your HDFC credit card reward points of Rs 8,450 will expire today. Redeem now http://hdfc-rewards-claim{n}.icu",
    "Income tax refund of Rs 14,320 is pending. Submit bank details at http://itr-refund-status{n}.xyz",
]

# Urgent or alarming messages that are NOT scams, to show that the system does not just react to urgency.
LEGIT = [
    ("Your SBI A/c XX4312 is debited by Rs 1,250.00 on 03-Nov. If not you, call 1800 1234 or visit https://sbi.co.in. Do not share your OTP with anyone.", "analyst"),
    ("HDFC Bank: OTP for your transaction is 482913. Valid for 10 minutes. Never share this OTP with anyone, including bank staff.", "android"),
    ("Reminder: your electricity bill of Rs 1,840 is due on 12 Nov. Pay at the official portal https://www.dgvcl.com or at any authorised centre.", "android"),
    ("Your Amazon order #402-8814 will be delivered today between 2 PM and 6 PM. Track it at https://www.amazon.in/orders", "extension"),
    ("Cyber crime awareness: banks and police never ask for your OTP or PIN. If you receive such a call, hang up and report on 1930 or https://cybercrime.gov.in", "web"),
    ("IRCTC: your ticket PNR 4521896734 is confirmed. Journey on 09 Nov. Details at https://www.irctc.co.in", "extension"),
    ("Urgent: parent-teacher meeting rescheduled to tomorrow 10 AM. Please confirm attendance by replying YES.", "android"),
    ("Your Jio recharge of Rs 299 is successful. Validity 28 days. Download MyJio from https://www.jio.com for offers.", "android"),
]

SOURCES = ["android", "android", "android", "extension", "extension", "web", "analyst"]
STATUS_BY_AGE = [("closed", 0.35), ("forwarded", 0.25), ("reviewing", 0.2), ("new", 0.2)]
CHANNELS = ["SMS", "WhatsApp", "Phone call", "Email", "Website", "Telegram"]
REPORT_STORIES = [
    "I received this message and almost clicked the link. Reporting so others are warned.",
    "The caller kept me on a video call and asked for money. I stopped and checked with my family.",
    "I paid a small amount before realising it was a trap. Sharing the details.",
    "This message arrived on my parents' phone. They did not respond.",
    "A friend forwarded this to our group. I think it is fake.",
]


def when(days_ago_range: tuple[int, int]) -> datetime:
    """A timestamp inside the window, with evening and late-morning peaks and a thin night tail."""
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    lo, hi = days_ago_range
    day = RNG.randint(lo, hi)
    hour = RNG.choices(range(24), weights=[2, 1, 1, 1, 1, 2, 3, 5, 6, 7, 8, 8, 7, 6, 5, 5, 6, 8, 10, 11, 10, 8, 5, 3])[0]
    stamp = now - timedelta(days=day) + timedelta(hours=hour - now.hour, minutes=RNG.randint(0, 59), seconds=RNG.randint(0, 59))
    return min(stamp, datetime.now(timezone.utc) - timedelta(minutes=5))


def fill(template: str, campaign: dict) -> str:
    return template.format(
        d=RNG.choice(campaign["domains"]) if campaign["domains"] else "",
        p=RNG.choice(campaign["phones"]) if campaign["phones"] else "",
        u=RNG.choice(campaign["upi"]) if campaign["upi"] else "pay.desk@okaxis",
    )


def build_items() -> list[dict]:
    items = []
    for key, campaign in CAMPAIGNS.items():
        for _ in range(campaign["weight"]):
            items.append({"text": fill(RNG.choice(campaign["texts"]), campaign), "campaign": key,
                          "at": when(campaign["window"]), "source": RNG.choice(SOURCES)})
    for number in range(1, 15):
        items.append({"text": RNG.choice(SINGLES).format(n=number), "campaign": None, "at": when((0, DAYS - 1)), "source": RNG.choice(SOURCES)})
    for text, source in LEGIT:
        items.append({"text": text, "campaign": "legit", "at": when((0, DAYS - 1)), "source": source})
    items.sort(key=lambda i: i["at"])
    return items


def guard() -> None:
    name = urlsplit(settings.database_url or "").path.strip("/")
    if not settings.demo_mode or "demo" not in name:
        sys.exit(f"Refusing to seed: DEMO_MODE must be true and the database name must contain 'demo' (is '{name}').")


def wipe() -> None:
    with connect() as c:
        for table in ("decisions", "case_jobs", "cases", "analysis_jobs", "citizen_reports", "public_events"):
            c.execute(f"DELETE FROM {table}")


def make_accounts() -> None:
    for username, role in ACCOUNTS:
        if auth_store.by_username(username) is None:
            auth_store.create(username, auth_service.hash_password(DEMO_PASSWORD), role)


def store_job(item: dict, owner: str) -> str:
    request = {"kind": "message", "text": item["text"], "source": item["source"], "synthetic": True}
    result = analysis_service.run({"kind": "message", "text": item["text"]})
    job_id, at = uuid4(), item["at"]
    with connect() as c:
        c.execute(
            """INSERT INTO analysis_jobs (id,status,request,result,attempts,owner,created_at,updated_at,started_at,finished_at)
               VALUES (%s,'succeeded',%s,%s,1,%s,%s,%s,%s,%s)""",
            (job_id, json.dumps(request), json.dumps(result), owner, at, at + timedelta(seconds=3), at + timedelta(seconds=1), at + timedelta(seconds=3)))
    item["job_id"], item["level"] = job_id, result["risk_assessment"]["risk_level"]
    return item["level"]


def seed_reports(now: datetime) -> int:
    count = 0
    for key, campaign in CAMPAIGNS.items():
        for _ in range(max(4, campaign["weight"] // 4)):
            indicators = [f"http://{RNG.choice(campaign['domains'])}"] if campaign["domains"] else []
            if campaign["phones"] and RNG.random() < 0.7:
                indicators.append(RNG.choice(campaign["phones"]))
            if campaign["upi"] and RNG.random() < 0.6:
                indicators.append(RNG.choice(campaign["upi"]))
            level = RNG.choices(["high", "medium", "insufficient_evidence"], [8, 2, 1])[0]
            reference = public_store.create_report({
                "kind": "message", "risk_level": level, "scam_type": campaign["scam"], "channel": RNG.choice(CHANNELS),
                "incident_when": "Synthetic demonstration report", "details": RNG.choice(REPORT_STORIES) + " (synthetic)",
                "amount_lost": RNG.choice(["", "", "", "Rs 500", "Rs 2,499", "Rs 18,000", "Rs 85,000"]),
                "indicators": indicators, "reporter_type": RNG.choice(["citizen", "citizen", "student", "government_employee", "organisation"]),
            })
            status = RNG.choices([s for s, _ in STATUS_BY_AGE], [w for _, w in STATUS_BY_AGE])[0]
            stamp = when(campaign["window"])
            with connect() as c:
                c.execute("UPDATE citizen_reports SET created_at=%s, updated_at=%s, status=%s WHERE reference=%s", (stamp, stamp, status, reference))
            count += 1
    return count


def seed_events() -> int:
    """Anonymous usage counts for the public Check page, spread over the period."""
    rows = []
    for _ in range(1400):
        stamp = when((0, DAYS - 1))
        level = RNG.choices(["high", "medium", "low", "insufficient_evidence"], [28, 14, 6, 52])[0]
        scam = RNG.choice([c["scam"] for c in CAMPAIGNS.values()]) if level in ("high", "medium") else None
        rows.append((stamp, "check", RNG.choice(["message", "message", "message", "url", "url", "image"]), level, scam))
    with connect() as c:
        c.cursor().executemany("INSERT INTO public_events (at,event,kind,risk_level,scam_type) VALUES (%s,%s,%s,%s,%s)", rows)
    return len(rows)


def seed_cases_and_decisions(items: list[dict]) -> tuple[int, int]:
    owners = ["demo.officer1", "demo.officer2"]
    cases = decisions = 0
    for key, campaign in CAMPAIGNS.items():
        linked = [i for i in items if i["campaign"] == key and i["level"] in ("high", "medium")]
        if len(linked) < 3:
            continue
        owner = owners[cases % 2]
        case = case_store.create_case(owner, f"{campaign['label']}: possible campaign (synthetic)")
        started = min(i["at"] for i in linked)
        for item in linked[:30]:
            case_store.add_job_to_case(UUID(case["id"]), item["job_id"], owner)
        with connect() as c:
            c.execute("UPDATE cases SET created_at=%s, updated_at=%s, status=%s WHERE id=%s",
                      (started, datetime.now(timezone.utc) - timedelta(hours=RNG.randint(1, 40)), "closed" if key == "post" else "open", case["id"]))
        cases += 1
    for item in items:
        if item["campaign"] == "legit":
            choice = "not_fraud"
        elif item["level"] == "high" and RNG.random() < 0.55:
            choice = RNG.choice(["confirmed_fraud", "confirmed_fraud", "confirmed_fraud", "suspicious"])
        elif item["level"] == "medium" and RNG.random() < 0.4:
            choice = RNG.choice(["suspicious", "needs_more_information"])
        else:
            continue
        if item["campaign"] == "legit" and RNG.random() < 0.3:
            continue
        actor = RNG.choice(["demo.officer1", "demo.officer2"])
        saved = case_store.add_decision(item["job_id"], actor, choice, "Synthetic demonstration decision.")
        with connect() as c:
            c.execute("UPDATE decisions SET created_at=%s WHERE id=%s", (item["at"] + timedelta(hours=RNG.randint(1, 20)), saved["id"]))
        decisions += 1
    return cases, decisions


def main() -> None:
    guard()
    for module in (job_store, auth_store, case_store, public_store):
        module.ensure_schema()
    wipe()
    make_accounts()
    items = build_items()
    levels: dict[str, int] = {}
    for number, item in enumerate(items, start=1):
        owner = RNG.choice(["demo.officer1", "demo.officer1", "demo.officer2"])
        level = store_job(item, owner)
        levels[level] = levels.get(level, 0) + 1
        if number % 40 == 0:
            print(f"  analysed {number}/{len(items)}", flush=True)
    reports = seed_reports(datetime.now(timezone.utc))
    events = seed_events()
    cases, decisions = seed_cases_and_decisions(items)
    print(json.dumps({"analyses": len(items), "by_rating": levels, "citizen_reports": reports, "usage_events": events,
                      "cases": cases, "decisions": decisions, "accounts": [name for name, _ in ACCOUNTS]}, indent=2))


if __name__ == "__main__":
    main()
