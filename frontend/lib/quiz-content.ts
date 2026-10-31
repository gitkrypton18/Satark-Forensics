/**
 * Practice messages for the awareness quiz, in English, Hindi and Gujarati.
 * Drafted, not professionally translated: have a native speaker review before real use.
 * Every message is invented for teaching; none is a real person's message.
 */
import type { Lang } from "@/lib/citizen-content";

type Tri = readonly [string, string, string];
export interface QuizItem {
  id: string;
  scam: boolean;
  message: Tri;
  why: Tri;
}

export const QUIZ: QuizItem[] = [
  {
    id: "kyc", scam: true,
    message: ["SBI ALERT: Your account will be blocked today. Update KYC now at http://sbi-kyc-verify.in/login", "SBI अलर्ट: आपका खाता आज ब्लॉक हो जाएगा। अभी KYC अपडेट करें http://sbi-kyc-verify.in/login", "SBI ચેતવણી: તમારું ખાતું આજે બ્લૉક થશે. હમણાં KYC અપડેટ કરો http://sbi-kyc-verify.in/login"],
    why: ["Urgent threat plus a link that is not the bank's real website. Banks do not update KYC through SMS links.", "जल्दबाज़ी की धमकी और ऐसा लिंक जो बैंक की असली वेबसाइट नहीं है। बैंक SMS लिंक से KYC अपडेट नहीं कराते।", "ઉતાવળની ધમકી અને બેંકની અસલી વેબસાઇટ ન હોય તેવી લિંક. બેંક SMS લિંકથી KYC અપડેટ કરાવતી નથી."],
  },
  {
    id: "otp", scam: false,
    message: ["482913 is your OTP for login to HDFC NetBanking. Do not share it with anyone.", "482913 आपका HDFC नेटबैंकिंग लॉगिन OTP है। इसे किसी से साझा न करें।", "482913 તમારો HDFC નેટબેંકિંગ લૉગિન OTP છે. કોઈને શેર ન કરો."],
    why: ["This kind of message is genuine only if you just tried to log in yourself. Never read the OTP out to anyone who calls or messages you.", "ऐसा संदेश तभी असली है जब आपने अभी खुद लॉगिन किया हो। कॉल या संदेश करने वाले को OTP कभी न बताएँ।", "આવો સંદેશ ત્યારે જ અસલી છે જ્યારે તમે જાતે લૉગિન કર્યું હોય. કૉલ કે સંદેશ કરનારને OTP ક્યારેય ન કહો."],
  },
  {
    id: "lottery", scam: true,
    message: ["Congratulations! You won Rs 25,00,000 in the KBC lucky draw. Send Rs 5,000 processing fee to claim your prize.", "बधाई हो! आपने KBC लकी ड्रॉ में 25,00,000 रुपये जीते हैं। इनाम पाने के लिए 5,000 रुपये प्रोसेसिंग फ़ीस भेजें।", "અભિનંદન! તમે KBC લકી ડ્રૉમાં 25,00,000 રૂપિયા જીત્યા છો. ઇનામ મેળવવા 5,000 રૂપિયા પ્રોસેસિંગ ફી મોકલો."],
    why: ["A prize you never entered for, and a fee to collect it. Real prizes never ask you to pay first.", "ऐसा इनाम जिसमें आपने भाग नहीं लिया, और उसे पाने की फ़ीस। असली इनाम में पहले भुगतान नहीं माँगा जाता।", "જેમાં તમે ભાગ લીધો નથી તેવું ઇનામ અને તે મેળવવાની ફી. અસલી ઇનામમાં પહેલા ચુકવણી માગાતી નથી."],
  },
  {
    id: "debit", scam: false,
    message: ["Rs 1,250.00 debited from A/c XX1234 on 12-Oct at AMAZON. If this was not you, call the number on the back of your bank card.", "12-Oct को A/c XX1234 से AMAZON पर 1,250.00 रुपये डेबिट हुए। यह आप नहीं थे तो अपने बैंक कार्ड के पीछे दिए नंबर पर कॉल करें।", "12-Oct ના રોજ A/c XX1234 માંથી AMAZON પર 1,250.00 રૂપિયા ડેબિટ થયા. આ તમે ન હો તો બેંક કાર્ડ પાછળના નંબર પર કૉલ કરો."],
    why: ["A plain transaction alert with no link, no demand and no pressure. If you do not recognise it, use the number on your card, not one in the message.", "बिना लिंक, माँग या दबाव वाला सामान्य लेन-देन अलर्ट। पहचान न आए तो संदेश का नहीं, अपने कार्ड का नंबर इस्तेमाल करें।", "લિંક, માગણી કે દબાણ વિનાનું સામાન્ય વ્યવહાર એલર્ટ. ન ઓળખાય તો સંદેશનો નહીં, તમારા કાર્ડનો નંબર વાપરો."],
  },
  {
    id: "courier", scam: true,
    message: ["Your parcel is held at customs. Pay Rs 49 delivery fee at http://courier-india-track.xyz or it will be returned.", "आपका पार्सल कस्टम में रुका है। 49 रुपये डिलीवरी फ़ीस http://courier-india-track.xyz पर भरें वरना वापस भेज दिया जाएगा।", "તમારું પાર્સલ કસ્ટમમાં અટક્યું છે. 49 રૂપિયા ડિલિવરી ફી http://courier-india-track.xyz પર ભરો નહીંતર પાછું જશે."],
    why: ["A small fee on an odd website (.xyz) is how card details get stolen. Track parcels only in the courier's own app.", "अजीब वेबसाइट (.xyz) पर छोटी फ़ीस से कार्ड की जानकारी चुराई जाती है। पार्सल केवल कूरियर के अपने ऐप में ट्रैक करें।", "વિચિત્ર વેબસાઇટ (.xyz) પર નાની ફીથી કાર્ડની માહિતી ચોરાય છે. પાર્સલ ફક્ત કુરિયરની પોતાની એપમાં ટ્રૅક કરો."],
  },
  {
    id: "job", scam: true,
    message: ["Work from home! Earn Rs 5,000 a day just by liking videos. Join our Telegram group now.", "घर से काम करें! वीडियो लाइक करके रोज़ 5,000 रुपये कमाएँ। अभी हमारे Telegram ग्रुप से जुड़ें।", "ઘરેથી કામ કરો! વીડિયો લાઇક કરીને રોજ 5,000 રૂપિયા કમાઓ. હમણાં અમારા Telegram ગ્રુપમાં જોડાઓ."],
    why: ["Easy money for simple tasks is a hook; later you are asked to deposit money to continue.", "आसान काम से आसान कमाई एक चारा है; बाद में आगे बढ़ने के लिए पैसे जमा करने को कहा जाता है।", "સરળ કામથી સરળ કમાણી એક લાલચ છે; પછી આગળ વધવા પૈસા જમા કરવા કહેવાય છે."],
  },
  {
    id: "power", scam: true,
    message: ["Dear customer, your electricity will be disconnected tonight at 9:30 PM as last month's bill is unpaid. Call 98XXXXXX10 immediately.", "प्रिय ग्राहक, पिछले महीने का बिल बकाया होने से आज रात 9:30 बजे आपकी बिजली काट दी जाएगी। तुरंत 98XXXXXX10 पर कॉल करें।", "પ્રિય ગ્રાહક, ગયા મહિનાનું બિલ બાકી હોવાથી આજે રાત્રે 9:30 વાગ્યે તમારી વીજળી કપાશે. તરત 98XXXXXX10 પર કૉલ કરો."],
    why: ["A deadline tonight and a personal mobile number. Utilities send notices well in advance and do not ask you to phone a private number.", "आज रात की समय-सीमा और निजी मोबाइल नंबर। बिजली कंपनियाँ पहले से नोटिस भेजती हैं और निजी नंबर पर कॉल करने को नहीं कहतीं।", "આજ રાતની સમયમર્યાદા અને ખાનગી મોબાઇલ નંબર. વીજ કંપનીઓ અગાઉથી નોટિસ મોકલે છે અને ખાનગી નંબર પર કૉલ કરવા કહેતી નથી."],
  },
  {
    id: "challan", scam: true,
    message: ["Traffic e-Challan of Rs 500 pending for your vehicle. Pay now: http://echallan-gov.in.pay-fine.top", "आपके वाहन का 500 रुपये का ई-चालान बाकी है। अभी भुगतान करें: http://echallan-gov.in.pay-fine.top", "તમારા વાહનનું 500 રૂપિયાનું ઈ-ચલણ બાકી છે. હમણાં ચુકવો: http://echallan-gov.in.pay-fine.top"],
    why: ["The real part of a web address is the end before the first slash: here it is pay-fine.top, not a government site.", "वेब पते का असली हिस्सा पहले स्लैश से पहले का अंत है: यहाँ pay-fine.top है, सरकारी साइट नहीं।", "વેબ સરનામાંનો અસલી ભાગ પહેલા સ્લૅશ પહેલાંનો અંત છે: અહીં pay-fine.top છે, સરકારી સાઇટ નહીં."],
  },
  {
    id: "family", scam: true,
    message: ["Hi mum, I lost my phone. This is my new number. Please send Rs 10,000 urgently, I will explain later.", "हाय मम्मी, मेरा फ़ोन खो गया। यह मेरा नया नंबर है। कृपया तुरंत 10,000 रुपये भेजो, बाद में बताऊँगा।", "હાય મમ્મી, મારો ફોન ખોવાઈ ગયો. આ મારો નવો નંબર છે. કૃપા કરીને તરત 10,000 રૂપિયા મોકલો, પછી સમજાવીશ."],
    why: ["A new number, an urgent money request and no way to explain. Call the person on their old number first.", "नया नंबर, पैसे की जल्दी माँग और कोई स्पष्टीकरण नहीं। पहले उस व्यक्ति को उसके पुराने नंबर पर कॉल करें।", "નવો નંબર, પૈસાની તાત્કાલિક માગ અને કોઈ ખુલાસો નહીં. પહેલા તે વ્યક્તિને જૂના નંબર પર કૉલ કરો."],
  },
  {
    id: "premium", scam: false,
    message: ["Reminder: your insurance premium of Rs 3,200 is due on 15 Nov. Pay through the insurer's official app or website.", "अनुस्मारक: आपके बीमा का 3,200 रुपये का प्रीमियम 15 नवंबर को देय है। बीमा कंपनी के आधिकारिक ऐप या वेबसाइट से भुगतान करें।", "સ્મૃતિપત્ર: તમારા વીમાનું 3,200 રૂપિયાનું પ્રીમિયમ 15 નવેમ્બરે બાકી છે. વીમા કંપનીની સત્તાવાર એપ કે વેબસાઇટથી ચુકવો."],
    why: ["No link, no threat and no unusual payment method. Even so, pay only through the app you installed or the website you type yourself.", "कोई लिंक, धमकी या असामान्य भुगतान तरीका नहीं। फिर भी भुगतान केवल अपने इंस्टॉल किए ऐप या खुद टाइप की वेबसाइट से करें।", "કોઈ લિંક, ધમકી કે અસામાન્ય ચુકવણી રીત નથી. છતાં ચુકવણી ફક્ત તમારી ઇન્સ્ટૉલ કરેલી એપ કે જાતે ટાઇપ કરેલી વેબસાઇટથી કરો."],
  },
];

export const quizMessage = (item: QuizItem, lang: Lang) => item.message[lang === "en" ? 0 : lang === "hi" ? 1 : 2];
export const quizWhy = (item: QuizItem, lang: Lang) => item.why[lang === "en" ? 0 : lang === "hi" ? 1 : 2];
