"""Language-independent scam rules for English, Hindi and Gujarati text (Devanagari, Gujarati script and romanised terms).

These are fixed, readable patterns for situations that are scams almost by definition: being asked to hand over an
OTP/PIN/password, remote-access apps, 'digital arrest' threats, fees to collect a prize or loan, and secrecy demands.
They exist because the trained classifiers have little or no Gujarati data. A rule hit is a *signal*, never a verdict:
the risk fusion treats it as one independent line of evidence. Genuine bank texts say "do not share your OTP", so a
request is ignored when a negation sits next to it. No model, no network, no training data.
"""
from __future__ import annotations

import re

VERSION = "lexicon_rules_v1"

_ED = r"[\wऀ-ॿ઀-૿]"   # letters plus Devanagari/Gujarati combining marks (\b mis-fires on those)
_NEGATION = re.compile(
    rf"(?<!{_ED})(?:do\s*not|don['’]?t|never|not|no\s+one|nobody|without|नहीं(?!\s*तो)|न|ना|कभी|मत|નથી|નહીં|ન|ક્યારેય|કદી)(?!{_ED})", re.I)

_SECRET = (r"(?:otp|one[- ]time (?:password|pin|code)|pin|upi pin|mpin|cvv|cvc|password|passcode|card (?:number|details)|"
           r"aadhaar|aadhar|pan (?:number|card)|net ?banking|ओटीपी|ओ\.?टी\.?पी|पिन|सीवीवी|पासवर्ड|कार्ड नंबर|आधार|पैन|"
           r"ઓટીપી|પિન|સીવીવી|પાસવર્ડ|કાર્ડ નંબર|આધાર|પાન)")
_REQUEST_GIVE = (r"(?:share|send|tell|give|provide|read out|forward|reply with|disclose|"
                 r"बताएं|बताइए|बताओ|बताएँ|बताये|बता दें|शेयर|भेजें|भेजिए|भेजो|दें|दीजिए|दे दें|साझा|"
                 r"જણાવો|જણાવશો|શેર|મોકલો|આપો|આપશો|જણાવી દો)")
_REQUEST_ENTER = r"(?:enter|submit|confirm|डालें|भरें|નાખો|ભરો)"
# "Please enter the OTP to proceed" is how genuine one-time-password texts end, so entering is only a request when the
# thing entered is something other than the OTP.
_SECRET_NOT_OTP = (r"(?:pin|upi pin|mpin|cvv|cvc|password|passcode|card (?:number|details)|aadhaar|aadhar|pan (?:number|card)|"
                   r"net ?banking|पिन|सीवीवी|पासवर्ड|कार्ड नंबर|आधार|पैन|પિન|સીવીવી|પાસવર્ડ|કાર્ડ નંબર|આધાર|પાન)")

_SECRET_REQUEST = [
    re.compile(rf"{_REQUEST_GIVE}\W+(?:\S+\W+){{0,4}}?{_SECRET}", re.I),
    re.compile(rf"{_SECRET}\W+(?:\S+\W+){{0,5}}?{_REQUEST_GIVE}", re.I),
    re.compile(rf"{_REQUEST_ENTER}\W+(?:\S+\W+){{0,4}}?{_SECRET_NOT_OTP}", re.I),
    re.compile(rf"{_SECRET_NOT_OTP}\W+(?:\S+\W+){{0,5}}?{_REQUEST_ENTER}", re.I),
]
_REMOTE = re.compile(r"\b(?:anydesk|any desk|teamviewer|team viewer|quick ?support|rustdesk|ammyy|airdroid|screen ?share app)\b|एनीडेस्क|टीमव्यूअर|એનીડેસ્ક", re.I)
_AUTHORITY = re.compile(
    r"\b(?:cbi|narcotics|ncb|customs|cyber ?cell|cyber ?crime|trai|police|crime branch|income tax|supreme court)\b|पुलिस|सीबीआई|कस्टम|क्राइम ब्रांच|"
    r"પોલીસ|સીબીઆઈ|કસ્ટમ|ક્રાઇમ બ્રાન્ચ", re.I)
