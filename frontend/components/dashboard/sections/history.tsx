"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { ListSkeleton } from "@/components/ui/skeleton";
import { ChevronRight, RefreshCw, ScanSearch, Search } from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { RiskBadge } from "@/components/dashboard/result-dossier";
import { IncidentDossier } from "@/components/dashboard/incident-dossier";
import { useAuth } from "@/lib/auth";
import { api, type DecisionValue, type JobStatus, type JobSummary, type RiskLevel } from "@/lib/api";
import { cn, formatTime } from "@/lib/utils";

const KIND_LABEL: Record<string, string> = {
  message: "Message", url: "URL", email: "Email", transcript: "Transcript",
  image: "Screenshot", pdf: "PDF", email_file: "Email file", audio: "Call audio",
};
const SOURCE_LABEL: Record<string, string> = { android: "Phone app", extension: "Extension", web: "Web check", analyst: "Staff" };
const DECISION_LABEL: Record<DecisionValue, string> = {
  confirmed_fraud: "Confirmed fraud", suspicious: "Suspicious", not_fraud: "Not fraud", needs_more_information: "Needs info",
};
const DECISION_STYLE: Record<DecisionValue, string> = {
  confirmed_fraud: "border-red-500/40 text-red-300", suspicious: "border-amber-500/40 text-amber-300",
  not_fraud: "border-emerald-500/40 text-emerald-300", needs_more_information: "border-sky-500/40 text-sky-300",
};
const FILTERS: { value: RiskLevel | "all"; label: string }[] = [
  { value: "all", label: "All" },
  { value: "high", label: "High" },
  { value: "medium", label: "Medium" },
  { value: "low", label: "Low" },
  { value: "insufficient_evidence", label: "Insufficient evidence" },
];
const STATUS_STYLE: Record<JobStatus, string> = {
  queued: "text-zinc-300", running: "text-cyan-300", succeeded: "text-primary", failed: "text-red-400",
};

