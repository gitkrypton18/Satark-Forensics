"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { CheckCircle2, ExternalLink, FileUp, Link2, Loader2, Lock, Mail, MessageSquareText, Phone, PhoneCall } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { CopyButton } from "@/components/ui/copy-button";
import { ACCEPTED_FILES, api, type PublicCheck, type RiskLevel, type TextKind } from "@/lib/api";
import { HelpBot } from "@/components/citizen/help-bot";
import { ChecksList, VerdictCard } from "@/components/citizen/verdict-card";
import { cardAction, cardForLabel, cardName, cardSigns, ui, uiList, type Lang, type UiKey } from "@/lib/citizen-content";
import { cn } from "@/lib/utils";

const TYPES: { id: TextKind; icon: React.ElementType }[] = [
  { id: "message", icon: MessageSquareText },
  { id: "url", icon: Link2 },
  { id: "email", icon: Mail },
  { id: "transcript", icon: PhoneCall },
];
const LEVEL_KEYS: Record<RiskLevel, { head: UiKey; actions: UiKey }> = {
  high: { head: "levelHigh", actions: "doHigh" },
  medium: { head: "levelMedium", actions: "doMedium" },
  low: { head: "levelLow", actions: "doLow" },
  insufficient_evidence: { head: "levelNone", actions: "doNone" },
};
const METER = { en: "Strength of the warning signs (not a probability)", hi: "चेतावनी संकेतों की मज़बूती (संभावना नहीं)", gu: "ચેતવણી સંકેતોની મજબૂતી (સંભાવના નથી)" } as const;
const CHECKED = { en: "What we checked", hi: "हमने क्या जाँचा", gu: "અમે શું તપાસ્યું" } as const;
const DROP = { en: "Drop a screenshot, PDF, email or recording here, or tap to choose", hi: "यहाँ स्क्रीनशॉट, PDF, ईमेल या रिकॉर्डिंग छोड़ें, या चुनने के लिए दबाएँ", gu: "અહીં સ્ક્રીનશોટ, PDF, ઇમેઇલ કે રેકોર્ડિંગ મૂકો, અથવા પસંદ કરવા દબાવો" } as const;
const CHIP: Record<string, readonly [string, string, string]> = {
  message: ["Message", "संदेश", "સંદેશ"],
  url: ["Link", "लिंक", "લિંક"],
  email: ["Email", "ईमेल", "ઇમેઇલ"],
  transcript: ["Call", "कॉल", "કૉલ"],
  file: ["Screenshot or file", "स्क्रीनशॉट या फ़ाइल", "સ્ક્રીનશોટ અથવા ફાઇલ"],
};
const chipLabel = (id: string, lang: Lang) => CHIP[id][{ en: 0, hi: 1, gu: 2 }[lang]];
const MAX_SHOWN = 20000;

