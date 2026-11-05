"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { ArrowRight, BookOpen, ClipboardList, EyeOff, Globe, Languages, ScanSearch, ShieldCheck, Smartphone, UserSearch, Zap } from "lucide-react";
import { Advisories } from "@/components/citizen/advisories";
import { CitizenShell } from "@/components/citizen/shell";
import { Button } from "@/components/ui/button";
import { ui, type Lang } from "@/lib/citizen-content";
import { savePrefill } from "@/lib/prefill";

type T3 = readonly [string, string, string];
const L: Record<string, T3> = {
  eyebrow: ["Free · No sign-in · Hindi, Gujarati, English", "मुफ़्त · साइन-इन नहीं · हिन्दी, गुजराती, अंग्रेज़ी", "મફત · સાઇન-ઇન નહીં · હિન્દી, ગુજરાતી, અંગ્રેજી"],
  quickLabel: ["Got a message or link you are unsure about? Paste it here.", "कोई संदेश या लिंक संदिग्ध लगे? यहाँ चिपकाएँ।", "કોઈ સંદેશ કે લિંક શંકાસ્પદ લાગે? અહીં પેસ્ટ કરો."],
  quickGo: ["Check it now", "अभी जाँचें", "હમણાં તપાસો"],
  quickPlaceholder: ["Paste the message or link", "संदेश या लिंक चिपकाएँ", "સંદેશ કે લિંક પેસ્ટ કરો"],
  numbers: ["Check a number", "नंबर जाँचें", "નંબર તપાસો"],
  numbersSub: ["Phone number, SMS sender or UPI ID", "फ़ोन नंबर, SMS भेजने वाला या UPI आईडी", "ફોન નંબર, SMS મોકલનાર કે UPI ID"],
  howTitle: ["How it protects you", "यह आपकी सुरक्षा कैसे करता है", "તે તમારું રક્ષણ કેવી રીતે કરે છે"],
  how1: ["Paste or share", "चिपकाएँ या साझा करें", "પેસ્ટ કરો કે શેર કરો"],
  how1d: ["A message, link, email, screenshot or call text. Nothing is opened for you.", "संदेश, लिंक, ईमेल, स्क्रीनशॉट या कॉल का टेक्स्ट। आपके लिए कुछ भी खोला नहीं जाता।", "સંદેશ, લિંક, ઇમેઇલ, સ્ક્રીનશોટ કે કૉલનું લખાણ. તમારા માટે કંઈ ખોલાતું નથી."],
  how2: ["We look for scam signals", "हम धोखाधड़ी के संकेत खोजते हैं", "અમે છેતરપિંડીના સંકેતો શોધીએ છીએ"],
  how2d: ["Requests for OTPs, fake bank and government links, look-alike domains, threats and urgency.", "OTP की मांग, नकली बैंक और सरकारी लिंक, मिलते-जुलते डोमेन, धमकी और जल्दबाज़ी।", "OTP માંગણી, નકલી બેંક અને સરકારી લિંક, મળતા ડોમેન, ધમકી અને ઉતાવળ."],
  how3: ["You get a clear answer", "आपको साफ़ जवाब मिलता है", "તમને સ્પષ્ટ જવાબ મળે છે"],
  how3d: ["The main reason first, what we checked, and what to do now, including how to report.", "सबसे बड़ा कारण पहले, हमने क्या जाँचा, और अब क्या करें, रिपोर्ट कैसे करें।", "મુખ્ય કારણ પહેલા, અમે શું તપાસ્યું અને હવે શું કરવું, રિપોર્ટ કેવી રીતે કરવો."],
  followTitle: ["Protection that follows you", "सुरक्षा जो आपके साथ चलती है", "રક્ષણ જે તમારી સાથે ચાલે છે"],
  android: ["Satark Shield for Android", "एंड्रॉइड के लिए Satark Shield", "એન્ડ્રોઇડ માટે Satark Shield"],
  androidD: ["Warns you when a message in Gmail or an SMS app looks like a scam. Check anything from the Share menu.", "Gmail या SMS ऐप में संदेश धोखाधड़ी जैसा लगे तो चेतावनी देता है। शेयर मेनू से कुछ भी जाँचें।", "Gmail કે SMS એપમાં સંદેશ છેતરપિંડી જેવો લાગે તો ચેતવણી આપે છે. શેર મેનુથી કંઈ પણ તપાસો."],
  chrome: ["Browser extension", "ब्राउज़र एक्सटेंशन", "બ્રાઉઝર એક્સટેન્શન"],
  chromeD: ["Check the page you are on, a link or selected text in Chrome and Edge, including links in Gmail.", "Chrome और Edge में अपना पेज, लिंक या चुना हुआ टेक्स्ट जाँचें, Gmail के लिंक सहित।", "Chrome અને Edge માં તમારું પેજ, લિંક કે પસંદ કરેલું લખાણ તપાસો, Gmail ની લિંક સહિત."],
  followNote: ["Not yet in app stores: installed from the project files today.", "अभी ऐप स्टोर में नहीं: आज प्रोजेक्ट फ़ाइलों से इंस्टॉल होता है।", "હજી એપ સ્ટોરમાં નથી: આજે પ્રોજેક્ટ ફાઇલોથી ઇન્સ્ટોલ થાય છે."],
  t1: ["Your text is not saved with your name", "आपका पाठ आपके नाम के साथ सहेजा नहीं जाता", "તમારું લખાણ તમારા નામ સાથે સાચવાતું નથી"],
  t2: ["Results usually in a few seconds", "नतीजे आम तौर पर कुछ सेकंड में", "પરિણામ સામાન્ય રીતે થોડી સેકન્ડમાં"],
  t3: ["Never says “safe”", "कभी “सुरक्षित” नहीं कहता", "ક્યારેય “સુરક્ષિત” કહેતું નથી"],
};
const t = (key: keyof typeof L, lang: Lang) => L[key][{ en: 0, hi: 1, gu: 2 }[lang]];

