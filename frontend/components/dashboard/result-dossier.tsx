"use client";

/**
 * Assessment dossier: the final output of the Satark flow
 * (login -> ingest evidence -> background analysis -> explainable result).
 * Nothing here ever labels content "safe"; absence of signals is shown as
 * "insufficient evidence", and every result carries its limitations.
 */
import React from "react";
import {
  AlertTriangle, CheckCircle2, Download, FileSearch, Fingerprint, Globe2, Info, Languages, ListChecks, ShieldAlert, ShieldQuestion, Sparkles, Radar,
} from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { CopyButton } from "@/components/ui/copy-button";
import { cn, formatTime } from "@/lib/utils";
import { HeadersPanel, NetworkPanel, QrPanel } from "@/components/dashboard/evidence-panels";
import { AnalystPanel } from "@/components/dashboard/analyst-panel";
import type { AnalysisResult, Job, ModelOutput, RiskLevel, Signal } from "@/lib/api";

export const RISK_STYLE: Record<RiskLevel, { label: string; text: string; ring: string; bg: string; icon: React.ElementType }> = {
  high: { label: "High risk signals", text: "text-red-400", ring: "border-red-500/40", bg: "bg-red-500/10", icon: ShieldAlert },
  medium: { label: "Medium risk signals", text: "text-amber-400", ring: "border-amber-500/40", bg: "bg-amber-500/10", icon: AlertTriangle },
  low: { label: "Low risk signals", text: "text-sky-400", ring: "border-sky-500/40", bg: "bg-sky-500/10", icon: Radar },
  insufficient_evidence: { label: "Insufficient evidence", text: "text-zinc-300", ring: "border-zinc-500/40", bg: "bg-zinc-500/10", icon: ShieldQuestion },
};

export function RiskBadge({ level, finished = false }: { level: RiskLevel | null; finished?: boolean }) {
  if (!level) return <Badge variant="outline" className="text-muted-foreground">{finished ? "Not rated" : "Pending"}</Badge>;
  const style = RISK_STYLE[level];
  return <Badge variant="outline" className={cn(style.ring, style.text, style.bg)}>{style.label}</Badge>;
}

const STRENGTH: Record<Signal["strength"], string> = {
  strong: "border-red-500/40 text-red-400",
  moderate: "border-amber-500/40 text-amber-400",
  weak: "border-sky-500/40 text-sky-400",
};

/** The investigator's original upload, so the extracted text can be checked against what was submitted. */
function EvidencePreview({ evidence }: { evidence: NonNullable<Job["evidence"]> }) {
  const label: Record<string, string> = { image: "Screenshot", audio: "Call recording", pdf: "PDF document", email_file: "Email file" };
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base"><FileSearch className="size-4 text-primary" aria-hidden="true" /> Original evidence</CardTitle>
        <CardDescription>
          {label[evidence.kind] ?? "Uploaded file"} exactly as submitted. Only you and administrators can open it; each view is recorded in the audit log.
        </CardDescription>
      </CardHeader>
      <CardContent>
        {evidence.kind === "image" ? (
          <a href={evidence.url} target="_blank" rel="noopener noreferrer" aria-label="Open the original screenshot in a new tab">
            {/* A plain <img>: the picture needs this browser's session cookie, which the Next.js image optimiser would not forward. */}
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={evidence.url} alt="The uploaded screenshot" className="max-h-72 w-auto rounded-lg border border-border bg-black/40" />
          </a>
        ) : evidence.kind === "audio" ? (
          <audio controls preload="none" src={evidence.url} className="w-full" aria-label="The uploaded call recording" />
        ) : (
          <a
            href={evidence.url}
            download
            className="inline-flex items-center gap-2 rounded-lg border border-border px-3 py-2 text-sm text-foreground transition-colors hover:bg-secondary/60"
          >
            <Download className="size-4" aria-hidden="true" /> Download the original file
          </a>
        )}
      </CardContent>
    </Card>
  );
}

const KIND_LABEL: Record<string, string> = {
  message: "Message", url: "URL", email: "Email", transcript: "Call transcript",
};

function isOutput(value: unknown): value is ModelOutput {
  return typeof value === "object" && value !== null && Array.isArray((value as ModelOutput).predictions);
}

/** Flatten the pipeline's component tree into rows of (name, label, score). */
function modelRows(components: Record<string, unknown> | undefined) {
  const rows: { name: string; label: string; score: number; version?: string }[] = [];
  const add = (name: string, output: ModelOutput) => {
    output.predictions.forEach((p, index) => {
      const score = p.scores?.[p.label];
      if (typeof score !== "number") return;
      rows.push({ name: output.predictions.length > 1 ? `${name} #${index + 1}` : name, label: p.label, score, version: output.model_version });
    });
  };
  for (const [key, value] of Object.entries(components ?? {})) {
    if (isOutput(value)) add(key.replace(/_/g, " "), value);
    else if (typeof value === "object" && value !== null) {
      for (const [inner, innerValue] of Object.entries(value as Record<string, unknown>)) {
        if (isOutput(innerValue)) add(`${key.replace(/_/g, " ")}: ${inner.replace(/_/g, " ")}`, innerValue);
      }
    }
  }
  return rows;
}