_THREAT = re.compile(
    r"\b(?:arrest(?:ed)?|warrant|case (?:has been )?(?:registered|filed)|money laundering|drugs?|illegal|fir|summons?|detained)\b|"
    r"गिरफ्तार|वारंट|मनी लॉन्ड्रिंग|ड्रग|एफआईआर|ધરપકડ|વોરંટ|મની લોન્ડરિંગ|ડ્રગ|એફઆઈઆર", re.I)
_DIGITAL_ARREST = re.compile(r"digital\s+arrest|डिजिटल\s+अरेस्ट|डिजिटल\s+गिरफ्तारी|ડિજિટલ\s+(?:અરેસ્ટ|એરેસ્ટ|ધરપકડ)", re.I)
_FEE = re.compile(
    r"\b(?:processing|registration|clearance|delivery|customs|release|insurance|tax|gst|activation|verification|courier)\s+(?:fee|fees|charge|charges|payment|amount)\b|"
    r"प्रोसेसिंग\s+फ़?ीस|रजिस्ट्रेशन\s+फ़?ीस|क्लियरेंस\s+चार्ज|प्रोसेसिंग\s+શુલ્ક|પ્રોસેસિંગ\s+ફી|રજીસ્ટ્રેશન\s+ફી|ક્લિયરન્સ\s+ચાર્જ", re.I)
_PRIZE = re.compile(
    r"\b(?:prize|lottery|lucky draw|winner|you(?:'ve| have)? won|gift|loan|parcel|courier|job offer|kbc|reward)\b|"
    r"इनाम|लॉटरी|जीत|पार्सल|लोन|कूरियर|નોકરી|લોટરી|ઇનામ|જીત્યા|પાર્સલ|લોન|કુરિયર", re.I)
_SECRECY = re.compile(
    r"\b(?:do ?n[o']t (?:tell|inform)|keep (?:this|it) (?:a )?(?:secret|confidential)|tell (?:no ?one|nobody)|don'?t tell anyone)\b|"
    r"किसी को (?:न|मत) बता|किसी से (?:न|मत) कह|किसी को जानकारी न|કોઈને (?:ન|નહીં) (?:કહો|કહેશો|જણાવો|જણાવશો)|કોઈને જાણ ન", re.I)
_SHARE_THIS = re.compile(r"\bdo ?n[o'’]t share this with\b", re.I)
_UPI_TRICK = re.compile(
    r"\b(?:enter|type|put|share)\s+(?:your\s+)?(?:upi\s+)?pin\s+(?:to|for)\s+(?:receive|get|claim|credit|accept)\b|"
    r"\baccept\s+(?:the\s+)?(?:collect\s+)?request\s+to\s+(?:receive|get|claim)\b|\bscan\s+(?:this\s+)?qr(?:\s+code)?\s+to\s+(?:receive|get|claim)\b", re.I)
_EARN = re.compile(r"\b(?:earn|income|salary)\b.{0,40}\b(?:per day|a day|daily|per task|per video|every day)\b|कमाएँ.{0,30}(?:रोज़|प्रतिदिन)|કમાઓ.{0,30}(?:રોજ|દરરોજ)", re.I | re.S)
_TASK = re.compile(r"\b(?:telegram|whatsapp group|work from home|part[- ]time|like videos?|subscribe|rate (?:and )?review)\b|टेलीग्राम|वर्क फ्रॉम होम|ટેલિગ્રામ|વર્ક ફ્રોમ હોમ", re.I)

RULE_TEXT = {
    "rule_secret_request": "Asks you to share an OTP, PIN, password or card detail",
    "rule_remote_access": "Mentions a remote-access app (AnyDesk, TeamViewer or similar)",
    "rule_digital_arrest": "Threatens arrest or legal action by police or an agency",
    "rule_advance_fee": "Asks for a fee to receive a prize, loan or parcel",
    "rule_secrecy": "Tells you not to tell anyone",
    "rule_upi_trick": "Asks you to enter a UPI PIN or accept a request in order to receive money",
    "rule_task_scam": "Offers daily earnings for simple online tasks",
}