/** Incident Explorer: every assessment, searchable and filterable; a click opens a quick-look dossier. */
export const HistorySection = React.memo(function HistorySection() {
  const { user } = useAuth();
  const [jobs, setJobs] = useState<JobSummary[] | null>(null);
  const [filter, setFilter] = useState<RiskLevel | "all">("all");
  const [source, setSource] = useState("all");
  const [pending, setPending] = useState(false);
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const load = useCallback(async (quiet = false) => {
    if (!quiet) setLoading(true);
    try {
      setJobs(await api.jobs(200));
    } catch (error) {
      if (!quiet) toast.error(error instanceof Error ? error.message : "Could not load case history.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  // Keep unfinished jobs fresh without a manual refresh.
  const hasUnfinished = jobs?.some((j) => j.status === "queued" || j.status === "running") ?? false;
  useEffect(() => {
    if (!hasUnfinished) return;
    const timer = setInterval(() => void load(true), 4000);
    return () => clearInterval(timer);
  }, [hasUnfinished, load]);

  const sources = useMemo(() => Array.from(new Set((jobs ?? []).map((j) => j.source ?? "analyst"))), [jobs]);
  const shown = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (jobs ?? []).filter((j) =>
      (filter === "all" || j.risk_level === filter) &&
      (source === "all" || (j.source ?? "analyst") === source) &&
      (!pending || !j.decision) &&
      (!q || [j.scam_type, j.owner, j.kind, j.id, j.decision].some((v) => v?.toLowerCase().includes(q))));
  }, [jobs, filter, source, pending, query]);
  const isAdmin = user?.role === "admin";
  const finished = (j: JobSummary) => j.status !== "queued" && j.status !== "running";

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold text-foreground">Incident Explorer</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            {isAdmin ? "Every investigator's assessments." : "Your assessments."} Select a row for a quick-look dossier.
            {jobs ? ` Showing ${shown.length} of ${jobs.length}.` : ""}
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={() => void load()} disabled={loading}>
          <RefreshCw className={cn("mr-2 size-3.5", loading && "animate-spin")} /> Refresh
        </Button>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <div className="relative min-w-[14rem] flex-1">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 size-3.5 -translate-y-1/2 text-muted-foreground" aria-hidden="true" />
          <input aria-label="Search by scam type, investigator, kind or decision" value={query} onChange={(e) => setQuery(e.target.value)} maxLength={80}
            placeholder="Search scam type, investigator, decision" className="h-9 w-full rounded-md border border-input bg-background pl-8 pr-3 text-sm" />
        </div>
        <select aria-label="Source" value={source} onChange={(e) => setSource(e.target.value)} className="h-9 rounded-md border border-input bg-background px-2 text-sm">
          <option value="all">All sources</option>
          {sources.map((s) => <option key={s} value={s}>{SOURCE_LABEL[s] ?? s}</option>)}
        </select>
        <button onClick={() => setPending((p) => !p)} aria-pressed={pending}
          className={cn("h-9 rounded-md border px-3 text-xs transition-colors", pending ? "border-primary/60 bg-primary/10 text-primary" : "border-border text-muted-foreground hover:bg-secondary/60")}>
          Not yet reviewed
        </button>
      </div>

      <div className="flex flex-wrap gap-2">
        {FILTERS.map(({ value, label }) => (
          <button
            key={value}
            onClick={() => setFilter(value)}
            aria-pressed={filter === value}
            className={cn(
              "rounded-lg border px-3 py-1.5 text-xs transition-colors",
              filter === value
                ? "border-primary/60 bg-primary/10 text-primary"
                : "border-border text-muted-foreground hover:bg-secondary/60 hover:text-foreground",
            )}
          >
            {label}
          </button>
        ))}
      </div>

      <Card>
        <CardContent className="p-0">
          {jobs === null ? (
            <ListSkeleton />
          ) : shown.length === 0 ? (
            <div className="flex flex-col items-center gap-3 py-16 text-center">
              <ScanSearch className="size-10 text-primary/70" />
              <p className="text-sm text-muted-foreground">
                {jobs.length === 0 ? "No assessments yet." : "No assessments match these filters."}
              </p>
              {jobs.length === 0 && (
                <Button asChild size="sm"><Link href="/analyze">Analyse evidence</Link></Button>
              )}
            </div>
          ) : (
            <>
            {/* Phones: one tappable card per assessment (a wide table does not fit). */}
            <ul className="divide-y divide-border sm:hidden">
              {shown.map((job) => (
                <li key={job.id}>
                  <button type="button" onClick={() => setOpen(job.id)} className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left active:bg-secondary/60">
                    <span className="min-w-0 space-y-1.5">
                      <span className="flex items-center gap-2">
                        <Badge variant="outline">{KIND_LABEL[job.kind ?? ""] ?? job.kind ?? "—"}</Badge>
                        <span className={cn("font-mono text-[10px] uppercase tracking-wider", STATUS_STYLE[job.status])}>{job.status}</span>
                      </span>
                      <span className="block truncate text-xs text-foreground">{job.scam_type ?? "Not classified"}</span>
                      <span className="block font-mono text-xs text-muted-foreground">{formatTime(job.created_at)}</span>
                    </span>
                    <span className="flex shrink-0 items-center gap-2">
                      <RiskBadge level={job.risk_level} finished={finished(job)} />
                      <ChevronRight className="size-4 text-muted-foreground" aria-hidden="true" />
                      <span className="sr-only">Open assessment</span>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
            <Table className="hidden sm:table">
              <TableHeader>
                <TableRow>
                  <TableHead>Submitted</TableHead>
                  <TableHead>Source</TableHead>
                  <TableHead>Evidence</TableHead>
                  <TableHead>Scam type</TableHead>
                  <TableHead>Rating</TableHead>
                  <TableHead>Links / numbers</TableHead>
                  <TableHead>Analyst</TableHead>
                  {isAdmin && <TableHead>Investigator</TableHead>}
                  <TableHead className="text-right" />
                </TableRow>
              </TableHeader>
              <TableBody>
                {shown.map((job) => (
                  <TableRow key={job.id} className="cursor-pointer" onClick={() => setOpen(job.id)}>
                    <TableCell className="font-mono text-xs">{formatTime(job.created_at)}</TableCell>
                    <TableCell className="text-xs text-muted-foreground">{SOURCE_LABEL[job.source ?? "analyst"] ?? job.source}</TableCell>
                    <TableCell><Badge variant="outline">{KIND_LABEL[job.kind ?? ""] ?? job.kind ?? "—"}</Badge></TableCell>
                    <TableCell className="max-w-[12rem] truncate text-xs" title={job.scam_type ?? undefined}>{job.scam_type ?? "—"}</TableCell>
                    <TableCell><RiskBadge level={job.risk_level} finished={finished(job)} /></TableCell>
                    <TableCell className="font-mono text-xs">{job.indicator_count ?? 0}</TableCell>
                    <TableCell>
                      {job.decision ? <Badge variant="outline" className={DECISION_STYLE[job.decision]}>{DECISION_LABEL[job.decision]}</Badge> : <span className="text-xs text-muted-foreground">Not yet</span>}
                    </TableCell>
                    {isAdmin && <TableCell className="font-mono text-xs">{job.owner ?? "—"}</TableCell>}
                    <TableCell className="text-right">
                      <Button asChild variant="ghost" size="sm" onClick={(e) => e.stopPropagation()}><Link href={`/history/${job.id}`}>Full</Link></Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
            </>
          )}
        </CardContent>
      </Card>
      <IncidentDossier jobId={open} onClose={() => setOpen(null)} />
    </div>
  );
});
