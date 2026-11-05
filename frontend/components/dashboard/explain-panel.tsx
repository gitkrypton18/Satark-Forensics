"use client";

import React from "react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { signalName } from "@/components/dashboard/incident-dossier";
import { cn } from "@/lib/utils";
import type { Job, Signal } from "@/lib/api";

/** The three steps of a typical scam, and which signal codes show each one. */
const STAGES: { key: string; title: string; what: string; codes: RegExp }[] = [
  { key: "hook", title: "1 · The hook", what: "Gets attention: a threat, a prize, a job, a person in authority.",
    codes: /^(social_|rule_digital_arrest|rule_task_scam|scam_intent|message_model_positive|spam_label)/ },
  { key: "pressure", title: "2 · The pressure", what: "Removes time to think or to ask anyone.", codes: /^(social_urgency|rule_secrecy|rule_remote_access)/ },
  { key: "ask", title: "3 · The ask", what: "What the scammer needs from you: a code, a payment, a login, an install.",
    codes: /^(rule_secret_request|rule_upi_trick|rule_advance_fee|rule_remote_access|qr_upi_payment_request|url_model_phishing|url_|domain_|reputation_listed|input_obfuscated_link)/ },
];
const BENIGN = /legitimate|benign/i;

function bucket(signals: Signal[]) {
  const strong = signals.filter((s) => s.strength !== "weak");
  const weak = signals.filter((s) => s.strength === "weak");
  return { strong, weak };
}

/** Why the rating is what it is: what points toward fraud, what is uncertain, where the evidence disagrees, what was not checked. */
export function ExplainPanel({ job }: { job: Job }) {
  const result = job.result;
  const risk = result?.risk_assessment;
  if (!result || !risk) return null;
  const signals = risk.signals ?? [];
  const { strong, weak } = bucket(signals);
  const intent = ((result.components as { intent?: { predictions?: { label?: string }[] } } | undefined)?.intent?.predictions?.[0]?.label) ?? null;
  const lookups = (result as { network_lookups_performed?: boolean }).network_lookups_performed;
  const sources = Object.entries(result.reputation?.sources ?? {});

  const contradictions: string[] = [];
  if (intent && BENIGN.test(intent) && strong.length > 0) contradictions.push(`The classifier labelled this "${intent}", but ${strong.length} rule or domain signal(s) of moderate or strong weight were found. Read the message yourself.`);
  if (intent && !BENIGN.test(intent) && signals.length > 0 && strong.length === 0) contradictions.push(`The classifier names "${intent}", but nothing stronger than weak signs backs it up.`);

  const missing: string[] = [];
  if (lookups === false || lookups === undefined) missing.push("No live check of the link was made (redirects, certificate, how new the domain is), so the link is judged from its text only.");
  if (sources.length === 0) missing.push("No reputation feed answered, so a bad link not in the saved list would not be recognised.");
  else if (sources.some(([, v]) => v.status !== "ok" && v.status !== "available_snapshot")) missing.push("At least one reputation source was unavailable.");
  if ((result.observed_indicators ?? []).length === 0) missing.push("No link, number or handle was found, so there is nothing to compare across analyses.");
  if ((risk.limitations ?? []).some((l) => /language/i.test(l))) missing.push("Language coverage is limited for this item.");

  const seenStages = STAGES.map((s) => ({ ...s, hits: signals.filter((x) => s.codes.test(x.code)) }));

  return (
    <Card className="border-primary/30">
      <CardHeader className="pb-2">
        <CardTitle className="text-base">How this rating was reached</CardTitle>
        <CardDescription>Kept apart so a model label is never mistaken for a fact. A rating is a research output that needs human review.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-5 text-sm">
        <section aria-label="Scam journey" className="space-y-2">
          <p className="text-xs uppercase tracking-wider text-muted-foreground">Where this sits in a typical scam</p>
          <ol className="grid gap-2 sm:grid-cols-3">
            {seenStages.map((s) => (
              <li key={s.key} className={cn("rounded-lg border p-3", s.hits.length ? "border-amber-500/40 bg-amber-500/5" : "border-border")}>
                <p className="font-medium text-foreground">{s.title}</p>
                <p className="text-xs text-muted-foreground">{s.what}</p>
                <p className="mt-1.5 text-xs">
                  {s.hits.length ? s.hits.slice(0, 3).map((h) => signalName(h.code)).join(" · ") : <span className="text-muted-foreground">Not seen in this item. That does not mean it did not happen elsewhere.</span>}
                </p>
              </li>
            ))}
          </ol>
        </section>

        <div className="grid gap-4 md:grid-cols-2">
          <section className="space-y-1.5">
            <p className="text-xs font-medium uppercase tracking-wider text-red-300">Points toward fraud</p>
            {strong.length === 0 && <p className="text-muted-foreground">No moderate or strong signal.</p>}
            <ul className="list-disc space-y-0.5 pl-5">{strong.map((s, i) => <li key={i}>{s.text} <Badge variant="outline" className="ml-1 text-[10px] uppercase">{s.strength}</Badge></li>)}</ul>
          </section>
          <section className="space-y-1.5">
            <p className="text-xs font-medium uppercase tracking-wider text-sky-300">Uncertain</p>
            {weak.length === 0 && !intent && <p className="text-muted-foreground">Nothing uncertain was recorded.</p>}
            <ul className="list-disc space-y-0.5 pl-5 text-muted-foreground">
              {intent && <li>The classifier names this <span className="text-foreground">{intent}</span>. It is an uncalibrated model label, not a probability.</li>}
              {weak.map((s, i) => <li key={i}>{s.text} (weak)</li>)}
            </ul>
          </section>
          <section className="space-y-1.5">
            <p className="text-xs font-medium uppercase tracking-wider text-amber-300">Where the evidence disagrees</p>
            {contradictions.length === 0 ? <p className="text-muted-foreground">No disagreement between the checks was found.</p>
              : <ul className="list-disc space-y-0.5 pl-5">{contradictions.map((c) => <li key={c}>{c}</li>)}</ul>}
          </section>
          <section className="space-y-1.5">
            <p className="text-xs font-medium uppercase tracking-wider text-emerald-300">Not checked</p>
            {missing.length === 0 ? <p className="text-muted-foreground">All the checks this service offers were available.</p>
              : <ul className="list-disc space-y-0.5 pl-5 text-muted-foreground">{missing.map((m) => <li key={m}>{m}</li>)}</ul>}
          </section>
        </div>
      </CardContent>
    </Card>
  );
}
