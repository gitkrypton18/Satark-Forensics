"use client";

import { useState } from "react";
import Link from "next/link";
import { AlertTriangle, CheckCircle2, ExternalLink, FileUp, Loader2, Phone, ShieldAlert, ShieldQuestion } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import { CopyButton } from "@/components/ui/copy-button";
import { ACCEPTED_FILES, api, type PublicCheck, type RiskLevel, type TextKind } from "@/lib/api";
import { HelpBot } from "@/components/citizen/help-bot";
import { cardAction, cardForLabel, cardName, cardSigns, ui, uiList, type Lang, type UiKey } from "@/lib/citizen-content";
import { cn } from "@/lib/utils";

const KINDS: TextKind[] = ["message", "url", "email", "transcript"];
const LEVEL: Record<RiskLevel, { head: UiKey; actions: UiKey; box: string; icon: React.ElementType }> = {
  high: { head: "levelHigh", actions: "doHigh", box: "border-red-500/40 bg-red-500/10 text-red-400", icon: ShieldAlert },
  medium: { head: "levelMedium", actions: "doMedium", box: "border-amber-500/40 bg-amber-500/10 text-amber-400", icon: AlertTriangle },
  low: { head: "levelLow", actions: "doLow", box: "border-sky-500/40 bg-sky-500/10 text-sky-400", icon: AlertTriangle },
  insufficient_evidence: { head: "levelNone", actions: "doNone", box: "border-zinc-500/40 bg-zinc-500/10 text-zinc-300", icon: ShieldQuestion },
};

export function CheckView({ lang, initialText = "" }: { lang: Lang; initialText?: string }) {
  const [mode, setMode] = useState<"text" | "file">("text");
  const [kind, setKind] = useState<TextKind>("message");
  const [text, setText] = useState(initialText);
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<PublicCheck | null>(null);

  const ready = mode === "text" ? text.trim().length > 0 : file !== null;

  const run = async () => {
    if (!ready || busy) return;
    setBusy(true);
    setResult(null);
    try {
      setResult(mode === "text" ? await api.publicCheck(kind, text) : await api.publicCheckFile(file as File));
    } catch (error) {
      toast.error(error instanceof Error && error.message ? error.message : ui("failed", lang));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <div>
        <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">{ui("title", lang)}</h1>
        <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{ui("subtitle", lang)}</p>
      </div>

      <Card>
        <CardHeader className="space-y-3">
          <div className="flex gap-2" role="group" aria-label="Input type">
            {(["text", "file"] as const).map((m) => (
              <button key={m} type="button" aria-pressed={mode === m} onClick={() => setMode(m)}
                className={cn("rounded-lg border px-3 py-1.5 text-sm", mode === m ? "border-primary/60 bg-primary/10 text-primary" : "border-border text-muted-foreground")}>
                {ui(m === "text" ? "paste" : "upload", lang)}
              </button>
            ))}
          </div>
          {mode === "text" && (
            <div className="flex flex-wrap gap-2" role="group" aria-label="Content type">
              {KINDS.map((k) => (
                <button key={k} type="button" aria-pressed={kind === k} onClick={() => setKind(k)}
                  className={cn("rounded-lg border px-3 py-1.5 text-xs", kind === k ? "border-primary/60 bg-primary/10 text-primary" : "border-border text-muted-foreground")}>
                  {ui(k, lang)}
                </button>
              ))}
            </div>
          )}
        </CardHeader>
        <CardContent className="space-y-3">
          {mode === "text" ? (
            <Textarea aria-label={ui("placeholder", lang)} rows={7} maxLength={100000} value={text} onChange={(e) => setText(e.target.value)} placeholder={ui("placeholder", lang)} className="text-sm" />
          ) : (
            <label className="flex cursor-pointer flex-col items-center gap-2 rounded-lg border-2 border-dashed border-border p-8 text-center text-sm text-muted-foreground hover:bg-secondary/40">
              <FileUp className="size-8 text-primary" aria-hidden="true" />
              <span>{file ? file.name : ui("chooseFile", lang)}</span>
              <input type="file" accept={ACCEPTED_FILES} className="sr-only" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
            </label>
          )}
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-xs text-muted-foreground">{ui("notSaved", lang)}</p>
            <Button size="lg" onClick={run} disabled={!ready || busy}>
              {busy ? <><Loader2 className="mr-2 size-4 animate-spin" />{ui("checking", lang)}</> : ui("check", lang)}
            </Button>
          </div>
        </CardContent>
      </Card>

      {result && <Verdict result={result} lang={lang} />}

      <HelpBot lang={lang} />
    </>
  );
}

function Verdict({ result, lang }: { result: PublicCheck; lang: Lang }) {
  const style = LEVEL[result.level];
  const Icon = style.icon;
  const card = cardForLabel(result.scam_type);
  return (
    <div className="space-y-5" aria-live="polite">
      <div className={cn("flex items-start gap-4 rounded-xl border p-5", style.box)}>
        <Icon className="mt-0.5 size-8 shrink-0" aria-hidden="true" />
        <div className="space-y-1">
          <h2 className="text-xl font-bold">{ui(style.head, lang)}</h2>
          {card && result.level !== "insufficient_evidence" && <p className="text-sm text-foreground">{cardName(card, lang)}</p>}
          {result.review_required && <p className="text-sm text-muted-foreground">{ui("reviewNote", lang)}</p>}
        </div>
      </div>

      <Card className="border-primary/30">
        <CardHeader><CardTitle className="text-base">{ui("doTitle", lang)}</CardTitle></CardHeader>
        <CardContent>
          <ul className="list-disc space-y-2 pl-5 text-sm">{uiList(style.actions, lang).map((line) => <li key={line}>{line}</li>)}</ul>
          <p className="mt-3 text-xs text-muted-foreground">{ui("cannotConfirmSafe", lang)}</p>
        </CardContent>
      </Card>

      {(result.reasons.length > 0 || result.indicators.length > 0 || result.qr_codes.length > 0 || result.header_flags.length > 0) && (
        <Card>
          <CardHeader><CardTitle className="text-base">{ui("found", lang)}</CardTitle></CardHeader>
          <CardContent className="space-y-3 text-sm">
            {result.level !== "insufficient_evidence" && result.reasons.length > 0 && (
              <div>
                <p className="mb-1 font-mono text-[10px] uppercase tracking-wider text-muted-foreground">{ui("whyTitle", lang)} (English)</p>
                <ul className="list-disc space-y-1 pl-5">{result.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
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

      {card && result.level !== "insufficient_evidence" && (
        <Card>
          <CardHeader><CardTitle className="text-base">{cardName(card, lang)}</CardTitle></CardHeader>
          <CardContent className="grid gap-4 text-sm sm:grid-cols-2">
            <div><p className="mb-1 font-medium">{ui("signs", lang)}</p><ul className="list-disc space-y-1 pl-5 text-muted-foreground">{cardSigns(card, lang).map((s) => <li key={s}>{s}</li>)}</ul></div>
            <div><p className="mb-1 font-medium">{ui("whatToDo", lang)}</p><ul className="list-disc space-y-1 pl-5 text-muted-foreground">{cardAction(card, lang).map((s) => <li key={s}>{s}</li>)}</ul></div>
          </CardContent>
        </Card>
      )}

      {result.level !== "insufficient_evidence" && <ReportHelper result={result} lang={lang} />}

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
  const field = "h-9 w-full rounded-md border border-input bg-background px-2 text-sm";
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
