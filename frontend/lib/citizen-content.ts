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
  transcript: ["Phone call: type what the caller said", "फ़ोन कॉल: कॉल करने वाले ने जो कहा वह लिखें", "ફોન કૉલ: કૉલ કરનારે જે કહ્યું તે લખો"],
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
  // --- landing, report page, tracking, advisories, quiz, staff kit
  report: ["Report", "रिपोर्ट करें", "જાણ કરો"],
  heroTitle: ["Got a suspicious message, link or call?", "कोई संदिग्ध संदेश, लिंक या कॉल मिला?", "કોઈ શંકાસ્પદ સંદેશ, લિંક કે કૉલ આવ્યો?"],
  heroSub: ["Check it in seconds, learn the warning signs, and report it fast. No account needed.", "कुछ ही सेकंड में जाँचें, चेतावनी के संकेत सीखें और तुरंत रिपोर्ट करें। खाता ज़रूरी नहीं।", "થોડી સેકન્ડમાં તપાસો, ચેતવણીના સંકેતો શીખો અને ઝડપથી જાણ કરો. ખાતાની જરૂર નથી."],
  heroCheck: ["Check a message, link or file", "संदेश, लिंक या फ़ाइल जाँचें", "સંદેશ, લિંક કે ફાઇલ તપાસો"],
  heroCheckSub: ["Paste it or upload a screenshot. You get a plain answer and what to do next.", "इसे पेस्ट करें या स्क्रीनशॉट डालें। आपको सरल जवाब और अगला कदम मिलेगा।", "તેને પેસ્ટ કરો કે સ્ક્રીનશૉટ મૂકો. તમને સરળ જવાબ અને આગળનું પગલું મળશે."],
  heroLearn: ["Learn the warning signs", "चेतावनी के संकेत सीखें", "ચેતવણીના સંકેતો શીખો"],
  heroLearnSub: ["Common frauds, a quick quiz and a checklist for offices.", "आम ठगियाँ, एक छोटी प्रश्नोत्तरी और दफ़्तरों के लिए चेकलिस्ट।", "સામાન્ય છેતરપિંડી, ટૂંકી ક્વિઝ અને ઓફિસો માટે ચેકલિસ્ટ."],
  heroReport: ["Report an incident", "घटना की रिपोर्ट करें", "ઘટનાની જાણ કરો"],
  heroReportSub: ["Tell the district office what happened, and track your report.", "जिला कार्यालय को बताएँ क्या हुआ, और अपनी रिपोर्ट को ट्रैक करें।", "જિલ્લા કચેરીને જણાવો શું થયું, અને તમારી જાણને ટ્રૅક કરો."],
  heroNote: ["Results are research-grade guidance, not proof. If money is at risk, call 1930 now.", "परिणाम शोध-स्तर का मार्गदर्शन हैं, प्रमाण नहीं। पैसे का खतरा हो तो अभी 1930 पर कॉल करें।", "પરિણામ સંશોધન-સ્તરનું માર્ગદર્શન છે, પુરાવો નથી. પૈસાનું જોખમ હોય તો હમણાં 1930 પર કૉલ કરો."],
  reportPageTitle: ["Report a cyber fraud incident", "साइबर ठगी की रिपोर्ट करें", "સાયબર છેતરપિંડીની જાણ કરો"],
  reportPageIntro: ["Use this if you received a scam or lost money. You do not need to check a message first. Do not enter passwords, OTPs or card numbers.", "यदि आपको ठगी का संदेश मिला या पैसा गया तो इसका उपयोग करें। पहले संदेश जाँचना ज़रूरी नहीं। पासवर्ड, OTP या कार्ड नंबर न लिखें।", "જો તમને છેતરપિંડીનો સંદેશ મળ્યો કે પૈસા ગયા તો આનો ઉપયોગ કરો. પહેલા સંદેશ તપાસવો જરૂરી નથી. પાસવર્ડ, OTP કે કાર્ડ નંબર ન લખો."],
  whatHappened: ["What kind of fraud was it?", "किस तरह की ठगी थी?", "કેવા પ્રકારની છેતરપિંડી હતી?"],
  otherType: ["Other / not sure", "अन्य / पता नहीं", "અન્ય / ખબર નથી"],
  detailsNeeded: ["Please describe what happened (at least 10 characters).", "कृपया बताएँ क्या हुआ (कम से कम 10 अक्षर)।", "કૃપા કરીને જણાવો શું થયું (ઓછામાં ઓછા 10 અક્ષર)."],
  trackTitle: ["Track your report", "अपनी रिपोर्ट ट्रैक करें", "તમારી જાણ ટ્રૅક કરો"],
  trackIntro: ["Enter the reference you were given (it starts with SK-).", "आपको मिला संदर्भ नंबर लिखें (SK- से शुरू होता है)।", "તમને મળેલો સંદર્ભ નંબર લખો (SK- થી શરૂ થાય છે)."],
  trackButton: ["Check status", "स्थिति देखें", "સ્થિતિ જુઓ"],
  trackNotFound: ["No report found with that reference. Check the spelling.", "इस संदर्भ से कोई रिपोर्ट नहीं मिली। वर्तनी जाँचें।", "આ સંદર્ભથી કોઈ જાણ મળી નથી. જોડણી તપાસો."],
  trackFailed: ["Could not check the status now. Try again shortly.", "अभी स्थिति नहीं देख सके। थोड़ी देर बाद प्रयास करें।", "હમણાં સ્થિતિ જોઈ શકાઈ નહીં. થોડી વાર પછી પ્રયાસ કરો."],
  trackReceived: ["Received", "प्राप्त हुई", "મળી"],
  trackUpdated: ["Last update", "अंतिम अपडेट", "છેલ્લું અપડેટ"],
  status_new: ["Received. Waiting for an officer to look at it.", "प्राप्त हुई। अधिकारी के देखने की प्रतीक्षा है।", "મળી. અધિકારી જુએ તેની રાહ છે."],
  status_reviewing: ["An officer is reviewing it.", "अधिकारी इसकी समीक्षा कर रहे हैं।", "અધિકારી તેની સમીક્ષા કરી રહ્યા છે."],
  status_forwarded: ["Forwarded to the relevant authority.", "संबंधित प्राधिकरण को भेज दी गई।", "સંબંધિત સત્તામંડળને મોકલી દેવાઈ."],
  status_closed: ["Closed. If you still need help, call 1930.", "बंद। अब भी मदद चाहिए तो 1930 पर कॉल करें।", "બંધ. હજુ મદદ જોઈએ તો 1930 પર કૉલ કરો."],
  trackNote: ["This is the district office's own status, not a police case number. File on cybercrime.gov.in for an official complaint.", "यह जिला कार्यालय की अपनी स्थिति है, पुलिस केस नंबर नहीं। आधिकारिक शिकायत के लिए cybercrime.gov.in पर दर्ज करें।", "આ જિલ્લા કચેરીની પોતાની સ્થિતિ છે, પોલીસ કેસ નંબર નથી. સત્તાવાર ફરિયાદ માટે cybercrime.gov.in પર નોંધાવો."],
  advTitle: ["Alerts from the district office", "जिला कार्यालय की चेतावनियाँ", "જિલ્લા કચેરીની ચેતવણીઓ"],
  quizTitle: ["Spot the scam: quick quiz", "ठगी पहचानें: छोटी प्रश्नोत्तरी", "છેતરપિંડી ઓળખો: ટૂંકી ક્વિઝ"],
  quizIntro: ["10 messages. For each one, decide: scam or could be genuine. Nothing is stored.", "10 संदेश। हर एक के लिए तय करें: ठगी या असली हो सकता है। कुछ भी सहेजा नहीं जाता।", "10 સંદેશ. દરેક માટે નક્કી કરો: છેતરપિંડી કે અસલી હોઈ શકે. કંઈ સાચવાતું નથી."],
  quizStart: ["Start", "शुरू करें", "શરૂ કરો"],
  quizScam: ["Scam", "ठगी", "છેતરપિંડી"],
  quizGenuine: ["Could be genuine", "असली हो सकता है", "અસલી હોઈ શકે"],
  quizCorrect: ["Correct.", "सही।", "સાચું."],
  quizWrong: ["Not quite.", "सही नहीं।", "બરાબર નથી."],
  quizNext: ["Next", "अगला", "આગળ"],
  quizSeeScore: ["See my score", "मेरा स्कोर देखें", "મારો સ્કોર જુઓ"],
  quizScore: ["Your score", "आपका स्कोर", "તમારો સ્કોર"],
  quizAgain: ["Try again", "फिर प्रयास करें", "ફરી પ્રયાસ કરો"],
  quizNote: ["A real message can look like a scam and a scam can look real. When in doubt, do not click: use the official app or website you type yourself.", "असली संदेश ठगी जैसा और ठगी असली जैसी दिख सकती है। संदेह हो तो क्लिक न करें: खुद टाइप किए आधिकारिक ऐप या वेबसाइट का उपयोग करें।", "અસલી સંદેશ છેતરપિંડી જેવો અને છેતરપિંડી અસલી જેવી લાગી શકે. શંકા હોય તો ક્લિક ન કરો: જાતે ટાઇપ કરેલી સત્તાવાર એપ કે વેબસાઇટ વાપરો."],
  kitTitle: ["Checklist for offices and staff", "दफ़्तरों और कर्मचारियों के लिए चेकलिस्ट", "ઓફિસો અને કર્મચારીઓ માટે ચેકલિસ્ટ"],
  kitIntro: ["Print this page or share it with your team.", "इस पेज को प्रिंट करें या अपनी टीम से साझा करें।", "આ પેજ પ્રિન્ટ કરો કે તમારી ટીમ સાથે શેર કરો."],
  kitRules: ["Never share a password or OTP with anyone, including someone who says they are from IT, a bank or a senior officer.|Do not open unexpected attachments or links, even from a known name. Confirm by calling the person on a number you already have.|Government departments do not ask for payment or personal details by SMS, WhatsApp or phone call.|Check the sender address and the link before you click. Look-alike names such as gov-in or .xyz are warning signs.|Use a different strong password for each account and turn on two-step verification for official email.|Report a suspicious message to your IT or security contact at once, then delete it. Do not forward it to colleagues.|If you clicked or shared something, tell your IT contact and call 1930 immediately.", "किसी को भी पासवर्ड या OTP साझा न करें, चाहे वह खुद को IT, बैंक या वरिष्ठ अधिकारी बताए।|अनपेक्षित अटैचमेंट या लिंक न खोलें, जाने-पहचाने नाम से भी। अपने पास मौजूद नंबर पर कॉल करके पुष्टि करें।|सरकारी विभाग SMS, WhatsApp या फ़ोन पर भुगतान या निजी जानकारी नहीं माँगते।|क्लिक से पहले भेजने वाले का पता और लिंक जाँचें। gov-in या .xyz जैसे मिलते-जुलते नाम चेतावनी हैं।|हर खाते के लिए अलग मज़बूत पासवर्ड रखें और आधिकारिक ईमेल पर दो-चरणीय सत्यापन चालू करें।|संदिग्ध संदेश की सूचना तुरंत अपने IT या सुरक्षा संपर्क को दें, फिर उसे हटा दें। सहकर्मियों को फ़ॉरवर्ड न करें।|यदि आपने क्लिक किया या कुछ साझा किया, तो अपने IT संपर्क को बताएँ और तुरंत 1930 पर कॉल करें।", "કોઈને પણ પાસવર્ડ કે OTP શેર ન કરો, ભલે તે પોતાને IT, બેંક કે વરિષ્ઠ અધિકારી કહે.|અણધારી ફાઇલ કે લિંક ન ખોલો, જાણીતા નામથી પણ. તમારી પાસેના નંબર પર કૉલ કરીને ખાતરી કરો.|સરકારી વિભાગો SMS, WhatsApp કે ફોન પર ચુકવણી કે અંગત માહિતી માગતા નથી.|ક્લિક પહેલાં મોકલનારનું સરનામું અને લિંક તપાસો. gov-in કે .xyz જેવા મળતા નામ ચેતવણી છે.|દરેક ખાતા માટે અલગ મજબૂત પાસવર્ડ રાખો અને સત્તાવાર ઈમેલ પર બે-પગલાંની ચકાસણી ચાલુ કરો.|શંકાસ્પદ સંદેશની જાણ તરત તમારા IT કે સુરક્ષા સંપર્કને કરો, પછી ડિલીટ કરો. સહકર્મીઓને ફૉરવર્ડ ન કરો.|જો તમે ક્લિક કર્યું કે કંઈ શેર કર્યું, તો તમારા IT સંપર્કને જણાવો અને તરત 1930 પર કૉલ કરો."],
  kitPrint: ["Print", "प्रिंट करें", "પ્રિન્ટ કરો"],
  reporterLabel: ["I am reporting as (optional)", "मैं इस रूप में रिपोर्ट कर रहा/रही हूँ (वैकल्पिक)", "હું આ તરીકે જાણ કરું છું (વૈકલ્પિક)"],
  rep_none: ["Prefer not to say", "बताना नहीं चाहता/चाहती", "કહેવા માગતો/માગતી નથી"],
  rep_citizen: ["Citizen", "नागरिक", "નાગરિક"],
  rep_student: ["Student", "विद्यार्थी", "વિદ્યાર્થી"],
  rep_government_employee: ["Government employee", "सरकारी कर्मचारी", "સરકારી કર્મચારી"],
  rep_organisation: ["Organisation or office", "संस्था या कार्यालय", "સંસ્થા અથવા કચેરી"],
  rep_other: ["Other", "अन्य", "અન્ય"],
  privacyLink: ["Privacy", "गोपनीयता", "ગોપનીયતા"],
  privacyTitle: ["How Satark handles your information", "सतर्क आपकी जानकारी कैसे संभालता है", "સતર્ક તમારી માહિતી કેવી રીતે સંભાળે છે"],
  privacyPoints: ["Checking a message does not need an account. The text, link or file you check is analysed and not stored; uploaded files are deleted straight after the check.|The office counts how many checks and reports happen (type of content, risk level, scam type). These counts hold no message text, links, files or personal details.|A report is sent only when you press the send button and tick the consent box. It contains what you typed and, if you choose, your contact details. Only the district office staff who sign in can read it.|Reports are used to warn the public and to help with action. They are not a police complaint. Call 1930 or use cybercrime.gov.in for that.|Your reference number lets you see the status of your report. The status page shows only the status and dates.|The office decides how long reports are kept and deletes them after that period. Do not put passwords, OTPs or card numbers in a report.", "संदेश जाँचने के लिए खाता नहीं चाहिए। आप जो टेक्स्ट, लिंक या फ़ाइल जाँचते हैं उसका विश्लेषण होता है और उसे सहेजा नहीं जाता; अपलोड की गई फ़ाइल जाँच के तुरंत बाद हटा दी जाती है।|कार्यालय केवल गिनती रखता है कि कितनी जाँच और रिपोर्ट हुईं (सामग्री का प्रकार, जोखिम स्तर, ठगी का प्रकार)। इन गिनतियों में संदेश का टेक्स्ट, लिंक, फ़ाइल या निजी जानकारी नहीं होती।|रिपोर्ट तभी भेजी जाती है जब आप भेजें बटन दबाएँ और सहमति पर निशान लगाएँ। इसमें वही होता है जो आपने लिखा और, यदि आप चाहें, आपका संपर्क विवरण। इसे केवल साइन इन करने वाले जिला कार्यालय के कर्मचारी पढ़ सकते हैं।|रिपोर्ट का उपयोग जनता को चेतावनी देने और कार्रवाई में मदद के लिए होता है। यह पुलिस शिकायत नहीं है। उसके लिए 1930 पर कॉल करें या cybercrime.gov.in का उपयोग करें।|आपका संदर्भ नंबर आपकी रिपोर्ट की स्थिति देखने देता है। स्थिति पेज केवल स्थिति और तारीखें दिखाता है।|कार्यालय तय करता है कि रिपोर्ट कितने समय रखी जाएँ और उसके बाद उन्हें हटा देता है। रिपोर्ट में पासवर्ड, OTP या कार्ड नंबर न लिखें।", "સંદેશ તપાસવા માટે ખાતાની જરૂર નથી. તમે જે લખાણ, લિંક કે ફાઇલ તપાસો તેનું વિશ્લેષણ થાય છે અને તે સાચવાતું નથી; અપલોડ કરેલી ફાઇલ તપાસ પછી તરત કાઢી નખાય છે.|કચેરી ફક્ત ગણતરી રાખે છે કે કેટલી તપાસ અને જાણ થઈ (સામગ્રીનો પ્રકાર, જોખમ સ્તર, છેતરપિંડીનો પ્રકાર). આ ગણતરીમાં સંદેશનું લખાણ, લિંક, ફાઇલ કે અંગત માહિતી હોતી નથી.|જાણ ત્યારે જ મોકલાય છે જ્યારે તમે મોકલો બટન દબાવો અને સંમતિ પર ટિક કરો. તેમાં તમે લખેલું અને, જો તમે ઇચ્છો તો, તમારી સંપર્ક વિગતો હોય છે. તેને ફક્ત સાઇન ઇન કરનાર જિલ્લા કચેરીના કર્મચારીઓ વાંચી શકે છે.|જાણનો ઉપયોગ લોકોને ચેતવવા અને કાર્યવાહીમાં મદદ માટે થાય છે. તે પોલીસ ફરિયાદ નથી. તે માટે 1930 પર કૉલ કરો અથવા cybercrime.gov.in વાપરો.|તમારો સંદર્ભ નંબર તમને તમારી જાણની સ્થિતિ જોવા દે છે. સ્થિતિ પેજ ફક્ત સ્થિતિ અને તારીખો બતાવે છે.|કચેરી નક્કી કરે છે કે જાણ કેટલો સમય રાખવી અને તે પછી તેને કાઢી નાખે છે. જાણમાં પાસવર્ડ, OTP કે કાર્ડ નંબર ન લખો."],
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