function languageText(result: AnalysisResult): string | null {
  const first = result.language_identification?.predictions?.[0];
  if (!first) return null;
  if (first.status === "uncertain" || !first.language) return "Uncertain";
  const names: Record<string, string> = { en: "English", hi: "Hindi", gu: "Gujarati" };
  return names[first.language] ?? first.language.toUpperCase();
}

export function ResultDossier({ job }: { job: Job }) {
  const result = job.result;
  if (!result) {
    return (
      <Card>
        <CardContent className="py-10 text-center text-sm text-muted-foreground">
          {job.status === "failed"
            ? `Analysis could not be completed${job.error ? ` (${job.error})` : ""}. The submitted evidence is kept; submit it again to retry.`
            : "Analysis is still running."}
        </CardContent>
      </Card>
    );
  }

  const risk = result.risk_assessment;
  const style = RISK_STYLE[risk.risk_level];
  const RiskIcon = style.icon;
  const rows = modelRows(result.components);
  const indicators = result.observed_indicators ?? [];
  const language = languageText(result);
  const sources = result.reputation?.sources ?? {};
  const copyAll = [
    `Satark research assessment — ${style.label}`,
    ...risk.reasons.map((r) => `- ${r}`),
    ...(indicators.length ? ["Indicators:", ...indicators.map((i) => `${i.type}: ${i.value}`)] : []),
    "Limitations:", ...risk.limitations.map((l) => `- ${l}`),
  ].join("\n");

  return (
    <div className="space-y-6">
      {/* Verdict */}
      <div className={cn("rounded-xl border p-5 md:p-6 backdrop-blur-sm", style.ring, style.bg)}>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex items-center gap-4">
            <div className={cn("grid size-14 place-items-center rounded-xl border", style.ring)}>
              <RiskIcon className={cn("size-7", style.text)} />
            </div>
            <div>
              <p className="font-mono text-[10px] uppercase tracking-[0.25em] text-muted-foreground">Research assessment</p>
              <h2 className={cn("text-2xl font-bold tracking-tight", style.text)}>{style.label}</h2>
              <div className="mt-2 flex flex-wrap items-center gap-2">
                <Badge variant="outline">{KIND_LABEL[result.kind] ?? result.kind}</Badge>
                {language && <Badge variant="outline" className="gap-1"><Languages /> {language}</Badge>}
                <Badge variant="outline" className="gap-1 border-amber-500/40 text-amber-400"><Info /> Human review required</Badge>
              </div>
            </div>
          </div>
          <CopyButton content={copyAll} label="Copy summary" variant="outline" />
        </div>
        <p className="mt-4 max-w-3xl text-xs leading-relaxed text-muted-foreground">{result.safety_notice}</p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Why */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base"><Sparkles className="size-4 text-primary" /> Why this rating</CardTitle>
            <CardDescription>Each reason links to the component that produced it.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {risk.signals.length === 0 ? (
              <p className="text-sm text-muted-foreground">{risk.reasons[0]}</p>
            ) : (
              risk.signals.map((signal) => (
                <div key={signal.code} className="flex items-start justify-between gap-3 text-sm">
                  <span className="text-foreground">{signal.text}</span>
                  <span className="flex shrink-0 items-center gap-1.5">
                    <Badge variant="outline" className="font-mono text-[10px] uppercase">{signal.source}</Badge>
                    <Badge variant="outline" className={cn("font-mono text-[10px] uppercase", STRENGTH[signal.strength])}>{signal.strength}</Badge>
                  </span>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        {/* Indicators */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base"><Fingerprint className="size-4 text-primary" /> Extracted indicators</CardTitle>
            <CardDescription>URLs, emails, phone numbers and payment handles found in the evidence.</CardDescription>
          </CardHeader>
          <CardContent>
            {indicators.length === 0 ? (
              <p className="text-sm text-muted-foreground">No indicators were extracted.</p>
            ) : (
              <ul className="space-y-2">
                {indicators.map((item, index) => (
                  <li key={`${item.type}-${item.value}-${index}`} className="flex items-center justify-between gap-2 rounded-lg border border-border bg-secondary/40 px-3 py-2">
                    <span className="min-w-0">
                      <span className="mr-2 font-mono text-[10px] uppercase text-primary">{item.type}</span>
                      <span className="break-all font-mono text-xs text-foreground">{item.value}</span>
                    </span>
                    <CopyButton content={item.value} label="" copiedLabel="" />
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>

      {job.evidence && <EvidencePreview evidence={job.evidence} />}

      {result.media?.qr && <QrPanel qr={result.media.qr} />}
      {result.media?.headers && <HeadersPanel headers={result.media.headers} />}
      {result.network_checks && <NetworkPanel checks={result.network_checks} />}

      {/* Extracted text for uploaded files */}
      {result.media && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base"><FileSearch className="size-4 text-primary" /> Extracted text</CardTitle>
            <CardDescription>
              Read from {result.media.file_name ? "the uploaded file" : "the evidence"} by {result.media.method.replace(/_/g, " ")}. Check it against the original: reading errors change the result.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <pre className="max-h-64 overflow-auto whitespace-pre-wrap break-words rounded-lg border border-border bg-secondary/40 p-3 font-mono text-xs">{result.media.text}</pre>
            {result.media.file_sha256 && (
              <p className="mt-2 break-all font-mono text-[10px] text-muted-foreground">SHA-256 {result.media.file_sha256}</p>
            )}
          </CardContent>
        </Card>
      )}

      {/* Model output */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base"><ListChecks className="size-4 text-primary" /> Model output</CardTitle>
          <CardDescription>Uncalibrated research-model scores. They are not probabilities of fraud.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {rows.length === 0 && <p className="text-sm text-muted-foreground">No model output.</p>}
          {rows.map((row) => (
            <div key={`${row.name}-${row.label}`} className="space-y-1.5">
              <div className="flex items-center justify-between text-sm">
                <span className="capitalize text-foreground">{row.name}</span>
                <span className="font-mono text-xs text-muted-foreground">{row.label} · {(row.score * 100).toFixed(1)}%</span>
              </div>
              <Progress value={row.score * 100} className="h-1.5" />
              {row.version && <p className="font-mono text-[10px] text-muted-foreground/70">model {row.version}</p>}
            </div>
          ))}
        </CardContent>
      </Card>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Reputation */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base"><Globe2 className="size-4 text-primary" /> Reputation feeds</CardTitle>
            <CardDescription>No match is never evidence that something is safe.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            {Object.keys(sources).length === 0 && <p className="text-muted-foreground">No feed information.</p>}
            {Object.entries(sources).map(([name, info]) => (
              <div key={name} className="flex items-center justify-between gap-3">
                <span className="capitalize text-foreground">{name}</span>
                <span className="text-right text-xs text-muted-foreground">
                  {info.status.replace(/_/g, " ")}{info.freshness ? ` · freshness ${info.freshness}` : ""}
                </span>
              </div>
            ))}
          </CardContent>
        </Card>

        {/* Limitations */}
        <Card className="border-amber-500/20">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base"><AlertTriangle className="size-4 text-amber-400" /> Limitations</CardTitle>
            <CardDescription>What this assessment did not or could not establish.</CardDescription>
          </CardHeader>
          <CardContent>
            <ul className="list-disc space-y-1.5 pl-5 text-sm text-muted-foreground">
              {risk.limitations.map((limit) => <li key={limit}>{limit}</li>)}
            </ul>
          </CardContent>
        </Card>
      </div>

      <AnalystPanel jobId={job.id} hasEvidenceFile={!!job.evidence} />

      {result.warnings.length > 0 && (
        <details className="rounded-xl border border-border bg-card px-5 py-3 text-sm">
          <summary className="cursor-pointer font-medium text-foreground">Pipeline notes ({result.warnings.length})</summary>
          <ul className="mt-3 list-disc space-y-1.5 pl-5 text-muted-foreground">
            {result.warnings.map((warning) => <li key={warning}>{warning}</li>)}
          </ul>
        </details>
      )}

      <p className="flex flex-wrap items-center gap-x-4 gap-y-1 font-mono text-[10px] text-muted-foreground">
        <span className="flex items-center gap-1"><CheckCircle2 className="size-3" /> Job {job.id}</span>
        <span>Submitted {formatTime(job.created_at)}</span>
        <span>Finished {formatTime(job.finished_at)}</span>
        <span>Attempts {job.attempts}</span>
      </p>
      {job.device_event && (
        <p className="rounded-lg border border-border bg-muted/20 px-3 py-2 text-xs text-muted-foreground">
          Phone event{job.device_event.source_app ? ` from ${job.device_event.source_app}` : ""}
          {job.device_event.detection_latency_ms != null ? ` · detected in ${job.device_event.detection_latency_ms} ms` : ""}
          {job.device_event.event_id ? ` · event ${job.device_event.event_id.slice(0, 8)}` : ""}
        </p>
      )}
    </div>
  );
}
