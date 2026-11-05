"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowUpRight, Link2, ShieldQuestion, Sparkles } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { RiskBadge } from "@/components/dashboard/result-dossier";
import { api, type Decision, type Indicator, type Job, type Related, type Signal } from "@/lib/api";
import { cn, formatTime } from "@/lib/utils";

const FAMILY: Record<string, string> = {
  text: "Message wording", url: "Link", domain: "Domain", headers: "Email headers", network: "Live link checks",
  rules: "Scam-pattern rules", input: "Input tricks", qr: "QR code", reputation: "Reputation feeds",
};
const STRENGTH: Record<Signal["strength"], string> = {
  strong: "border-red-500/40 bg-red-500/10 text-red-300",
  moderate: "border-amber-500/40 bg-amber-500/10 text-amber-300",
  weak: "border-sky-500/40 bg-sky-500/10 text-sky-300",
};
const KIND: Record<string, string> = { url: "Link", phone: "Phone number", upi: "Payment handle", email: "Email address", domain: "Domain", ip: "IP address" };

const NAMED: Record<string, string> = {
  message_model_positive: "Scam wording (model)", spam_label: "Spam wording (model)", scam_intent: "Scam type predicted",
  url_model_phishing: "Phishing-like link pattern", url_plain_http: "Link is not encrypted",
  social_urgency: "Urgency pressure", social_authority: "Authority impersonation", social_fear: "Fear or threat", social_reward: "Reward or prize bait",
  rule_secret_request: "Asks for OTP, PIN or password", rule_remote_access: "Asks to install remote-access app", rule_digital_arrest: "Arrest or legal threat",
  rule_advance_fee: "Asks for an advance fee", rule_secrecy: "Tells you to keep it secret", rule_upi_trick: "UPI collect-request trick", rule_task_scam: "Paid-task offer",
  reputation_listed: "Listed by a reputation feed", qr_upi_payment_request: "QR code asks for a UPI payment",
  input_hidden_characters: "Invisible characters", input_obfuscated_link: "Disguised link",
};

/** The signal's name as a person would say it; unknown codes fall back to the code itself, spelled out. */
export function signalName(code: string): string {
  if (NAMED[code]) return NAMED[code];
  const words = code.replace(/^(rule|header|network|social)_/, "").replace(/\burl\b/g, "link").replace(/_/g, " ").trim();
  return words.charAt(0).toUpperCase() + words.slice(1);
}

function evidenceText(signal: Signal & { evidence?: Record<string, unknown> }): string {
  const parts: string[] = [];
  for (const [key, value] of Object.entries(signal.evidence ?? {})) {
    if (value === null || value === undefined || value === "") continue;
    if (typeof value === "number") parts.push(`${key} ${value.toFixed(2)}`);
    else if (Array.isArray(value)) parts.push(`${key}: ${value.slice(0, 4).join(", ")}`);
    else if (typeof value === "string") parts.push(`${key}: ${value.length > 60 ? `${value.slice(0, 59)}…` : value}`);
  }
  return parts.join(" · ");
}

/** A signal list that names each signal, says in words what it means, and shows the evidence behind it. */
export function SignalList({ signals }: { signals: Signal[] }) {
  if (!signals.length) {
    return <p className="rounded-lg border border-dashed border-border p-4 text-sm text-muted-foreground">No signals were found. That is not the same as safe: the checks only see what was submitted.</p>;
  }
  const order = { strong: 0, moderate: 1, weak: 2 } as const;
  const sorted = [...signals].sort((a, b) => order[a.strength] - order[b.strength]);
  return (
    <ul className="space-y-2">
      {sorted.map((s, i) => {
        const detail = evidenceText(s as Signal & { evidence?: Record<string, unknown> });
        return (
          <li key={`${s.code}-${i}`} className="rounded-lg border border-border bg-secondary/20 p-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-sm font-medium text-foreground">{signalName(s.code)}</span>
              <span className="flex items-center gap-1.5">
                <Badge variant="outline" className="text-[10px] text-muted-foreground">{FAMILY[s.family] ?? s.family}</Badge>
                <Badge variant="outline" className={cn("text-[10px] uppercase", STRENGTH[s.strength])}>{s.strength}</Badge>
              </span>
            </div>
            <p className="mt-1 text-sm text-muted-foreground">{s.text}</p>
            {detail && <p className="mt-1 break-words font-mono text-[11px] text-muted-foreground/80">{detail}</p>}
          </li>
        );
      })}
    </ul>
  );
}