function QuickCheck({ lang }: { lang: Lang }) {
  const router = useRouter();
  const [text, setText] = useState("");
  const go = () => {
    if (!text.trim()) { router.push("/check"); return; }
    savePrefill(text);   // in this tab's session storage, never in the address
    router.push("/check");
  };
  return (
    <form onSubmit={(e) => { e.preventDefault(); go(); }} className="rounded-2xl border border-white/10 bg-card/80 p-4 shadow-xl shadow-black/30 backdrop-blur sm:p-5">
      <label htmlFor="quick-text" className="mb-2 block text-sm font-medium">{t("quickLabel", lang)}</label>
      <textarea
        id="quick-text" rows={3} value={text} onChange={(e) => setText(e.target.value)} placeholder={t("quickPlaceholder", lang)}
        className="min-h-24 w-full resize-y rounded-xl border border-white/10 bg-background/70 p-3.5 text-base placeholder:text-muted-foreground/70 focus-visible:border-primary/60 focus-visible:outline-2 focus-visible:outline-primary"
      />
      <Button type="submit" size="lg" className="mt-3 min-h-12 w-full text-base font-semibold sm:w-auto">{t("quickGo", lang)}<ArrowRight className="ml-2 size-5" aria-hidden="true" /></Button>
    </form>
  );
}

