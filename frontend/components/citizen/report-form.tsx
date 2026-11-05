"use client";

import { useState } from "react";
import Link from "next/link";
import { ExternalLink, Phone } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { api } from "@/lib/api";
import { SCAM_CARDS, cardName, ui, type Lang, type UiKey } from "@/lib/citizen-content";

const field = "min-h-11 w-full rounded-xl border border-white/10 bg-background/70 px-3 text-base focus-visible:border-primary/60 focus-visible:outline-2 focus-visible:outline-primary";

/** Report an incident without checking a message first: for someone who lost money or got a scam call. */
export function ReportForm({ lang }: { lang: Lang }) {
  const [scamType, setScamType] = useState("");
  const [when, setWhen] = useState("");
  const [how, setHow] = useState("");
  const [amount, setAmount] = useState("");
  const [details, setDetails] = useState("");
  const [contact, setContact] = useState("");
  const [reporter, setReporter] = useState("");
  const [consent, setConsent] = useState(false);
  const [sending, setSending] = useState(false);
  const [reference, setReference] = useState<string | null>(null);

  const send = async () => {
    if (details.trim().length < 10) {
      toast.error(ui("detailsNeeded", lang));
      return;
    }
    setSending(true);
    try {
      const sent = await api.sendReport({
        consent: true, kind: null, risk_level: null, scam_type: scamType || null,
        incident_when: when, channel: how, amount_lost: amount.replace(/[^\d.,]/g, ""), details, indicators: [], contact, reporter_type: reporter,
      });
      setReference(sent.reference);
    } catch {
      toast.error(ui("sendFailed", lang));
    } finally {
      setSending(false);
    }
  };

  return (
    <Card className="border-red-500/30">
      <CardHeader><h1 className="text-2xl font-bold tracking-tight sm:text-3xl">{ui("reportPageTitle", lang)}</h1></CardHeader>
      <CardContent className="space-y-4 text-sm">
        <p className="text-muted-foreground">{ui("reportPageIntro", lang)}</p>
        <div className="space-y-2 rounded-lg border border-border p-3">
          <a href="tel:1930" className="flex items-center gap-2 font-semibold text-primary"><Phone className="size-4" aria-hidden="true" />{ui("helpline", lang)}</a>
          <a href="https://cybercrime.gov.in" target="_blank" rel="noopener noreferrer" className="flex items-center gap-2 font-semibold text-primary"><ExternalLink className="size-4" aria-hidden="true" />cybercrime.gov.in</a>
          <p className="text-muted-foreground">{ui("bankTip", lang)}</p>
        </div>
        {reference ? (
          <div className="space-y-1 rounded-lg border border-primary/40 bg-primary/10 p-3" aria-live="polite">
            <p className="font-semibold text-primary">{ui("reportSent", lang)} <span className="font-mono text-base">{reference}</span></p>
            <p className="text-xs text-muted-foreground">{ui("notPolice", lang)}</p>
          </div>
        ) : (
          <>
            <label className="block space-y-1">
              <span className="text-xs text-muted-foreground">{ui("whatHappened", lang)}</span>
              <select className={field} value={scamType} onChange={(e) => setScamType(e.target.value)}>
                <option value="">{ui("otherType", lang)}</option>
                {SCAM_CARDS.map((card) => <option key={card.id} value={card.label}>{cardName(card, lang)}</option>)}
              </select>
            </label>
            <label className="block space-y-1">
              <span className="text-xs text-muted-foreground">{ui("reporterLabel", lang)}</span>
              <select className={field} value={reporter} onChange={(e) => setReporter(e.target.value)}>
                <option value="">{ui("rep_none", lang)}</option>
                {(["citizen", "student", "government_employee", "organisation", "other"] as const).map((r) => <option key={r} value={r}>{ui(`rep_${r}` as UiKey, lang)}</option>)}
              </select>
            </label>
            <div className="grid gap-3 sm:grid-cols-3">
              <label className="space-y-1"><span className="text-xs text-muted-foreground">{ui("when", lang)}</span><input className={field} maxLength={100} value={when} onChange={(e) => setWhen(e.target.value)} /></label>
              <label className="space-y-1"><span className="text-xs text-muted-foreground">{ui("how", lang)}</span><input className={field} maxLength={100} value={how} onChange={(e) => setHow(e.target.value)} /></label>
              <label className="space-y-1"><span className="text-xs text-muted-foreground">{ui("amount", lang)}</span><input inputMode="numeric" className={field} maxLength={40} value={amount} onChange={(e) => setAmount(e.target.value)} /></label>
            </div>
            <label className="block space-y-1"><span className="text-xs text-muted-foreground">{ui("details", lang)}</span>
              <textarea className="min-h-24 w-full rounded-md border border-input bg-background px-2 py-1 text-sm" maxLength={4000} value={details} onChange={(e) => setDetails(e.target.value)} /></label>
            <div className="space-y-3 rounded-lg border border-border p-3">
              <label className="block space-y-1"><span className="text-xs text-muted-foreground">{ui("contact", lang)}</span>
                <input className={field} maxLength={200} value={contact} onChange={(e) => setContact(e.target.value)} /></label>
              <label className="flex min-h-11 cursor-pointer items-start gap-3 text-sm text-muted-foreground">
                <input type="checkbox" className="mt-0.5 size-6 shrink-0 accent-[var(--primary)]" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
                <span>{ui("consent", lang)}</span>
              </label>
              <Button size="lg" className="min-h-12 w-full sm:w-auto" onClick={send} disabled={!consent || sending}>{sending ? ui("sending", lang) : ui("sendReport", lang)}</Button>
              <p className="text-xs text-muted-foreground">{ui("notPolice", lang)} <Link href="/privacy" className="text-primary hover:underline">{ui("privacyLink", lang)}</Link></p>
            </div>
          </>
        )}
      </CardContent>
    </Card>
  );
}
