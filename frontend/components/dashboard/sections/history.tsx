"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { ChevronRight, Loader2, RefreshCw, ScanSearch } from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { RiskBadge } from "@/components/dashboard/result-dossier";
import { useAuth } from "@/lib/auth";
import { api, type JobStatus, type JobSummary, type RiskLevel } from "@/lib/api";
import { cn, formatTime } from "@/lib/utils";

const KIND_LABEL: Record<string, string> = {
  message: "Message", url: "URL", email: "Email", transcript: "Transcript",
  image: "Screenshot", pdf: "PDF", email_file: "Email file", audio: "Call audio",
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

export const HistorySection = React.memo(function HistorySection() {
  const { user } = useAuth();
  const [jobs, setJobs] = useState<JobSummary[] | null>(null);
  const [filter, setFilter] = useState<RiskLevel | "all">("all");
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

  const shown = useMemo(
    () => (jobs ?? []).filter((j) => filter === "all" || j.risk_level === filter),
    [jobs, filter],
  );
  const isAdmin = user?.role === "admin";

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold text-foreground">Case History</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            {isAdmin ? "Every investigator's assessments." : "Your assessments."} Open one to see the full dossier.
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={() => void load()} disabled={loading}>
          <RefreshCw className={cn("mr-2 size-3.5", loading && "animate-spin")} /> Refresh
        </Button>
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
            <div className="flex items-center justify-center gap-2 py-16 text-sm text-muted-foreground">
              <Loader2 className="size-4 animate-spin" /> Loading…
            </div>
          ) : shown.length === 0 ? (
            <div className="flex flex-col items-center gap-3 py-16 text-center">
              <ScanSearch className="size-10 text-primary/70" />
              <p className="text-sm text-muted-foreground">
                {jobs.length === 0 ? "No assessments yet." : "No assessments match this filter."}
              </p>
              {jobs.length === 0 && (
                <Button asChild size="sm"><Link href="/analyze">Analyse evidence</Link></Button>
              )}
            </div>
          ) : (
            <>
            {/* Phones: one tappable card per assessment (a six-column table does not fit). */}
            <ul className="divide-y divide-border sm:hidden">
              {shown.map((job) => (
                <li key={job.id}>
                  <Link href={`/history/${job.id}`} className="flex items-center justify-between gap-3 px-4 py-3 active:bg-secondary/60">
                    <span className="min-w-0 space-y-1.5">
                      <span className="flex items-center gap-2">
                        <Badge variant="outline">{KIND_LABEL[job.kind ?? ""] ?? job.kind ?? "—"}</Badge>
                        <span className={cn("font-mono text-[10px] uppercase tracking-wider", STATUS_STYLE[job.status])}>{job.status}</span>
                      </span>
                      <span className="block font-mono text-xs text-muted-foreground">{formatTime(job.created_at)}</span>
                    </span>
                    <span className="flex shrink-0 items-center gap-2">
                      <RiskBadge level={job.risk_level} finished={job.status !== "queued" && job.status !== "running"} />
                      <ChevronRight className="size-4 text-muted-foreground" aria-hidden="true" />
                      <span className="sr-only">Open assessment</span>
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
            <Table className="hidden sm:table">
              <TableHeader>
                <TableRow>
                  <TableHead>Submitted</TableHead>
                  <TableHead>Evidence</TableHead>
                  <TableHead>Assessment</TableHead>
                  <TableHead>Status</TableHead>
                  {isAdmin && <TableHead>Investigator</TableHead>}
                  <TableHead className="text-right" />
                </TableRow>
              </TableHeader>
              <TableBody>
                {shown.map((job) => (
                  <TableRow key={job.id}>
                    <TableCell className="font-mono text-xs">{formatTime(job.created_at)}</TableCell>
                    <TableCell><Badge variant="outline">{KIND_LABEL[job.kind ?? ""] ?? job.kind ?? "—"}</Badge></TableCell>
                    <TableCell><RiskBadge level={job.risk_level} finished={job.status !== "queued" && job.status !== "running"} /></TableCell>
                    <TableCell className={cn("text-xs uppercase tracking-wider font-mono", STATUS_STYLE[job.status])}>{job.status}</TableCell>
                    {isAdmin && <TableCell className="font-mono text-xs">{job.owner ?? "—"}</TableCell>}
                    <TableCell className="text-right">
                      <Button asChild variant="ghost" size="sm"><Link href={`/history/${job.id}`}>Open</Link></Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
});
