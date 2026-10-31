/**
 * Plain-language text for the public Check and Awareness pages, in English, Hindi and Gujarati.
 * Hindi and Gujarati were drafted, not professionally translated: have a native speaker review them before real use.
 */
export type Lang = "en" | "hi" | "gu";
export const LANGS: { code: Lang; label: string }[] = [
  { code: "en", label: "English" },
  { code: "hi", label: "हिन्दी" },
  { code: "gu", label: "ગુજરાતી" },
];

type Tri = readonly [string, string, string]; // en, hi, gu
const pick = (value: Tri, lang: Lang) => value[lang === "en" ? 0 : lang === "hi" ? 1 : 2];

const UI = {
  title: ["Could this message be a scam?", "क्या यह संदेश ठगी हो सकता है?", "શું આ સંદેશ છેતરપિંડી હોઈ શકે?"],
  subtitle: [
    "Paste a suspicious SMS, WhatsApp message, link, email or call text, or upload a screenshot, PDF, email file or recording. We look for warning signs. Nothing you submit is saved.",
    "कोई संदिग्ध SMS, WhatsApp संदेश, लिंक, ईमेल या कॉल का टेक्स्ट चिपकाएँ, या स्क्रीनशॉट, PDF, ईमेल फ़ाइल या रिकॉर्डिंग अपलोड करें। हम चेतावनी के संकेत खोजते हैं। आपका भेजा कुछ भी सहेजा नहीं जाता।",
    "શંકાસ્પદ SMS, WhatsApp સંદેશ, લિંક, ઇમેઇલ અથવા કૉલનું લખાણ પેસ્ટ કરો, અથવા સ્ક્રીનશૉટ, PDF, ઇમેઇલ ફાઇલ કે રેકૉર્ડિંગ અપલોડ કરો. અમે ચેતવણીના સંકેતો શોધીએ છીએ. તમે મોકલેલું કંઈ સાચવવામાં આવતું નથી.",
  ],
  paste: ["Paste text", "टेक्स्ट चिपकाएँ", "લખાણ પેસ્ટ કરો"],
  upload: ["Upload file", "फ़ाइल अपलोड करें", "ફાઇલ અપલોડ કરો"],
  message: ["SMS / WhatsApp", "SMS / WhatsApp", "SMS / WhatsApp"],
  url: ["Link", "लिंक", "લિંક"],
  email: ["Email", "ईमेल", "ઇમેઇલ"],
  transcript: ["Call text", "कॉल का टेक्स्ट", "કૉલનું લખાણ"],
  placeholder: ["Paste exactly what you received", "जो मिला है वैसा ही यहाँ चिपकाएँ", "જે મળ્યું છે તે જેમનું તેમ અહીં પેસ્ટ કરો"],
  chooseFile: ["Choose a file (PNG, JPG, PDF, EML, WAV, MP3)", "फ़ाइल चुनें (PNG, JPG, PDF, EML, WAV, MP3)", "ફાઇલ પસંદ કરો (PNG, JPG, PDF, EML, WAV, MP3)"],
  check: ["Check now", "अभी जाँचें", "હમણાં તપાસો"],
  checking: ["Checking…", "जाँच हो रही है…", "તપાસ ચાલી રહી છે…"],
  failed: ["The check could not be completed. Please try again.", "जाँच पूरी नहीं हो सकी। कृपया फिर कोशिश करें।", "તપાસ પૂર્ણ થઈ શકી નહીં. ફરી પ્રયાસ કરો."],
  notSaved: ["Nothing you submit is saved. Only anonymous counts are kept.", "आपका भेजा कुछ भी सहेजा नहीं जाता। केवल गुमनाम गिनती रखी जाती है।", "તમે મોકલેલું કંઈ સાચવાતું નથી. ફક્ત અજ્ઞાત ગણતરી રાખવામાં આવે છે."],
  cannotConfirmSafe: [
    "This tool cannot confirm that anything is safe. It only looks for warning signs.",
    "यह टूल किसी चीज़ को सुरक्षित होने की पुष्टि नहीं कर सकता। यह केवल चेतावनी के संकेत खोजता है।",
    "આ ટૂલ કોઈ બાબત સુરક્ષિત હોવાની પુષ્ટિ કરી શકતું નથી. તે ફક્ત ચેતવણીના સંકેતો શોધે છે.",
  ],
  whyTitle: ["Why", "क्यों", "શા માટે"],
  found: ["What we found in it", "इसमें हमें क्या मिला", "તેમાં અમને શું મળ્યું"],
  doTitle: ["What to do now", "अब क्या करें", "હવે શું કરવું"],
  levelHigh: ["High risk: likely a scam", "ज़्यादा जोखिम: धोखाधड़ी की संभावना", "ઊંચું જોખમ: છેતરપિંડીની શક્યતા"],
  levelMedium: ["Suspicious: be careful", "संदिग्ध: सावधान रहें", "શંકાસ્પદ: સાવધાન રહો"],
  levelLow: ["A few warning signs", "कुछ चेतावनी संकेत", "કેટલાક ચેતવણી સંકેતો"],
  levelNone: ["No warning signs found, but that is not proof of safety", "कोई चेतावनी संकेत नहीं मिला, पर यह सुरक्षित होने का प्रमाण नहीं", "કોઈ ચેતવણી સંકેત મળ્યો નથી, પરંતુ તે સુરક્ષિત હોવાનો પુરાવો નથી"],
  doHigh: [
    "Do not click any link, call back, pay, or share an OTP, PIN, card number or password.|Delete the message and block the sender.|If you already clicked, paid or shared something, call 1930 right now and tell your bank to block the transaction.",
    "किसी लिंक पर क्लिक न करें, वापस कॉल न करें, भुगतान न करें, और OTP, PIN, कार्ड नंबर या पासवर्ड साझा न करें।|संदेश हटाएँ और भेजने वाले को ब्लॉक करें।|अगर आपने क्लिक किया, भुगतान किया या कुछ साझा किया है, तो तुरंत 1930 पर कॉल करें और अपने बैंक से लेन-देन रोकने को कहें।",
    "કોઈ લિંક પર ક્લિક ન કરો, પાછો કૉલ ન કરો, ચુકવણી ન કરો, અને OTP, PIN, કાર્ડ નંબર કે પાસવર્ડ શેર ન કરો.|સંદેશ ડિલીટ કરો અને મોકલનારને બ્લૉક કરો.|જો તમે ક્લિક કર્યું હોય, ચુકવણી કરી હોય કે કંઈ શેર કર્યું હોય, તો તરત 1930 પર કૉલ કરો અને બેંકને વ્યવહાર અટકાવવા કહો.",
  ],
  doMedium: [
    "Do not act on it yet. Do not click links or share codes.|Check using the official app or website that you type yourself, or the phone number printed on your card or bill.|If you are unsure, ask someone you trust or call 1930.",
    "अभी इस पर कार्रवाई न करें। लिंक पर क्लिक न करें और कोई कोड साझा न करें।|खुद टाइप किए आधिकारिक ऐप/वेबसाइट से, या अपने कार्ड/बिल पर छपे नंबर से जाँचें।|संदेह हो तो किसी भरोसेमंद व्यक्ति से पूछें या 1930 पर कॉल करें।",
    "હમણાં તેના પર કાર્યવાહી ન કરો. લિંક પર ક્લિક ન કરો અને કોઈ કોડ શેર ન કરો.|જાતે ટાઇપ કરેલી સત્તાવાર એપ/વેબસાઇટથી, અથવા કાર્ડ/બિલ પર છાપેલા નંબરથી ચકાસો.|શંકા હોય તો કોઈ ભરોસાપાત્ર વ્યક્તિને પૂછો અથવા 1930 પર કૉલ કરો.",
  ],
  doLow: [
    "Be careful before clicking or replying.|Confirm with the sender through a channel you already trust.",
    "क्लिक या जवाब देने से पहले सावधान रहें।|भेजने वाले से किसी ऐसे माध्यम से पुष्टि करें जिस पर आप पहले से भरोसा करते हैं।",
    "ક્લિક કરતાં કે જવાબ આપતાં પહેલાં સાવધાન રહો.|મોકલનાર સાથે તમે પહેલેથી ભરોસો કરો છો તે માધ્યમથી પુષ્ટિ કરો.",
  ],
  doNone: [
    "Never share an OTP, PIN or password with anyone who contacts you.|If money or personal details are asked for, confirm through the official website or app that you type yourself.",
    "आपसे संपर्क करने वाले किसी भी व्यक्ति के साथ OTP, PIN या पासवर्ड साझा न करें।|यदि पैसे या निजी जानकारी माँगी जाए, तो खुद टाइप किए आधिकारिक वेबसाइट/ऐप से पुष्टि करें।",
    "તમારો સંપર્ક કરનાર કોઈની સાથે OTP, PIN કે પાસવર્ડ શેર ન કરો.|પૈસા કે અંગત વિગતો માગવામાં આવે તો જાતે ટાઇપ કરેલી સત્તાવાર વેબસાઇટ/એપથી ખાતરી કરો.",
  ],
  qrNote: ["A QR code was found. We read it but did not open it. Do not scan unknown QR codes to receive money.", "एक QR कोड मिला। हमने उसे पढ़ा पर खोला नहीं। पैसे पाने के लिए अनजान QR कोड कभी स्कैन न करें।", "એક QR કોડ મળ્યો. અમે તે વાંચ્યો પણ ખોલ્યો નથી. પૈસા મેળવવા માટે અજાણ્યો QR કોડ ક્યારેય સ્કૅન ન કરો."],
  reviewNote: ["The result is uncertain. Treat it with extra care.", "परिणाम अनिश्चित है। अतिरिक्त सावधानी रखें।", "પરિણામ અનિશ્ચિત છે. વધારાની કાળજી રાખો."],
  reportTitle: ["Report it", "रिपोर्ट करें", "ફરિયાદ કરો"],
  reportIntro: [
    "Reporting quickly helps recover money and stops others being cheated. We prepare a summary you can copy. You submit the report yourself.",
    "जल्दी रिपोर्ट करने से पैसे वापस मिलने की संभावना बढ़ती है और दूसरे ठगी से बचते हैं। हम एक सारांश तैयार करते हैं जिसे आप कॉपी कर सकते हैं। रिपोर्ट आप स्वयं दर्ज करते हैं।",
    "ઝડપથી ફરિયાદ કરવાથી પૈસા પાછા મળવાની શક્યતા વધે છે અને બીજા છેતરાતા અટકે છે. અમે એક સારાંશ તૈયાર કરીએ છીએ જે તમે કૉપી કરી શકો. ફરિયાદ તમે પોતે નોંધાવો છો.",
  ],
  lostMoney: ["Did you lose money?", "क्या आपने पैसे गँवाए?", "શું તમે પૈસા ગુમાવ્યા?"],
  amount: ["Amount lost (Rs), if any", "गँवाई गई राशि (रु.), यदि कोई हो", "ગુમાવેલી રકમ (રૂ.), જો હોય તો"],
  how: ["How did it reach you? (SMS, call, WhatsApp…)", "यह आप तक कैसे पहुँचा? (SMS, कॉल, WhatsApp…)", "તે તમારા સુધી કેવી રીતે પહોંચ્યું? (SMS, કૉલ, WhatsApp…)"],
  when: ["When (date and time)", "कब (तारीख और समय)", "ક્યારે (તારીખ અને સમય)"],
  copySummary: ["Copy report summary", "रिपोर्ट सारांश कॉपी करें", "ફરિયાદનો સારાંશ કૉપી કરો"],
  copied: ["Copied", "कॉपी हो गया", "કૉપી થઈ ગયું"],
  helpline: ["National Cyber Crime Helpline: call 1930", "राष्ट्रीय साइबर अपराध हेल्पलाइन: 1930 पर कॉल करें", "રાષ્ટ્રીય સાયબર ક્રાઇમ હેલ્પલાઇન: 1930 પર કૉલ કરો"],
  portal: ["Report online: cybercrime.gov.in", "ऑनलाइन रिपोर्ट करें: cybercrime.gov.in", "ઑનલાઇન ફરિયાદ કરો: cybercrime.gov.in"],
  bankTip: ["Also call your bank at once if money was taken. The first hours matter most.", "अगर पैसे गए हैं तो तुरंत अपने बैंक को भी कॉल करें। पहले कुछ घंटे सबसे महत्वपूर्ण हैं।", "જો પૈસા ગયા હોય તો તરત બેંકને પણ કૉલ કરો. પહેલા કેટલાક કલાક સૌથી મહત્વના છે."],
  sendReport: ["Send this report to the district office", "यह रिपोर्ट ज़िला कार्यालय को भेजें", "આ ફરિયાદ જિલ્લા કચેરીને મોકલો"],
  consent: [
    "I agree that this summary, and the contact details below if I give any, are stored and seen by the administrators of this system.",
    "मैं सहमत हूँ कि यह सारांश और नीचे दी गई संपर्क जानकारी (यदि दूँ) इस सिस्टम के प्रशासकों द्वारा संग्रहीत और देखी जाएगी।",
    "હું સંમત છું કે આ સારાંશ અને નીચે આપેલી સંપર્ક વિગતો (જો આપું તો) આ સિસ્ટમના એડમિનિસ્ટ્રેટરો દ્વારા સંગ્રહિત અને જોવામાં આવશે.",
  ],
  contact: ["Phone or email, optional (so someone can reach you)", "फ़ोन या ईमेल, वैकल्पिक (ताकि कोई आपसे संपर्क कर सके)", "ફોન કે ઇમેઇલ, વૈકલ્પિક (જેથી કોઈ તમારો સંપર્ક કરી શકે)"],
  details: ["What happened, in your words", "क्या हुआ, अपने शब्दों में", "શું થયું, તમારા શબ્દોમાં"],
  reportSent: ["Report received. Your reference number is", "रिपोर्ट मिल गई। आपका संदर्भ नंबर है", "ફરિયાદ મળી ગઈ. તમારો સંદર્ભ નંબર છે"],
  notPolice: [
    "This is NOT a police complaint. Please also call 1930 or report at cybercrime.gov.in.",
    "यह पुलिस शिकायत नहीं है। कृपया 1930 पर कॉल करें या cybercrime.gov.in पर भी रिपोर्ट करें।",
    "આ પોલીસ ફરિયાદ નથી. કૃપા કરીને 1930 પર કૉલ કરો અથવા cybercrime.gov.in પર પણ ફરિયાદ કરો.",
  ],
  sendFailed: ["Could not send the report. Copy the summary and call 1930 instead.", "रिपोर्ट नहीं भेजी जा सकी। सारांश कॉपी करें और 1930 पर कॉल करें।", "ફરિયાદ મોકલી શકાઈ નહીં. સારાંશ કૉપી કરો અને 1930 પર કૉલ કરો."],
  sending: ["Sending…", "भेजा जा रहा है…", "મોકલાઈ રહ્યું છે…"],
  helpTitle: ["Ask a question", "प्रश्न पूछें", "પ્રશ્ન પૂછો"],
  helpHint: ["Answers come from a fixed list of common questions. Nothing you type is saved, and no AI model is used.", "उत्तर आम प्रश्नों की एक तय सूची से आते हैं। आप जो लिखते हैं वह सहेजा नहीं जाता, और कोई AI मॉडल उपयोग नहीं होता।", "જવાબ સામાન્ય પ્રશ્નોની નિશ્ચિત યાદીમાંથી આવે છે. તમે લખેલું કંઈ સાચવાતું નથી, અને કોઈ AI મૉડલ વપરાતું નથી."],
  helpPlaceholder: ["For example: I shared my OTP, what now?", "उदाहरण: मैंने OTP साझा कर दिया, अब क्या?", "ઉદાહરણ: મેં OTP શેર કર્યો, હવે શું?"],
  helpAsk: ["Ask", "पूछें", "પૂછો"],
  helpFailed: ["The help bot could not answer. Please call 1930 for urgent help.", "हेल्प बॉट उत्तर नहीं दे सका। तुरंत मदद के लिए 1930 पर कॉल करें।", "હેલ્પ બૉટ જવાબ આપી શક્યો નહીં. તાત્કાલિક મદદ માટે 1930 પર કૉલ કરો."],
  learn: ["Learn how to spot scams", "ठगी पहचानना सीखें", "છેતરપિંડી ઓળખતા શીખો"],
  check2: ["Check a message", "संदेश जाँचें", "સંદેશ તપાસો"],
  staff: ["Staff sign-in", "स्टाफ साइन-इन", "સ્ટાફ સાઇન-ઇન"],
  awarenessTitle: ["Spot the scam", "ठगी को पहचानें", "છેતરપિંડી ઓળખો"],
  awarenessSub: ["Common frauds in India, how to recognise them, and what to do.", "भारत में आम ठगियाँ, उन्हें कैसे पहचानें और क्या करें।", "ભારતમાં સામાન્ય છેતરપિંડી, તેને કેવી રીતે ઓળખવી અને શું કરવું."],
  signs: ["Warning signs", "चेतावनी के संकेत", "ચેતવણીના સંકેતો"],
  whatToDo: ["What to do", "क्या करें", "શું કરવું"],
  habitsTitle: ["Five habits that stop most fraud", "पाँच आदतें जो ज़्यादातर ठगी रोकती हैं", "પાંચ આદતો જે મોટાભાગની છેતરપિંડી અટકાવે છે"],
  habits: [
    "No bank, police, courier or government office asks for your OTP, PIN or CVV.|Real offers do not need you to pay first to receive money or a prize.|Do not click links in unexpected messages. Type the website yourself.|Urgency (\"today\", \"within 1 hour\") is a pressure tactic. Stop and verify.|A video or phone \"arrest\" or \"digital arrest\" does not exist in law. Hang up and call 1930.",
    "कोई बैंक, पुलिस, कूरियर या सरकारी दफ़्तर आपसे OTP, PIN या CVV नहीं माँगता।|असली ऑफ़र में पैसे या इनाम पाने के लिए पहले भुगतान नहीं करना पड़ता।|अनचाहे संदेशों के लिंक पर क्लिक न करें। वेबसाइट खुद टाइप करें।|जल्दबाज़ी (\"आज ही\", \"1 घंटे में\") दबाव की चाल है। रुकें और जाँचें।|फ़ोन या वीडियो पर \"गिरफ़्तारी\" या \"डिजिटल अरेस्ट\" कानून में नहीं होता। फ़ोन काटें और 1930 पर कॉल करें।",
    "કોઈ બેંક, પોલીસ, કુરિયર કે સરકારી કચેરી તમારો OTP, PIN કે CVV માગતી નથી.|સાચી ઓફરમાં પૈસા કે ઇનામ મેળવવા માટે પહેલાં ચુકવણી કરવી પડતી નથી.|અણધાર્યા સંદેશની લિંક પર ક્લિક ન કરો. વેબસાઇટ જાતે ટાઇપ કરો.|ઉતાવળ (\"આજે જ\", \"1 કલાકમાં\") દબાણની યુક્તિ છે. અટકો અને ચકાસો.|ફોન કે વીડિયો પર \"ધરપકડ\" અથવા \"ડિજિટલ અરેસ્ટ\" કાયદામાં નથી. ફોન કાપો અને 1930 પર કૉલ કરો.",
  ],
  pwTitle: ["Password check", "पासवर्ड जाँच", "પાસવર્ડ તપાસ"],
  pwNote: [
    "Runs only in your browser; nothing is sent anywhere. Even so, try a similar password, not your real one.",
    "यह केवल आपके ब्राउज़र में चलता है; कुछ भी कहीं नहीं भेजा जाता। फिर भी असली पासवर्ड की जगह मिलता-जुलता पासवर्ड आज़माएँ।",
    "આ ફક્ત તમારા બ્રાઉઝરમાં ચાલે છે; કંઈ ક્યાંય મોકલાતું નથી. છતાં સાચા પાસવર્ડને બદલે તેના જેવો પાસવર્ડ અજમાવો.",
  ],
  pwPlaceholder: ["Type a password to test", "जाँचने के लिए पासवर्ड लिखें", "તપાસવા માટે પાસવર્ડ લખો"],
  pwWeak: ["Weak", "कमज़ोर", "નબળો"],
  pwFair: ["Fair", "ठीक-ठाक", "સામાન્ય"],
  pwStrong: ["Strong", "मज़बूत", "મજબૂત"],
  pwTips: ["Use 12 or more characters; a few unrelated words work well.|Avoid names, birth dates, phone numbers and simple patterns like 123456.|Use a different password for every account, and turn on two-step verification.", "12 या अधिक अक्षर रखें; कुछ असंबंधित शब्द अच्छे रहते हैं।|नाम, जन्म तिथि, फ़ोन नंबर और 123456 जैसे सरल पैटर्न से बचें।|हर खाते का अलग पासवर्ड रखें और टू-स्टेप वेरिफ़िकेशन चालू करें।", "12 કે વધુ અક્ષરો રાખો; કેટલાક અસંબંધિત શબ્દો સારા રહે છે.|નામ, જન્મ તારીખ, ફોન નંબર અને 123456 જેવી સરળ પેટર્ન ટાળો.|દરેક ખાતા માટે અલગ પાસવર્ડ રાખો અને ટુ-સ્ટેપ વેરિફિકેશન ચાલુ કરો."],
  pwShort: ["Too short", "बहुत छोटा", "ખૂબ ટૂંકો"],
  pwCommon: ["This is one of the most common passwords", "यह सबसे आम पासवर्डों में से एक है", "આ સૌથી સામાન્ય પાસવર્ડોમાંનો એક છે"],
  pwRepeat: ["Repeated or sequential characters", "दोहराए गए या क्रमवार अक्षर", "પુનરાવર્તિત અથવા ક્રમિક અક્ષરો"],
} satisfies Record<string, Tri>;

