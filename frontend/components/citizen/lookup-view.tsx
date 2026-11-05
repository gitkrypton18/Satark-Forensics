"use client";

import { useEffect, useRef, useState } from "react";
import { Hash, Landmark, Loader2, Lock, Phone } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api, type PublicCheck, type RiskLevel } from "@/lib/api";
import { ui, uiList, type Lang, type UiKey } from "@/lib/citizen-content";
import { cn } from "@/lib/utils";
import { VerdictCard } from "@/components/citizen/verdict-card";

type Kind = "phone" | "sender" | "upi";
const LEVEL_KEYS: Record<RiskLevel, { head: UiKey; actions: UiKey }> = {
  high: { head: "levelHigh", actions: "doHigh" },
  medium: { head: "levelMedium", actions: "doMedium" },
  low: { head: "levelLow", actions: "doLow" },
  insufficient_evidence: { head: "levelNone", actions: "doNone" },
};

// Short labels for this page only. Hindi and Gujarati have not been reviewed by native speakers.
const L: Record<Lang, { title: string; sub: string; kinds: Record<Kind, string>; ph: Record<Kind, string>; claimLabel: string; claims: [string, string][]; go: string; shown: string }> = {
  en: {
    title: "Check a number or ID", sub: "Phone number, SMS sender ID or UPI ID. We look at its form and at what it claims to be. We do not know if others reported it.",
    kinds: { phone: "Phone number", sender: "SMS sender", upi: "UPI ID" }, ph: { phone: "+91 98765 43210", sender: "VK-HDFCBK-S", upi: "name@bank" },
    claimLabel: "What does the sender say they are?", go: "Check", shown: "Checked",
    claims: [["none", "Nothing in particular"], ["bank", "My bank"], ["police_or_government", "Police, CBI, customs or a government office"], ["courier", "A courier or delivery company"], ["prize_or_job", "A prize, job or investment offer"], ["family_or_friend", "A relative or friend on a new number"]],
  },
  hi: {
    title: "नंबर या आईडी जांचें", sub: "फोन नंबर, SMS भेजने वाले की आईडी या UPI आईडी। हम उसके रूप और वह खुद को क्या बताता है, इसे देखते हैं। हमें नहीं पता कि दूसरों ने इसकी शिकायत की है या नहीं।",
    kinds: { phone: "फोन नंबर", sender: "SMS भेजने वाला", upi: "UPI आईडी" }, ph: { phone: "+91 98765 43210", sender: "VK-HDFCBK-S", upi: "name@bank" },
    claimLabel: "भेजने वाला खुद को क्या बताता है?", go: "जांचें", shown: "जांचा गया",
    claims: [["none", "कुछ खास नहीं"], ["bank", "मेरा बैंक"], ["police_or_government", "पुलिस, CBI, कस्टम या सरकारी कार्यालय"], ["courier", "कूरियर या डिलीवरी कंपनी"], ["prize_or_job", "इनाम, नौकरी या निवेश का प्रस्ताव"], ["family_or_friend", "नए नंबर पर कोई रिश्तेदार या दोस्त"]],
  },
  gu: {
    title: "નંબર કે ID તપાસો", sub: "ફોન નંબર, SMS મોકલનારની ID કે UPI ID. અમે તેનું સ્વરૂપ અને તે પોતાને શું ગણાવે છે તે જોઈએ છીએ. બીજાઓએ ફરિયાદ કરી છે કે નહીં તે અમને ખબર નથી.",
    kinds: { phone: "ફોન નંબર", sender: "SMS મોકલનાર", upi: "UPI ID" }, ph: { phone: "+91 98765 43210", sender: "VK-HDFCBK-S", upi: "name@bank" },
    claimLabel: "મોકલનાર પોતાને શું કહે છે?", go: "તપાસો", shown: "તપાસ્યું",
    claims: [["none", "કંઈ ખાસ નહીં"], ["bank", "મારી બેંક"], ["police_or_government", "પોલીસ, CBI, કસ્ટમ કે સરકારી કચેરી"], ["courier", "કુરિયર કે ડિલિવરી કંપની"], ["prize_or_job", "ઇનામ, નોકરી કે રોકાણની ઓફર"], ["family_or_friend", "નવા નંબર પર સગા કે મિત્ર"]],
  },
};