export function CheckView({ lang, initialText = "" }: { lang: Lang; initialText?: string }) {
  const [mode, setMode] = useState<"text" | "file">("text");
  const [kind, setKind] = useState<TextKind>(() => (/^(https?:\/\/|www\.)\S+$/i.test(initialText.trim()) ? "url" : "message"));
  const [text, setText] = useState(initialText);
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [result, setResult] = useState<PublicCheck | null>(null);
  const [error, setError] = useState<string | null>(null);
  const controller = useRef<AbortController | null>(null);
  const resultRef = useRef<HTMLDivElement | null>(null);
  useEffect(() => () => controller.current?.abort(), []);
  useEffect(() => { if (result) resultRef.current?.scrollIntoView({ behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" }); }, [result]);

  const ready = mode === "text" ? text.trim().length > 0 : file !== null;

  const run = async () => {
    if (!ready || busy) return;                 // one check at a time: a double tap cannot send twice
    controller.current?.abort();                // a slower earlier answer can never replace a newer one
    const current = new AbortController();
    controller.current = current;
    setBusy(true);
    setResult(null);
    setError(null);
    try {
      const answer = mode === "text" ? await api.publicCheck(kind, text, current.signal) : await api.publicCheckFile(file as File, current.signal);
      if (!current.signal.aborted) setResult(answer);
    } catch (e) {
      if (e instanceof DOMException && e.name === "AbortError") return;
      setError(e instanceof Error && e.message ? e.message : ui("failed", lang));
    } finally {
      if (controller.current === current) setBusy(false);
    }
  };

  const chip = (on: boolean) => cn(
    "inline-flex min-h-11 items-center gap-2 rounded-full border px-4 text-sm font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary",
    on ? "border-primary/60 bg-primary/15 text-primary" : "border-white/10 bg-secondary/50 text-muted-foreground hover:text-foreground",
  );

  return (
    <>
      <div className="space-y-2">
        <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">{ui("title", lang)}</h1>
        <p className="max-w-2xl text-sm leading-relaxed text-muted-foreground sm:text-base">{ui("subtitle", lang)}</p>
      </div>

      <form onSubmit={(e) => { e.preventDefault(); void run(); }} className="space-y-4 rounded-2xl border border-white/10 bg-card/80 p-4 shadow-xl shadow-black/20 backdrop-blur sm:p-6" aria-label={ui("title", lang)}>
        <div className="-mx-1 flex gap-2 overflow-x-auto px-1 pb-1 [scrollbar-width:none]" role="group" aria-label="What are you checking?">
          {TYPES.map(({ id, icon: Icon }) => (
            <button key={id} type="button" title={ui(id, lang)} aria-label={ui(id, lang)} aria-pressed={mode === "text" && kind === id} className={cn(chip(mode === "text" && kind === id), "shrink-0")} onClick={() => { setMode("text"); setKind(id); }}>
              <Icon className="size-4" aria-hidden="true" />{chipLabel(id, lang)}
            </button>
          ))}
          <button type="button" aria-pressed={mode === "file"} className={cn(chip(mode === "file"), "shrink-0")} onClick={() => setMode("file")}>
            <FileUp className="size-4" aria-hidden="true" />{chipLabel("file", lang)}
          </button>
        </div>

        {mode === "text" ? (
          <div className="space-y-1.5">
            <label htmlFor="check-text" className="sr-only">{ui("placeholder", lang)}</label>
            <textarea
              id="check-text" rows={7} maxLength={MAX_SHOWN} value={text} onChange={(e) => setText(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); void run(); } }}
              placeholder={ui("placeholder", lang)} aria-describedby="check-hint"
              className="min-h-44 w-full resize-y rounded-xl border border-white/10 bg-background/70 p-4 text-base leading-relaxed placeholder:text-muted-foreground/70 focus-visible:border-primary/60 focus-visible:outline-2 focus-visible:outline-primary"
            />
            <p id="check-hint" className="flex justify-between text-xs text-muted-foreground"><span>Ctrl + Enter to check</span><span className="tabular-nums">{text.length.toLocaleString()} / {MAX_SHOWN.toLocaleString()}</span></p>
          </div>
        ) : (
          <label
            onDragOver={(e) => { e.preventDefault(); setDragging(true); }} onDragLeave={() => setDragging(false)}
            onDrop={(e) => { e.preventDefault(); setDragging(false); setFile(e.dataTransfer.files?.[0] ?? null); }}
            className={cn("flex min-h-44 cursor-pointer flex-col items-center justify-center gap-3 rounded-xl border-2 border-dashed p-6 text-center text-sm transition-colors focus-within:outline-2 focus-within:outline-primary",
              dragging ? "border-primary bg-primary/10" : "border-white/15 hover:bg-secondary/40")}
          >
            <FileUp className="size-9 text-primary" aria-hidden="true" />
            <span className="max-w-sm text-muted-foreground">{file ? file.name : DROP[lang]}</span>
            <input type="file" accept={ACCEPTED_FILES} className="sr-only" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
          </label>
        )}

        <div className="flex flex-col-reverse gap-3 sm:flex-row sm:items-center sm:justify-between">
          <p className="flex items-center gap-2 text-xs text-muted-foreground"><Lock className="size-3.5 shrink-0" aria-hidden="true" />{ui("notSaved", lang)}</p>
          <Button type="submit" size="lg" disabled={!ready || busy} className="min-h-12 w-full text-base font-semibold sm:w-auto sm:min-w-44">
            {busy ? <><Loader2 className="mr-2 size-5 animate-spin motion-reduce:animate-none" />{ui("checking", lang)}</> : ui("check", lang)}
          </Button>
        </div>
      </form>

      <div ref={resultRef} className="scroll-mt-24 space-y-5">
        {busy && <CheckSkeleton label={ui("checking", lang)} />}
        {error && !busy && (
          <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-red-500/40 bg-red-500/10 p-4 text-sm">
            <span>{error}</span>
            <Button size="sm" variant="outline" onClick={() => void run()}>{ui("check", lang)}</Button>
          </div>
        )}
        {result && <Verdict result={result} lang={lang} />}
      </div>

      <HelpBot lang={lang} />
    </>
  );
}

/** Placeholder with the shape of the answer, so the page does not jump when the result arrives. */
function CheckSkeleton({ label }: { label: string }) {
  return (
    <div className="space-y-3" role="status" aria-live="polite" aria-busy="true">
      <span className="sr-only">{label}</span>
      <div className="h-36 animate-pulse rounded-2xl bg-secondary/60 motion-reduce:animate-none" />
      <div className="h-28 animate-pulse rounded-2xl bg-secondary/40 motion-reduce:animate-none" />
    </div>
  );
}

function Verdict({ result, lang }: { result: PublicCheck; lang: Lang }) {
  const keys = LEVEL_KEYS[result.level];
  const card = cardForLabel(result.scam_type);
  const alert = result.level !== "insufficient_evidence";
  const rest = result.reasons.slice(alert ? 1 : 0);
  return (
    <div className="space-y-5">
      <VerdictCard
        level={result.level} headline={ui(keys.head, lang)} reason={alert ? result.reasons[0] : null}
        action={result.recommended_action} score={result.score} meterLabel={METER[lang]}
        note={result.review_required ? ui("reviewNote", lang) : null}
      />

      <Card className="border-primary/30 bg-card/80">
        <CardHeader><CardTitle className="text-base">{ui("doTitle", lang)}</CardTitle></CardHeader>
        <CardContent>
          <ul className="list-disc space-y-2 pl-5 text-sm leading-relaxed">{uiList(keys.actions, lang).map((line) => <li key={line}>{line}</li>)}</ul>
          <p className="mt-3 text-xs text-muted-foreground">{ui("cannotConfirmSafe", lang)}</p>
        </CardContent>
      </Card>

      <ChecksList checks={result.checks ?? []} owner={result.trusted_owner} title={`${CHECKED[lang]} (English)`} />

      {(rest.length > 0 || result.indicators.length > 0 || result.qr_codes.length > 0 || result.header_flags.length > 0) && (
        <Card className="bg-card/80">
          <CardHeader><CardTitle className="text-base">{ui("found", lang)}</CardTitle></CardHeader>
          <CardContent className="space-y-3 text-sm">
            {rest.length > 0 && (
              <div>
                <p className="mb-1 font-mono text-[10px] uppercase tracking-wider text-muted-foreground">{ui("whyTitle", lang)} (English)</p>
                <ul className="list-disc space-y-1 pl-5">{rest.map((r) => <li key={r}>{r}</li>)}</ul>
              </div>
            )}
            {result.header_flags.length > 0 && <ul className="list-disc space-y-1 pl-5">{result.header_flags.map((f) => <li key={f}>{f}</li>)}</ul>}
            {result.qr_codes.length > 0 && (
              <div className="space-y-1">
                <p className="text-amber-400">{ui("qrNote", lang)}</p>
                {result.qr_codes.map((q) => <p key={q.payload} className="break-all rounded bg-secondary/40 px-2 py-1 font-mono text-xs">{q.payload}</p>)}
              </div>
            )}
            {result.indicators.length > 0 && (
              <ul className="space-y-1">{result.indicators.map((i, n) => <li key={n} className="break-all rounded bg-secondary/40 px-2 py-1 font-mono text-xs"><span className="mr-2 text-primary">{i.type.replace(/_candidate|_/g, " ")}</span>{i.value}</li>)}</ul>
            )}
          </CardContent>
        </Card>
      )}

      {card && alert && (
        <Card className="bg-card/80">
          <CardHeader><CardTitle className="text-base">{cardName(card, lang)}</CardTitle></CardHeader>
          <CardContent className="grid gap-4 text-sm sm:grid-cols-2">
            <div><p className="mb-1 font-medium">{ui("signs", lang)}</p><ul className="list-disc space-y-1 pl-5 text-muted-foreground">{cardSigns(card, lang).map((s) => <li key={s}>{s}</li>)}</ul></div>
            <div><p className="mb-1 font-medium">{ui("whatToDo", lang)}</p><ul className="list-disc space-y-1 pl-5 text-muted-foreground">{cardAction(card, lang).map((s) => <li key={s}>{s}</li>)}</ul></div>
          </CardContent>
        </Card>
      )}

      {alert && <ReportHelper result={result} lang={lang} />}

      <p className="text-center text-sm"><Link href="/awareness" className="text-primary hover:underline">{ui("learn", lang)} →</Link></p>
    </div>
  );
}

function ReportHelper({ result, lang }: { result: PublicCheck; lang: Lang }) {
  const [opened, setOpened] = useState(false);
  const [when, setWhen] = useState("");
  const [how, setHow] = useState("");
  const [amount, setAmount] = useState("");
  const [details, setDetails] = useState("");
  const [contact, setContact] = useState("");
  const [consent, setConsent] = useState(false);
  const [sending, setSending] = useState(false);
  const [reference, setReference] = useState<string | null>(null);

  const send = async () => {
    if (!consent || sending) return;
    setSending(true);
    try {
      const sent = await api.sendReport({
        consent: true, kind: result.kind, risk_level: result.level, scam_type: result.scam_type, incident_when: when, channel: how,
        amount_lost: amount, details, indicators: [...result.indicators.map((i) => i.value), ...result.qr_codes.map((q) => q.payload)].slice(0, 20), contact,
      });
      setReference(sent.reference);
    } catch {
      toast.error(ui("sendFailed", lang));
    } finally {
      setSending(false);
    }
  };

  const open = () => {
    setOpened(true);
    void api.publicEvent("report_opened", result);
  };
  const summary = [
    "Cyber fraud report (summary prepared with Satark; I am submitting this myself)",
    `When: ${when || "(fill in)"}`,
    `How it reached me: ${how || "(fill in)"}`,
    `Type: ${result.kind ?? "message"}${result.scam_type ? `, looks like: ${result.scam_type}` : ""}`,
    `Amount lost (Rs): ${amount || "none / not applicable"}`,
    ...(result.indicators.length ? ["Links / numbers / payment handles seen:", ...result.indicators.map((i) => `- ${i.value}`)] : []),
    ...(result.qr_codes.length ? ["QR codes found:", ...result.qr_codes.map((q) => `- ${q.payload}`)] : []),
    "Warning signs noted:",
    ...result.reasons.map((r) => `- ${r}`),
    "Note: the warning signs come from an automated tool and are not proof.",
  ].join("\n");

  if (!opened) {
    return <Button variant="outline" onClick={open}><Phone className="mr-2 size-4" />{ui("reportTitle", lang)}</Button>;
  }
  const field = "min-h-11 w-full rounded-xl border border-white/10 bg-background/70 px-3 text-base focus-visible:border-primary/60 focus-visible:outline-2 focus-visible:outline-primary";
  return (
    <Card className="border-red-500/30">
      <CardHeader><CardTitle className="text-base">{ui("reportTitle", lang)}</CardTitle></CardHeader>
      <CardContent className="space-y-4 text-sm">
        <p className="text-muted-foreground">{ui("reportIntro", lang)}</p>
        <div className="grid gap-3 sm:grid-cols-3">
          <label className="space-y-1"><span className="text-xs text-muted-foreground">{ui("when", lang)}</span><input className={field} value={when} onChange={(e) => setWhen(e.target.value)} /></label>
          <label className="space-y-1"><span className="text-xs text-muted-foreground">{ui("how", lang)}</span><input className={field} value={how} onChange={(e) => setHow(e.target.value)} /></label>
          <label className="space-y-1"><span className="text-xs text-muted-foreground">{ui("amount", lang)}</span><input inputMode="numeric" className={field} value={amount} onChange={(e) => setAmount(e.target.value)} /></label>
        </div>
        <label className="block space-y-1"><span className="text-xs text-muted-foreground">{ui("details", lang)}</span>
          <textarea className="min-h-20 w-full rounded-md border border-input bg-background px-2 py-1 text-sm" maxLength={4000} value={details} onChange={(e) => setDetails(e.target.value)} /></label>
        <pre className="max-h-56 overflow-auto whitespace-pre-wrap break-words rounded-lg border border-border bg-secondary/40 p-3 font-mono text-xs">{summary}</pre>
        <div onClick={() => void api.publicEvent("report_copied", result)}><CopyButton content={summary} label={ui("copySummary", lang)} copiedLabel={ui("copied", lang)} variant="outline" /></div>
        {reference ? (
          <div className="space-y-1 rounded-lg border border-primary/40 bg-primary/10 p-3" aria-live="polite">
            <p className="font-semibold text-primary">{ui("reportSent", lang)} <span className="font-mono text-base">{reference}</span></p>
            <p className="text-xs text-muted-foreground">{ui("notPolice", lang)}</p>
            <Link href="/report" className="text-xs text-primary hover:underline">{ui("trackTitle", lang)} →</Link>
          </div>
        ) : (
          <div className="space-y-3 rounded-lg border border-border p-3">
            <p className="font-medium">{ui("sendReport", lang)}</p>
            <label className="block space-y-1"><span className="text-xs text-muted-foreground">{ui("contact", lang)}</span>
              <input className={field} maxLength={200} value={contact} onChange={(e) => setContact(e.target.value)} /></label>
            <label className="flex cursor-pointer items-start gap-2 text-xs text-muted-foreground">
              <input type="checkbox" className="mt-0.5 size-4 accent-[var(--primary)]" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
              <span>{ui("consent", lang)}</span>
            </label>
            <Button size="sm" onClick={send} disabled={!consent || sending}>{sending ? ui("sending", lang) : ui("sendReport", lang)}</Button>
            <p className="text-xs text-muted-foreground">{ui("notPolice", lang)}</p>
          </div>
        )}
        <div className="space-y-2 rounded-lg border border-border p-3">
          <a href="tel:1930" className="flex items-center gap-2 font-semibold text-primary"><Phone className="size-4" aria-hidden="true" />{ui("helpline", lang)}</a>
          <a href="https://cybercrime.gov.in" target="_blank" rel="noopener noreferrer" className="flex items-center gap-2 font-semibold text-primary"><ExternalLink className="size-4" aria-hidden="true" />{ui("portal", lang)}</a>
          <p className="flex items-start gap-2 text-muted-foreground"><CheckCircle2 className="mt-0.5 size-4 shrink-0" aria-hidden="true" />{ui("bankTip", lang)}</p>
        </div>
      </CardContent>
    </Card>
  );
}