export type UiKey = keyof typeof UI;
export const ui = (key: UiKey, lang: Lang): string => pick(UI[key], lang);
export const uiList = (key: UiKey, lang: Lang): string[] => ui(key, lang).split("|");

export interface ScamCard {
  id: string;
  /** Matches the intent labels the model predicts. */
  label: string;
  name: Tri;
  signs: Tri;
  action: Tri;
}

export const SCAM_CARDS: ScamCard[] = [
  { id: "otp", label: "OTP / Credential Theft", name: ["OTP or password theft", "OTP / पासवर्ड चोरी", "OTP / પાસવર્ડ ચોરી"],
    signs: ["Someone asks for an OTP, PIN, CVV or password, often saying it is to \"cancel\" or \"verify\" something.|The message is urgent and threatens blocking.", "कोई OTP, PIN, CVV या पासवर्ड माँगता है, अक्सर \"रद्द\" या \"सत्यापन\" के बहाने।|संदेश जल्दबाज़ी वाला है और ब्लॉक करने की धमकी देता है।", "કોઈ OTP, PIN, CVV કે પાસવર્ડ માગે છે, ઘણીવાર \"રદ\" કે \"ચકાસણી\" ના બહાને.|સંદેશ ઉતાવળવાળો છે અને બ્લૉકની ધમકી આપે છે."],
    action: ["Never share it. A bank never asks for it.|If you shared one, call your bank and 1930 immediately.", "इसे कभी साझा न करें। बैंक कभी नहीं माँगता।|अगर साझा कर दिया है तो तुरंत बैंक और 1930 को कॉल करें।", "તે ક્યારેય શેર ન કરો. બેંક ક્યારેય માગતી નથી.|જો શેર કર્યો હોય તો તરત બેંક અને 1930 ને કૉલ કરો."] },
  { id: "kyc", label: "Fake KYC", name: ["Fake KYC update", "फ़र्जी KYC अपडेट", "નકલી KYC અપડેટ"],
    signs: ["\"Your KYC has expired, update now or the account is blocked.\"|A link or number that is not your bank's official one.", "\"आपका KYC समाप्त हो गया, अभी अपडेट करें वरना खाता बंद\"।|ऐसा लिंक या नंबर जो आपके बैंक का आधिकारिक नहीं है।", "\"તમારું KYC સમાપ્ત થયું, હમણાં અપડેટ કરો નહીંતર ખાતું બંધ\".|એવી લિંક કે નંબર જે તમારી બેંકનો સત્તાવાર નથી."],
    action: ["Do not click. Visit your bank branch or its official app to check.|Report the sender.", "क्लिक न करें। अपनी बैंक शाखा या आधिकारिक ऐप पर जाकर जाँचें।|भेजने वाले की रिपोर्ट करें।", "ક્લિક ન કરો. તમારી બેંક શાખા કે સત્તાવાર એપ પર જઈને ચકાસો.|મોકલનારની ફરિયાદ કરો."] },
  { id: "freeze", label: "Bank Account Freeze", name: ["Account freeze threat", "खाता फ्रीज़ की धमकी", "ખાતું ફ્રીઝની ધમકી"],
    signs: ["\"Your account will be frozen today.\"|Asks you to call a number or click a link to avoid it.", "\"आपका खाता आज फ्रीज़ हो जाएगा\"।|इससे बचने के लिए नंबर पर कॉल या लिंक पर क्लिक करने को कहता है।", "\"તમારું ખાતું આજે ફ્રીઝ થશે\".|તેનાથી બચવા નંબર પર કૉલ કે લિંક પર ક્લિક કરવા કહે છે."],
    action: ["Contact the bank using the number on your card or passbook.|Do not call the number in the message.", "कार्ड या पासबुक पर छपे नंबर से बैंक से संपर्क करें।|संदेश में दिए नंबर पर कॉल न करें।", "કાર્ડ કે પાસબુક પરના નંબરથી બેંકનો સંપર્ક કરો.|સંદેશમાંના નંબર પર કૉલ ન કરો."] },
  { id: "upi", label: "UPI Fraud", name: ["UPI and refund fraud", "UPI / रिफ़ंड ठगी", "UPI / રિફંડ છેતરપિંડી"],
    signs: ["You are asked to scan a QR code or approve a \"collect request\" to RECEIVE money.|\"Refund\" that needs you to enter your UPI PIN.", "पैसे पाने के लिए QR स्कैन करने या \"कलेक्ट रिक्वेस्ट\" मंज़ूर करने को कहा जाता है।|\"रिफ़ंड\" जिसके लिए UPI PIN डालना पड़े।", "પૈસા મેળવવા QR સ્કૅન કરવા કે \"કલેક્ટ રિક્વેસ્ટ\" મંજૂર કરવા કહેવામાં આવે છે.|\"રિફંડ\" જેમાં UPI PIN નાખવો પડે."],
    action: ["Entering a PIN or scanning always SENDS money. Receiving never needs a PIN.|Decline unknown requests.", "PIN डालना या स्कैन करना हमेशा पैसे भेजता है। पैसे पाने के लिए PIN कभी नहीं लगता।|अनजान रिक्वेस्ट अस्वीकार करें।", "PIN નાખવો કે સ્કૅન કરવું હંમેશા પૈસા મોકલે છે. પૈસા મેળવવા PIN ક્યારેય જોઈતો નથી.|અજાણી રિક્વેસ્ટ નકારો."] },
  { id: "lottery", label: "Lottery / Prize", name: ["Lottery and prize", "लॉटरी / इनाम", "લૉટરી / ઇનામ"],
    signs: ["You \"won\" something you never entered.|You must pay a fee, tax or \"processing charge\" first.", "आपने बिना भाग लिए कुछ \"जीत\" लिया।|पहले शुल्क, टैक्स या \"प्रोसेसिंग चार्ज\" देना होगा।", "તમે ભાગ લીધા વિના કંઈક \"જીત્યા\".|પહેલાં ફી, ટૅક્સ કે \"પ્રોસેસિંગ ચાર્જ\" ભરવો પડશે."],
    action: ["Ignore and delete. Real prizes never ask for money first.", "अनदेखा करें और हटा दें। असली इनाम में पहले पैसे नहीं माँगे जाते।", "અવગણો અને ડિલીટ કરો. સાચા ઇનામમાં પહેલાં પૈસા માગતા નથી."] },
  { id: "courier", label: "Courier Scam", name: ["Courier and parcel scam", "कूरियर / पार्सल ठगी", "કુરિયર / પાર્સલ છેતરપિંડી"],
    signs: ["A parcel is \"held\" and needs a small fee or an address update link.|A caller says illegal items were found in your parcel.", "पार्सल \"रुका\" है और छोटी फ़ीस या पता अपडेट लिंक चाहिए।|कॉल करने वाला कहता है आपके पार्सल में अवैध सामान मिला।", "પાર્સલ \"રોકાયેલું\" છે અને નાની ફી કે સરનામું અપડેટ લિંક જોઈએ.|કૉલ કરનાર કહે છે તમારા પાર્સલમાં ગેરકાયદે સામાન મળ્યો."],
    action: ["Track the parcel only on the courier's official website or app.|Hang up on \"police\" callers and call 1930.", "पार्सल केवल कूरियर की आधिकारिक वेबसाइट/ऐप पर ट्रैक करें।|\"पुलिस\" बनकर कॉल करने वालों का फ़ोन काटें और 1930 पर कॉल करें।", "પાર્સલ ફક્ત કુરિયરની સત્તાવાર વેબસાઇટ/એપ પર ટ્રૅક કરો.|\"પોલીસ\" બનીને કૉલ કરનારનો ફોન કાપો અને 1930 પર કૉલ કરો."] },
  { id: "loan", label: "Loan Scam", name: ["Instant loan scam", "इंस्टेंट लोन ठगी", "ઇન્સ્ટન્ટ લોન છેતરપિંડી"],
    signs: ["Loan approved without checks, but you must pay a fee first.|An app that asks for access to your contacts and photos.", "बिना जाँच लोन मंज़ूर, पर पहले फ़ीस देनी होगी।|ऐसा ऐप जो आपके संपर्कों और फ़ोटो की अनुमति माँगता है।", "કોઈ તપાસ વિના લોન મંજૂર, પણ પહેલાં ફી ભરવી પડશે.|એવી એપ જે તમારા સંપર્કો અને ફોટોની પરવાનગી માગે છે."],
    action: ["Borrow only from banks and RBI-registered lenders.|Never install unknown loan apps.", "केवल बैंक और RBI-पंजीकृत ऋणदाताओं से लें।|अनजान लोन ऐप कभी इंस्टॉल न करें।", "ફક્ત બેંક અને RBI-નોંધાયેલા ધિરાણકર્તા પાસેથી લો.|અજાણી લોન એપ ક્યારેય ઇન્સ્ટૉલ ન કરો."] },
  { id: "job", label: "Telegram Job", name: ["Fake job and task scam", "फ़र्जी नौकरी / टास्क ठगी", "નકલી નોકરી / ટાસ્ક છેતરપિંડી"],
    signs: ["Easy online tasks, like liking videos, for high pay, arranged on Telegram or WhatsApp.|You pay a \"deposit\" to unlock earnings.", "वीडियो लाइक जैसे आसान ऑनलाइन काम के लिए ऊँची कमाई, Telegram/WhatsApp पर।|कमाई खोलने के लिए \"डिपॉज़िट\" देना पड़ता है।", "વીડિયો લાઇક જેવા સરળ ઑનલાઇન કામ માટે ઊંચી કમાણી, Telegram/WhatsApp પર.|કમાણી ખોલવા \"ડિપોઝિટ\" ભરવી પડે છે."],
    action: ["A real job never asks you to pay to start.|Stop and report the account.", "असली नौकरी शुरू करने के लिए पैसे नहीं माँगती।|रुकें और अकाउंट की रिपोर्ट करें।", "સાચી નોકરી શરૂ કરવા પૈસા માગતી નથી.|અટકો અને એકાઉન્ટની ફરિયાદ કરો."] },
  { id: "power", label: "Electricity Disconnection", name: ["Electricity disconnection", "बिजली कनेक्शन कटने की धमकी", "વીજ જોડાણ કાપવાની ધમકી"],
    signs: ["\"Power will be cut tonight unless you pay or update.\"|Asks you to call a personal number or install an app.", "\"आज रात बिजली कट जाएगी जब तक भुगतान/अपडेट न करें\"।|किसी निजी नंबर पर कॉल या ऐप इंस्टॉल करने को कहता है।", "\"આજે રાત્રે વીજળી કપાશે જો ચુકવણી/અપડેટ ન કરો\".|કોઈ અંગત નંબર પર કૉલ કે એપ ઇન્સ્ટૉલ કરવા કહે છે."],
    action: ["Check your bill on the electricity company's official site or office.|Do not install apps from messages.", "बिजली कंपनी की आधिकारिक साइट या दफ़्तर पर बिल जाँचें।|संदेशों से मिले ऐप इंस्टॉल न करें।", "વીજ કંપનીની સત્તાવાર સાઇટ કે કચેરી પર બિલ ચકાસો.|સંદેશમાંથી મળેલી એપ ઇન્સ્ટૉલ ન કરો."] },
  { id: "challan", label: "Traffic e-Challan", name: ["Fake e-Challan", "फ़र्जी ई-चालान", "નકલી ઈ-ચલણ"],
    signs: ["A traffic fine message with a payment link you did not expect.|A website that looks official but has an odd address.", "ट्रैफ़िक जुर्माने का संदेश, साथ में अनपेक्षित भुगतान लिंक।|आधिकारिक दिखने वाली पर अजीब पते वाली वेबसाइट।", "ટ્રાફિક દંડનો સંદેશ, સાથે અણધારી ચુકવણી લિંક.|સત્તાવાર લાગતી પણ વિચિત્ર સરનામાવાળી વેબસાઇટ."],
    action: ["Check challans only on the official parivahan.gov.in site that you type yourself.", "चालान केवल खुद टाइप की हुई आधिकारिक parivahan.gov.in साइट पर देखें।", "ચલણ ફક્ત જાતે ટાઇપ કરેલી સત્તાવાર parivahan.gov.in સાઇટ પર જુઓ."] },
  { id: "arrest", label: "Digital arrest", name: ["Digital arrest and fake police", "डिजिटल अरेस्ट / फ़र्जी पुलिस", "ડિજિટલ અરેસ્ટ / નકલી પોલીસ"],
    signs: ["A call or video call from \"police\", \"CBI\" or \"customs\" says you are under arrest and must stay on the line.|They demand money to \"clear\" your name.", "\"पुलिस\", \"CBI\" या \"कस्टम\" की कॉल/वीडियो कॉल कहती है कि आप गिरफ़्तार हैं और लाइन पर बने रहें।|नाम \"साफ़\" करने के लिए पैसे माँगते हैं।", "\"પોલીસ\", \"CBI\" કે \"કસ્ટમ\" નો કૉલ/વીડિયો કૉલ કહે છે કે તમે ધરપકડમાં છો અને લાઇન પર રહો.|નામ \"સાફ\" કરવા પૈસા માગે છે."],
    action: ["No agency arrests or collects money over a call. Hang up.|Call 1930 and tell someone you trust.", "कोई एजेंसी फ़ोन पर गिरफ़्तारी या पैसे नहीं वसूलती। फ़ोन काट दें।|1930 पर कॉल करें और किसी भरोसेमंद को बताएँ।", "કોઈ એજન્સી ફોન પર ધરપકડ કે પૈસા વસૂલતી નથી. ફોન કાપો.|1930 પર કૉલ કરો અને ભરોસાપાત્ર વ્યક્તિને જણાવો."] },
];