function intentOf(job: Job): { label: string; score: number | null } | null {
  const intent = (job.result?.components as { intent?: { predictions?: { label?: string; scores?: Record<string, number> }[] } } | undefined)?.intent;
  const top = intent?.predictions?.[0];
  if (!top?.label) return null;
  return { label: top.label, score: top.scores?.[top.label] ?? null };
}

const DECISION_LABEL: Record<string, string> = {
  confirmed_fraud: "Confirmed fraud", suspicious: "Suspicious", not_fraud: "Not fraud", needs_more_information: "Needs more information",
};

/** Quick-look dossier in a popup: what was rated and why, the indicators, the related items, and what limits the rating. */
export function IncidentDossier({ jobId, onClose }: { jobId: string | null; onClose: () => void }) {
  return (
    <Dialog open={jobId !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-h-[88vh] overflow-y-auto sm:max-w-2xl">
        {/* Keyed: opening another incident remounts the body, so its state starts empty. */}
        {jobId && <DossierBody key={jobId} jobId={jobId} onClose={onClose} />}
      </DialogContent>
    </Dialog>
  );
}

function DossierBody({ jobId, onClose }: { jobId: string; onClose: () => void }) {
  const [job, setJob] = useState<Job | null>(null);
  const [related, setRelated] = useState<Related | null>(null);
  const [decisions, setDecisions] = useState<Decision[]>([]);
  const [error, setError] = useState(false);

  useEffect(() => {
    let stop = false;
    api.job(jobId).then((j) => { if (!stop) setJob(j); }, () => { if (!stop) setError(true); });
    api.related(jobId).then((r) => { if (!stop) setRelated(r); }, () => undefined);
    api.decisions(jobId).then((d) => { if (!stop) setDecisions(d); }, () => undefined);
    return () => { stop = true; };
  }, [jobId]);

  const risk = job?.result?.risk_assessment;
  const intent = job ? intentOf(job) : null;
  const indicators: Indicator[] = job?.result?.observed_indicators ?? [];
  const latest = decisions[0];

  return (
    <>
        <DialogHeader>
          <DialogTitle className="flex flex-wrap items-center gap-2">
            Incident dossier
            {job && <RiskBadge level={risk?.risk_level ?? null} finished />}
          </DialogTitle>
          <DialogDescription>
            {job ? `${job.result?.kind ?? "Item"} · submitted ${formatTime(job.created_at)}${job.owner ? ` · ${job.owner}` : ""}` : "Loading the assessment…"}
          </DialogDescription>
        </DialogHeader>

        {error && <p className="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-300">Could not load this assessment.</p>}
        {!job && !error && <div className="h-40 animate-pulse rounded-lg bg-secondary/50" />}

        {job && risk && (
          <Tabs defaultValue="why" className="space-y-3">
            <TabsList className="flex-wrap">
              <TabsTrigger value="why">Why this rating</TabsTrigger>
              <TabsTrigger value="signals">Signals ({risk.signals.length})</TabsTrigger>
              <TabsTrigger value="indicators">Indicators ({indicators.length})</TabsTrigger>
              <TabsTrigger value="related">Related ({related?.related.length ?? 0})</TabsTrigger>
            </TabsList>

            <TabsContent value="why" className="space-y-3 text-sm">
              {intent && (
                <p className="text-muted-foreground">
                  The message classifier names this <span className="font-medium text-foreground">{intent.label}</span>
                  {intent.score !== null ? ` (model score ${intent.score.toFixed(2)}, not a probability)` : ""}.
                </p>
              )}
              <div>
                <p className="mb-1 text-xs uppercase tracking-wider text-muted-foreground">What points that way</p>
                <ul className="list-disc space-y-1 pl-5 text-foreground">
                  {risk.reasons.length ? risk.reasons.map((r) => <li key={r}>{r}</li>) : <li>No signals were found.</li>}
                </ul>
              </div>
              <div>
                <p className="mb-1 flex items-center gap-1.5 text-xs uppercase tracking-wider text-muted-foreground"><ShieldQuestion className="size-3.5" /> What this cannot tell you</p>
                <ul className="list-disc space-y-1 pl-5 text-muted-foreground">{risk.limitations.slice(0, 4).map((l) => <li key={l}>{l}</li>)}</ul>
              </div>
              {(risk as { recommended_action?: string }).recommended_action && (
                <p className="rounded-lg border border-primary/30 bg-primary/5 p-3 text-foreground">{(risk as { recommended_action?: string }).recommended_action}</p>
              )}
              <p className="text-xs text-muted-foreground">
                {latest ? `Analyst decision: ${DECISION_LABEL[latest.decision]} (${latest.actor}, ${formatTime(latest.created_at)}).` : "No analyst has recorded a decision yet."}{" "}
                A rating is a research output that needs human review.
              </p>
            </TabsContent>

            <TabsContent value="signals"><SignalList signals={risk.signals} /></TabsContent>

            <TabsContent value="indicators" className="space-y-2">
              {indicators.length === 0 && <p className="text-sm text-muted-foreground">No links, numbers or handles were found in this item.</p>}
              {indicators.map((ind, i) => {
                const value = ind.normalized || ind.value;
                const sharedWith = related?.related.filter((r) => r.shared.some((s) => s.value === value || s.value === ind.value)).length ?? 0;
                return (
                  <div key={`${ind.type}-${i}`} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border px-3 py-2 text-sm">
                    <span className="min-w-0"><span className="mr-2 text-xs text-muted-foreground">{KIND[ind.type] ?? ind.type}</span><span className="break-all font-mono text-foreground">{value}</span></span>
                    <span className="flex items-center gap-2">
                      {sharedWith > 0 && <Badge variant="outline" className="border-amber-500/40 text-amber-300"><Link2 className="mr-1 size-3" />also in {sharedWith}</Badge>}
                      <Link href={`/graph?focus=${encodeURIComponent(value)}`} className="text-xs text-primary hover:underline">Graph</Link>
                    </span>
                  </div>
                );
              })}
            </TabsContent>

            <TabsContent value="related" className="space-y-2">
              <p className="text-xs text-muted-foreground">{related?.meaning ?? "Other assessments that share an indicator with this one."}</p>
              {related?.related.length === 0 && <p className="text-sm text-muted-foreground">Nothing else shares an indicator with this item.</p>}
              {related?.related.map((r) => (
                <Link key={r.id} href={`/history/${r.id}`} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border px-3 py-2 text-sm hover:bg-secondary/50">
                  <span className="font-mono text-xs text-muted-foreground">{formatTime(r.created_at)}</span>
                  <span className="min-w-0 truncate font-mono text-xs text-foreground">{r.shared.map((s) => s.value).slice(0, 2).join(", ")}</span>
                  <RiskBadge level={r.risk_level} finished />
                </Link>
              ))}
              {related?.cases.map((c) => (
                <Link key={c.id} href={`/cases/${c.id}`} className="block rounded-lg border border-border px-3 py-2 text-sm hover:bg-secondary/50">Case: {c.title} <span className="text-xs text-muted-foreground">({c.status})</span></Link>
              ))}
            </TabsContent>
          </Tabs>
        )}

        <div className="flex flex-wrap justify-end gap-2">
          <Button size="sm" variant="outline" onClick={() => {
            onClose();
            window.dispatchEvent(new CustomEvent("satark:ask", { detail: { text: "Why this rating?", context: { id: jobId, label: `${job?.result?.kind ?? "incident"} ${job ? formatTime(job.created_at) : ""}`.trim() } } }));
          }}><Sparkles className="size-3.5" /> Ask the copilot</Button>
          <Button asChild size="sm" variant="outline"><Link href={`/history/${jobId}`}>Open full dossier <ArrowUpRight className="size-3.5" /></Link></Button>
        </div>
    </>
  );
}