def _negated(text: str, start: int, end: int) -> bool:
    # the whole matched span and its surroundings: "do not share it" has the negation between the secret and the verb
    return bool(_NEGATION.search(text[max(0, start - 28):end + 22]))


_SENTENCE_END = re.compile(r"[.!?\n|।]")
_WARNING_CONTEXT = re.compile(
    r"\b(?:scams?|fraud(?:sters?)?|awareness|beware|avoid|"
    r"never\s+(?:install|download|fall|trust|share|pay|click|respond)|do\s*not\s+(?:install|download|fall|trust|click|respond))\b", re.I)


def _warns_about_it(text: str, start: int, end: int) -> bool:
    """True when the sentence containing a match is advice or awareness text about that very thing, for example
    'Never install AnyDesk for a digital arrest scam' from a bank or police notice. A real demand to install it
    has no such wording. This lowers one false alarm; it can never make a message safe."""
    left = max((m.end() for m in _SENTENCE_END.finditer(text, 0, start)), default=0)
    right = _SENTENCE_END.search(text, end)
    return bool(_WARNING_CONTEXT.search(text[left:right.start() if right else len(text)]))


def scan(text: str) -> list[dict]:
    """Return the rules that fire as [{"code", "text", "matched"}]. Cheap enough to run on every analysis."""
    if not text or not text.strip():
        return []
    t = text[:20000]
    hits: dict[str, str] = {}
    for pattern in _SECRET_REQUEST:
        for m in pattern.finditer(t):
            if not _negated(t, m.start(), m.end()):
                hits["rule_secret_request"] = m.group(0)[:60]
                break
        if "rule_secret_request" in hits:
            break
    if (m := _REMOTE.search(t)) and not _warns_about_it(t, m.start(), m.end()):
        hits["rule_remote_access"] = m.group(0)
    if (m := _DIGITAL_ARREST.search(t)):
        if not _warns_about_it(t, m.start(), m.end()):
            hits["rule_digital_arrest"] = m.group(0)
    elif _AUTHORITY.search(t) and (m := _THREAT.search(t)) and not _warns_about_it(t, m.start(), m.end()):
        hits["rule_digital_arrest"] = m.group(0)
    if (m := _FEE.search(t)) and _PRIZE.search(t):
        hits["rule_advance_fee"] = m.group(0)
    if (m := _SECRECY.search(t)):
        hits["rule_secrecy"] = m.group(0)
    elif (m := _SHARE_THIS.search(t)) and not re.search(_SECRET, t, re.I) and not re.search(r"\b(?:code|otp)\b", t, re.I):
        hits["rule_secrecy"] = m.group(0)
    if (m := _UPI_TRICK.search(t)):
        hits["rule_upi_trick"] = m.group(0)
    if _EARN.search(t) and (m := _TASK.search(t)):
        hits["rule_task_scam"] = m.group(0)
    return [{"code": code, "text": RULE_TEXT[code], "matched": matched} for code, matched in hits.items()]


_OTP = re.compile(r"\b(?:otp|one[- ]time (?:password|pin|code)|verification code)\b|ओटीपी|ઓટીપી", re.I)
_CODE = re.compile(r"(?<![\w.])\d{4,8}(?![\w.])")
_DO_NOT_SHARE = re.compile(
    r"(?:do\s*not|don'?t|never)\s+(?:share|disclose|give|tell)|साझा\s+न\s+करें|किसी\s+(?:से|को)\s+(?:न|मत)\s+(?:बताएं|बताएँ|दें|कहें)|"
    r"શેર\s+ન\s+કરો|કોઈને\s+(?:ન|નહીં)\s+(?:આપો|કહો|જણાવો)", re.I)


def notices(text: str) -> list[str]:
    """Patterns typical of genuine notices. They never make a message safe: the fusion only uses them to stop a model's
    known false alarm (a genuine one-time-password text) from being rated medium on its own."""
    if text and len(text) <= 300 and _OTP.search(text) and (_DO_NOT_SHARE.search(text) or _CODE.search(text)):
        return ["otp_notice"]
    return []