export const cardName = (card: ScamCard, lang: Lang) => pick(card.name, lang);
export const cardSigns = (card: ScamCard, lang: Lang) => pick(card.signs, lang).split("|");
export const cardAction = (card: ScamCard, lang: Lang) => pick(card.action, lang).split("|");
export const cardForLabel = (label: string | null) => SCAM_CARDS.find((c) => c.label === label) ?? null;

const COMMON = new Set(["password", "password1", "123456", "12345678", "123456789", "qwerty", "abc123", "111111", "iloveyou", "admin", "welcome", "india123", "letmein", "000000", "pass@123", "password@123"]);

/** Heuristic only: length and variety, minus obvious patterns. Never leaves the browser. */
export function passwordReview(password: string): { level: "weak" | "fair" | "strong"; problems: ("pwShort" | "pwCommon" | "pwRepeat")[] } {
  const problems: ("pwShort" | "pwCommon" | "pwRepeat")[] = [];
  if (password.length < 10) problems.push("pwShort");
  if (COMMON.has(password.toLowerCase())) problems.push("pwCommon");
  if (/(.)\1{2,}/.test(password) || /(0123|1234|2345|3456|4567|5678|6789|abcd|qwer)/i.test(password)) problems.push("pwRepeat");
  const classes = [/[a-z]/, /[A-Z]/, /\d/, /[^A-Za-z0-9]/].filter((r) => r.test(password)).length;
  let points = Math.min(password.length, 20) + classes * 3 - problems.length * 8;
  if (password.length >= 16) points += 6;
  return { level: points >= 26 && !problems.length ? "strong" : points >= 16 ? "fair" : "weak", problems };
}