/** The first screen is for the public: check at once, then learn and report. Staff sign in from the lock in the header. */
export default function LandingPage() {
  return (
    <CitizenShell active="home">
      {(lang) => (
        <>
          <Advisories lang={lang} />

          <section className="grid items-center gap-8 pt-2 lg:grid-cols-[1.1fr_1fr] lg:gap-12 lg:pt-8">
            <div className="space-y-5">
              <p className="inline-flex items-center gap-2 rounded-full border border-primary/30 bg-primary/10 px-3.5 py-1.5 text-xs font-medium text-primary">
                <ShieldCheck className="size-3.5" aria-hidden="true" />{t("eyebrow", lang)}
              </p>
              <h1 className="text-4xl font-bold leading-[1.1] tracking-tight sm:text-5xl">
                <span className="bg-gradient-to-r from-primary to-[oklch(0.86_0.15_186)] bg-clip-text text-transparent">{ui("heroTitle", lang)}</span>
              </h1>
              <p className="max-w-xl text-base leading-relaxed text-muted-foreground sm:text-lg">{ui("heroSub", lang)}</p>
              <ul className="flex flex-wrap gap-x-5 gap-y-2 text-sm text-foreground/80">
                {([[EyeOff, "t1"], [Zap, "t2"], [Languages, "t3"]] as const).map(([Icon, key]) => (
                  <li key={key} className="flex items-center gap-2"><Icon className="size-4 text-primary" aria-hidden="true" />{t(key as keyof typeof L, lang)}</li>
                ))}
              </ul>
            </div>
            <QuickCheck lang={lang} />
          </section>

          <section aria-label="Start here" className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {([
              { href: "/check", icon: ScanSearch, title: ui("heroCheck", lang), sub: ui("heroCheckSub", lang) },
              { href: "/lookup", icon: UserSearch, title: t("numbers", lang), sub: t("numbersSub", lang) },
              { href: "/awareness", icon: BookOpen, title: ui("heroLearn", lang), sub: ui("heroLearnSub", lang) },
              { href: "/report", icon: ClipboardList, title: ui("heroReport", lang), sub: ui("heroReportSub", lang) },
            ]).map(({ href, icon: Icon, title, sub }) => (
              <Link key={href} href={href} className="group flex flex-col gap-2.5 rounded-2xl border border-white/10 bg-card/70 p-5 transition-all hover:-translate-y-0.5 hover:border-primary/50 hover:bg-card focus-visible:outline-2 focus-visible:outline-primary motion-reduce:transition-none motion-reduce:hover:translate-y-0">
                <span className="grid size-11 place-items-center rounded-xl bg-primary/10 text-primary transition-colors group-hover:bg-primary/20"><Icon className="size-6" aria-hidden="true" /></span>
                <span className="text-base font-semibold">{title}</span>
                <span className="text-sm leading-relaxed text-muted-foreground">{sub}</span>
              </Link>
            ))}
          </section>

          <section aria-labelledby="how" className="space-y-4 pt-4">
            <h2 id="how" className="text-2xl font-bold tracking-tight">{t("howTitle", lang)}</h2>
            <ol className="grid gap-3 md:grid-cols-3">
              {([["how1", "how1d"], ["how2", "how2d"], ["how3", "how3d"]] as const).map(([h, d], i) => (
                <li key={h} className="relative rounded-2xl border border-white/10 bg-card/60 p-5">
                  <span className="mb-3 grid size-8 place-items-center rounded-full bg-primary text-sm font-bold text-primary-foreground" aria-hidden="true">{i + 1}</span>
                  <h3 className="font-semibold">{t(h, lang)}</h3>
                  <p className="mt-1 text-sm leading-relaxed text-muted-foreground">{t(d, lang)}</p>
                </li>
              ))}
            </ol>
          </section>

          <section aria-labelledby="follow" className="space-y-4 pt-4">
            <h2 id="follow" className="text-2xl font-bold tracking-tight">{t("followTitle", lang)}</h2>
            <div className="grid gap-3 md:grid-cols-2">
              {([[Smartphone, "android", "androidD"], [Globe, "chrome", "chromeD"]] as const).map(([Icon, h, d]) => (
                <div key={h} className="flex gap-4 rounded-2xl border border-white/10 bg-gradient-to-br from-card to-card/40 p-5">
                  <span className="grid size-12 shrink-0 place-items-center rounded-xl bg-primary/10 text-primary"><Icon className="size-6" aria-hidden="true" /></span>
                  <div><h3 className="font-semibold">{t(h, lang)}</h3><p className="mt-1 text-sm leading-relaxed text-muted-foreground">{t(d, lang)}</p></div>
                </div>
              ))}
            </div>
            <p className="text-xs text-muted-foreground">{t("followNote", lang)}</p>
          </section>

          <p className="pt-2 text-sm text-muted-foreground">{ui("heroNote", lang)}</p>
        </>
      )}
    </CitizenShell>
  );
}
