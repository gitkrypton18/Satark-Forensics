"""Public citizen help bot: answers common cyber-fraud questions from a fixed FAQ by TF-IDF cosine similarity.

No model, no network call, nothing stored, and the question text is never logged. If nothing matches well it says so
and points to 1930 instead of guessing. Hindi and Gujarati answers are drafts that need native-speaker review.
"""
from __future__ import annotations

import math
import re
from collections import Counter

LANGS = ("en", "hi", "gu")
MIN_SCORE = 0.14
_TOKEN = re.compile(r"[\wऀ-ॿ઀-૿]+")

# id, extra keywords, (q en/hi/gu), (a en/hi/gu)
FAQ = [
    ("shared_otp", "otp pin cvv shared gave told password code ओटीपी साझा दे दिया शेयर",
     ("I shared my OTP or PIN. What now?", "मैंने अपना OTP या PIN साझा कर दिया। अब क्या करूँ?", "મેં મારો OTP કે PIN શેર કરી દીધો. હવે શું કરું?"),
     ("Call your bank immediately and ask to block the card, UPI and net banking. Then call 1930 and report at cybercrime.gov.in. Change your passwords. Speed matters most.",
      "तुरंत अपने बैंक को कॉल करके कार्ड, UPI और नेट बैंकिंग ब्लॉक कराएँ। फिर 1930 पर कॉल करें और cybercrime.gov.in पर रिपोर्ट करें। पासवर्ड बदलें। गति सबसे ज़रूरी है।",
      "તરત તમારી બેંકને કૉલ કરી કાર્ડ, UPI અને નેટ બેંકિંગ બ્લૉક કરાવો. પછી 1930 પર કૉલ કરો અને cybercrime.gov.in પર ફરિયાદ કરો. પાસવર્ડ બદલો. ઝડપ સૌથી મહત્વની છે.")),
    ("how_report", "report complaint file where how helpline police cybercrime portal शिकायत रिपोर्ट दर्ज ફરિયાદ નોંધાવો",
     ("How do I report cyber fraud?", "साइबर ठगी की रिपोर्ट कैसे करूँ?", "સાયબર છેતરપિંડીની ફરિયાદ કેવી રીતે કરવી?"),
     ("Call the National Cyber Crime Helpline 1930 or report online at cybercrime.gov.in. Keep screenshots, phone numbers, links and transaction details ready. You can also use the Report option on the Check page to prepare a summary.",
      "राष्ट्रीय साइबर अपराध हेल्पलाइन 1930 पर कॉल करें या cybercrime.gov.in पर ऑनलाइन रिपोर्ट करें। स्क्रीनशॉट, फ़ोन नंबर, लिंक और लेन-देन का विवरण तैयार रखें। चेक पेज पर रिपोर्ट विकल्प से सारांश भी बना सकते हैं।",
      "રાષ્ટ્રીય સાયબર ક્રાઇમ હેલ્પલાઇન 1930 પર કૉલ કરો અથવા cybercrime.gov.in પર ઑનલાઇન ફરિયાદ કરો. સ્ક્રીનશૉટ, ફોન નંબર, લિંક અને વ્યવહારની વિગતો તૈયાર રાખો. ચેક પેજ પર રિપોર્ટ વિકલ્પથી સારાંશ પણ બનાવી શકો.")),
    ("helpline", "1930 helpline number phone call emergency हेल्पलाइन नंबर હેલ્પલાઇન નંબર",
     ("What is the cyber crime helpline number?", "साइबर अपराध हेल्पलाइन नंबर क्या है?", "સાયબર ક્રાઇમ હેલ્પલાઇન નંબર શું છે?"),
     ("The National Cyber Crime Helpline is 1930. For online reports use cybercrime.gov.in.", "राष्ट्रीय साइबर अपराध हेल्पलाइन 1930 है। ऑनलाइन रिपोर्ट के लिए cybercrime.gov.in का उपयोग करें।", "રાષ્ટ્રીય સાયબર ક્રાઇમ હેલ્પલાઇન 1930 છે. ઑનલાઇન ફરિયાદ માટે cybercrime.gov.in વાપરો.")),
    ("upi_refund", "upi refund qr scan collect request money receive pin paytm phonepe gpay यूपीआई रिफंड क्यूआर",
     ("Someone asked me to scan a QR or approve a request to receive money", "किसी ने पैसे पाने के लिए QR स्कैन या रिक्वेस्ट मंज़ूर करने को कहा", "કોઈએ પૈસા મેળવવા QR સ્કૅન કે રિક્વેસ્ટ મંજૂર કરવા કહ્યું"),
     ("This is a common fraud. Scanning a QR or entering your UPI PIN always SENDS money; receiving never needs a PIN. Decline the request and do not share your PIN.",
      "यह आम ठगी है। QR स्कैन करना या UPI PIN डालना हमेशा पैसे भेजता है; पैसे पाने के लिए PIN नहीं लगता। रिक्वेस्ट अस्वीकार करें और PIN साझा न करें।",
      "આ સામાન્ય છેતરપિંડી છે. QR સ્કૅન કરવું કે UPI PIN નાખવો હંમેશા પૈસા મોકલે છે; પૈસા મેળવવા PIN જોઈતો નથી. રિક્વેસ્ટ નકારો અને PIN શેર ન કરો.")),
    ("digital_arrest", "digital arrest police cbi customs video call arrest warrant parcel डिजिटल अरेस्ट पुलिस ગિરફ્તારી ડિજિટલ અરેસ્ટ",
     ("A caller says I am under digital arrest", "कॉल करने वाला कहता है मैं डिजिटल अरेस्ट में हूँ", "કૉલ કરનાર કહે છે હું ડિજિટલ અરેસ્ટમાં છું"),
     ("There is no digital arrest in law. No agency arrests people or collects money over a call. Hang up, do not send money, and call 1930.",
      "कानून में डिजिटल अरेस्ट जैसा कुछ नहीं है। कोई एजेंसी फ़ोन पर गिरफ़्तारी या पैसे नहीं वसूलती। फ़ोन काटें, पैसे न भेजें और 1930 पर कॉल करें।",
      "કાયદામાં ડિજિટલ અરેસ્ટ જેવું કંઈ નથી. કોઈ એજન્સી ફોન પર ધરપકડ કે પૈસા વસૂલતી નથી. ફોન કાપો, પૈસા ન મોકલો અને 1930 પર કૉલ કરો.")),
    ("kyc", "kyc update expired bank account blocked pan link sms केवाईसी अपडेट खाता બંધ કેવાયસી",
     ("I got a message to update KYC or my account will be blocked", "KYC अपडेट न करने पर खाता बंद होने का संदेश आया", "KYC અપડેટ ન કરો તો ખાતું બંધ થશે એવો સંદેશ આવ્યો"),
     ("Banks do not ask for KYC through links or calls. Do not click. Visit your branch or open the bank's official app that you installed yourself.",
      "बैंक लिंक या कॉल से KYC नहीं माँगते। क्लिक न करें। अपनी शाखा जाएँ या खुद इंस्टॉल किया बैंक का आधिकारिक ऐप खोलें।",
      "બેંકો લિંક કે કૉલથી KYC માગતી નથી. ક્લિક ન કરો. તમારી શાખાએ જાઓ અથવા જાતે ઇન્સ્ટૉલ કરેલી બેંકની સત્તાવાર એપ ખોલો.")),
    ("lottery", "lottery prize won winner gift fee tax processing लॉटरी इनाम जीत લૉટરી ઇનામ",
     ("I won a lottery or prize", "मैंने लॉटरी या इनाम जीता", "મેં લૉટરી કે ઇનામ જીત્યું"),
     ("Real prizes never ask you to pay a fee first. Ignore and delete the message.", "असली इनाम में पहले फ़ीस नहीं माँगी जाती। संदेश अनदेखा करें और हटा दें।", "સાચા ઇનામમાં પહેલાં ફી માગતા નથી. સંદેશ અવગણો અને ડિલીટ કરો.")),
    ("job_scam", "job task telegram whatsapp earn online deposit part time work नौकरी टास्क कमाई નોકરી ટાસ્ક",
     ("An online job asks me to pay a deposit", "ऑनलाइन नौकरी में जमा राशि माँगी जा रही है", "ઑનલાઇન નોકરીમાં ડિપોઝિટ માગવામાં આવે છે"),
     ("A real job never asks you to pay to start. Easy tasks like liking videos for high pay are a known scam. Stop and report the account.",
      "असली नौकरी शुरू करने के लिए पैसे नहीं माँगती। वीडियो लाइक जैसे आसान काम के लिए ऊँची कमाई जानी-पहचानी ठगी है। रुकें और अकाउंट की रिपोर्ट करें।",
      "સાચી નોકરી શરૂ કરવા પૈસા માગતી નથી. વીડિયો લાઇક જેવા સરળ કામ માટે ઊંચી કમાણી જાણીતી છેતરપિંડી છે. અટકો અને એકાઉન્ટની ફરિયાદ કરો.")),
    ("check_link", "check link url website safe verify domain phishing fake site લિંક वेबसाइट लिंक जाँच",
     ("How can I check a suspicious link?", "संदिग्ध लिंक कैसे जाँचें?", "શંકાસ્પદ લિંક કેવી રીતે તપાસવી?"),
     ("Do not open it. Paste it into the Check page to look for warning signs. We cannot confirm a link is safe, so for banks and government sites type the address yourself.",
      "इसे न खोलें। चेतावनी संकेत देखने के लिए इसे चेक पेज पर चिपकाएँ। हम किसी लिंक को सुरक्षित होने की पुष्टि नहीं कर सकते, इसलिए बैंक और सरकारी साइट का पता खुद टाइप करें।",
      "તે ખોલશો નહીં. ચેતવણી સંકેતો જોવા ચેક પેજ પર પેસ્ટ કરો. અમે લિંક સુરક્ષિત હોવાની પુષ્ટિ કરી શકતા નથી, તેથી બેંક અને સરકારી સાઇટનું સરનામું જાતે ટાઇપ કરો.")),
    ("password", "password strong weak change two step verification 2fa manager पासवर्ड मज़बूत पासवર્ડ",
     ("How do I make a strong password?", "मज़बूत पासवर्ड कैसे बनाएँ?", "મજબૂત પાસવર્ડ કેવી રીતે બનાવવો?"),
     ("Use 12 or more characters, a few unrelated words, never names or birth dates, a different password for every account, and turn on two-step verification. Try the password check on the Awareness page.",
      "12 या अधिक अक्षर, कुछ असंबंधित शब्द रखें; नाम या जन्म तिथि नहीं; हर खाते का अलग पासवर्ड और टू-स्टेप वेरिफ़िकेशन चालू करें। जागरूकता पेज पर पासवर्ड जाँच आज़माएँ।",
      "12 કે વધુ અક્ષરો, કેટલાક અસંબંધિત શબ્દો રાખો; નામ કે જન્મ તારીખ નહીં; દરેક ખાતા માટે અલગ પાસવર્ડ અને ટુ-સ્ટેપ વેરિફિકેશન ચાલુ કરો. જાગૃતિ પેજ પર પાસવર્ડ તપાસ અજમાવો.")),
    ("money_lost", "lost money transferred sent paid cheated refund recover bank freeze पैसे गए ठगी रिफंड પૈસા ગયા",
     ("I already lost money. Can I get it back?", "मेरे पैसे चले गए। क्या वापस मिल सकते हैं?", "મારા પૈસા ગયા. શું પાછા મળી શકે?"),
     ("Act within the first hours: call 1930 and your bank, share the transaction details, and report at cybercrime.gov.in. Recovery is not guaranteed, but speed improves the chance of freezing the money.",
      "पहले कुछ घंटों में कार्रवाई करें: 1930 और अपने बैंक को कॉल करें, लेन-देन का विवरण दें और cybercrime.gov.in पर रिपोर्ट करें। वापसी की गारंटी नहीं, पर गति से पैसे फ़्रीज़ होने की संभावना बढ़ती है।",
      "પહેલા કેટલાક કલાકમાં પગલાં લો: 1930 અને તમારી બેંકને કૉલ કરો, વ્યવહારની વિગતો આપો અને cybercrime.gov.in પર ફરિયાદ કરો. પાછા મળવાની ખાતરી નથી, પણ ઝડપથી પૈસા ફ્રીઝ થવાની શક્યતા વધે છે.")),
    ("loan_app", "loan app instant loan contacts photos harassment recovery agent लोन ऐप लोन લોન એપ",
     ("An instant loan app is harassing me", "इंस्टेंट लोन ऐप मुझे परेशान कर रहा है", "ઇન્સ્ટન્ટ લોન એપ મને પરેશાન કરે છે"),
     ("Do not pay extra demands. Uninstall the app, tell your contacts to ignore messages, keep screenshots, and report to 1930. Borrow only from banks and RBI-registered lenders.",
      "अतिरिक्त माँगें न चुकाएँ। ऐप अनइंस्टॉल करें, संपर्कों को संदेश अनदेखा करने को कहें, स्क्रीनशॉट रखें और 1930 पर रिपोर्ट करें। केवल बैंक और RBI-पंजीकृत ऋणदाताओं से लें।",
      "વધારાની માગણીઓ ન ચૂકવો. એપ અનઇન્સ્ટૉલ કરો, સંપર્કોને સંદેશ અવગણવા કહો, સ્ક્રીનશૉટ રાખો અને 1930 પર ફરિયાદ કરો. ફક્ત બેંક અને RBI-નોંધાયેલા ધિરાણકર્તા પાસેથી લો.")),
]
_DOCS = [" ".join([e[1], *e[2], *e[3]]) for e in FAQ]