export function LookupView({ lang }: { lang: Lang }) {
  const t = L[lang];
  const [kind, setKind] = useState<Kind>("phone");
  const [value, setValue] = useState("");
  const [claim, setClaim] = useState("none");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<(PublicCheck & { shown_as: string }) | null>(null);

  const run = async () => {
    if (!value.trim() || busy) return;
    setBusy(true);
    setResult(null);
    try {
      setResult(await api.publicLookup(kind, value.trim(), claim));
    } catch {
      toast.error(ui("failed", lang));
    } finally {
      setBusy(false);
    }
  };

  const resultRef = useRef<HTMLDivElement | null>(null);
  useEffect(() => { if (result) resultRef.current?.scrollIntoView({ behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" }); }, [result]);
  return (
    <>
      <div>
        <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">{t.title}</h1>
        <p className="mt-2 max-w-2xl text-sm leading-relaxed text-muted-foreground sm:text-base">{t.sub}</p>
      </div>
      <form onSubmit={(e) => { e.preventDefault(); void run(); }} className="space-y-4 rounded-2xl border border-white/10 bg-card/80 p-4 shadow-xl shadow-black/20 backdrop-blur sm:p-6">
        <div className="flex flex-wrap gap-2" role="group" aria-label="What to check">
          {(Object.keys(t.kinds) as Kind[]).map((k) => {
            const Icon = { phone: Phone, sender: Landmark, upi: Hash }[k];
            return (
              <button key={k} type="button" aria-pressed={kind === k} onClick={() => setKind(k)}
                className={cn("inline-flex min-h-11 items-center gap-2 rounded-full border px-4 text-sm font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary",
                  kind === k ? "border-primary/60 bg-primary/15 text-primary" : "border-white/10 bg-secondary/50 text-muted-foreground hover:text-foreground")}>
                <Icon className="size-4" aria-hidden="true" />{t.kinds[k]}
              </button>
            );
          })}
        </div>
        <label className="block space-y-1.5">
          <span className="sr-only">{t.kinds[kind]}</span>
          <input className="min-h-12 w-full rounded-xl border border-white/10 bg-background/70 px-4 text-base placeholder:text-muted-foreground/70 focus-visible:border-primary/60 focus-visible:outline-2 focus-visible:outline-primary"
            value={value} maxLength={80} placeholder={t.ph[kind]} inputMode={kind === "phone" ? "tel" : "text"} autoComplete="off" onChange={(e) => setValue(e.target.value)} />
        </label>
        <label className="block space-y-1.5">
          <span className="text-sm text-muted-foreground">{t.claimLabel}</span>
          <select className="min-h-12 w-full rounded-xl border border-white/10 bg-background/70 px-3 text-base focus-visible:border-primary/60 focus-visible:outline-2 focus-visible:outline-primary" value={claim} onChange={(e) => setClaim(e.target.value)}>
            {t.claims.map(([v, label]) => <option key={v} value={v}>{label}</option>)}
          </select>
        </label>
        <div className="flex flex-col-reverse gap-3 sm:flex-row sm:items-center sm:justify-between">
          <p className="flex items-center gap-2 text-xs text-muted-foreground"><Lock className="size-3.5 shrink-0" aria-hidden="true" />{ui("notSaved", lang)}</p>
          <Button type="submit" size="lg" disabled={!value.trim() || busy} className="min-h-12 w-full text-base font-semibold sm:w-auto sm:min-w-44">
            {busy ? <><Loader2 className="mr-2 size-5 animate-spin motion-reduce:animate-none" />{ui("checking", lang)}</> : t.go}
          </Button>
        </div>
      </form>

      <div ref={resultRef} className="scroll-mt-24 space-y-5">
        {result && (
          <>
            <VerdictCard
              level={result.level} headline={ui(LEVEL_KEYS[result.level].head, lang)} reason={result.level === "insufficient_evidence" ? null : result.reasons[0]}
              action={result.recommended_action} meterLabel="" note={`${t.shown}: ${result.shown_as}`}
            />
            <Card className="border-primary/30 bg-card/80">
              <CardHeader><CardTitle className="text-base">{ui("doTitle", lang)}</CardTitle></CardHeader>
              <CardContent>
                <ul className="list-disc space-y-2 pl-5 text-sm leading-relaxed">{uiList(LEVEL_KEYS[result.level].actions, lang).map((line) => <li key={line}>{line}</li>)}</ul>
                <p className="mt-3 text-xs text-muted-foreground">{ui("cannotConfirmSafe", lang)}</p>
              </CardContent>
            </Card>
            <Card className="bg-card/80">
              <CardHeader><CardTitle className="text-base">{ui("whyTitle", lang)} (English)</CardTitle></CardHeader>
              <CardContent><ul className="list-disc space-y-1 pl-5 text-sm">{result.reasons.map((r) => <li key={r}>{r}</li>)}</ul></CardContent>
            </Card>
          </>
        )}
      </div>
    </>
  );
}