def _features(text: str) -> list[str]:
    out = []
    for t in _TOKEN.findall(text.casefold()):
        if len(t) >= 2:
            out.append(t)
            if len(t) > 5:
                out.append("~" + t[:4])
    return out


_DF = Counter(f for d in _DOCS for f in set(_features(d)))
_IDF = {f: math.log((1 + len(_DOCS)) / (1 + c)) + 1 for f, c in _DF.items()}


def _vector(text: str) -> dict[str, float]:
    counts = Counter(f for f in _features(text) if f in _IDF)
    vec = {f: (1 + math.log(c)) * _IDF[f] for f, c in counts.items()}
    norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
    return {f: v / norm for f, v in vec.items()}


_VECS = [_vector(d) for d in _DOCS]
NO_MATCH = ("I do not have a good answer for that. Please see the Awareness page, or call the helpline 1930 for urgent help.",
            "इसका मेरे पास अच्छा उत्तर नहीं है। कृपया जागरूकता पेज देखें, या तुरंत मदद के लिए हेल्पलाइन 1930 पर कॉल करें।",
            "તેનો મારી પાસે સારો જવાબ નથી. કૃપા કરીને જાગૃતિ પેજ જુઓ, અથવા તાત્કાલિક મદદ માટે હેલ્પલાઇન 1930 પર કૉલ કરો.")


def ask(question: str, lang: str = "en") -> dict:
    lang = lang if lang in LANGS else "en"
    i = LANGS.index(lang)
    q = _vector(question[:400])
    scores = sorted(((sum(w * vec.get(f, 0.0) for f, w in q.items()), idx) for idx, vec in enumerate(_VECS)), reverse=True)
    best, idx = scores[0]
    if best < MIN_SCORE or not q:
        return {"matched": False, "score": round(best, 3), "answer": NO_MATCH[i], "source": None}
    entry = FAQ[idx]
    return {"matched": True, "score": round(best, 3), "answer": entry[3][i], "matched_question": entry[2][i], "source": f"faq:{entry[0]}"}


def suggestions(lang: str = "en") -> list[str]:
    i = LANGS.index(lang if lang in LANGS else "en")
    return [e[2][i] for e in FAQ[:6]]
