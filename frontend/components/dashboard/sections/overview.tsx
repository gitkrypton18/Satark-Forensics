"use client";

import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { ArrowRight, CheckCircle2, ClipboardList, Hourglass, ScanSearch, ShieldAlert, TriangleAlert } from "lucide-react";
import { FlipKpiCard } from "@/components/ui/flip-card";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Button } from "@/components/ui/button";
import { PublicUsageCard } from "@/components/dashboard/public-usage";
import { RiskBadge, RISK_STYLE } from "@/components/dashboard/result-dossier";
import { useAuth } from "@/lib/auth";
import { api, type JobSummary, type RiskLevel } from "@/lib/api";
import { cn, formatTime } from "@/lib/utils";

const ORDER: RiskLevel[] = ["high", "medium", "low", "insufficient_evidence"];
const BAR: Record<RiskLevel, string> = {
  high: "[&>div]:bg-red-500", medium: "[&>div]:bg-amber-500", low: "[&>div]:bg-sky-500", insufficient_evidence: "[&>div]:bg-zinc-500",
};
const KIND_LABEL: Record<string, string> = {
  message: "Message", url: "URL", email: "Email", transcript: "Transcript",
  image: "Screenshot", pdf: "PDF", email_file: "Email file", audio: "Call audio",
};

export const OverviewSection = React.memo(function OverviewSection() {
  const { user } = useAuth();
  const [jobs, setJobs] = useState<JobSummary[] | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    api.jobs(200).then(setJobs).catch(() => setFailed(true));
  }, []);

  const stats = useMemo(() => {
    const list = jobs ?? [];
    const counts: Record<RiskLevel, number> = { high: 0, medium: 0, low: 0, insufficient_evidence: 0 };
    list.forEach((j) => { if (j.risk_level) counts[j.risk_level] += 1; });
    const assessed = ORDER.reduce((sum, level) => sum + counts[level], 0);
    const inProgress = list.filter((j) => j.status === "queued" || j.status === "running").length;
    const errors = list.filter((j) => j.status === "failed").length;
    const byKind: Record<string, number> = {};
    list.forEach((j) => { if (j.kind) byKind[j.kind] = (byKind[j.kind] ?? 0) + 1; });
    return { counts, assessed, inProgress, errors, byKind, total: list.length };
  }, [jobs]);

  const loading = jobs === null && !failed;
  const show = (n: number) => (loading ? "..." : failed ? "—" : n.toLocaleString());

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold text-foreground">Welcome, {user?.username}</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          {user?.role === "admin" ? "All investigators' assessments" : "Your assessments"} at a glance. Ratings are research outputs, not verdicts.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <FlipKpiCard
          data={{
            title: "Assessments", value: show(stats.assessed), change: `${stats.total} submissions`, changeType: "neutral",
            icon: ClipboardList, delay: 0, accent: "#34d399",
            details: [
              { label: "Completed", value: String(stats.assessed) },
              { label: "In progress", value: String(stats.inProgress) },
              { label: "Failed", value: String(stats.errors) },
            ],
            copyText: `Satark KPI: Assessments\nCompleted: ${stats.assessed}\nIn progress: ${stats.inProgress}\nFailed: ${stats.errors}`,
          }}
        />
        <FlipKpiCard
          data={{
            title: "High Risk Signals", value: show(stats.counts.high), change: "needs review first", changeType: "negative",
            icon: ShieldAlert, delay: 1, accent: "#f43f5e",
            details: [
              { label: "High", value: String(stats.counts.high) },
              { label: "Medium", value: String(stats.counts.medium) },
              { label: "Low", value: String(stats.counts.low) },
            ],
            copyText: `Satark KPI: High risk signals\nHigh: ${stats.counts.high}\nMedium: ${stats.counts.medium}\nLow: ${stats.counts.low}`,
          }}
        />
        <FlipKpiCard
          data={{
            title: "Insufficient Evidence", value: show(stats.counts.insufficient_evidence), change: "not the same as safe", changeType: "neutral",
            icon: TriangleAlert, delay: 2, accent: "#a1a1aa",
            details: [
              { label: "Insufficient evidence", value: String(stats.counts.insufficient_evidence) },
              { label: "Meaning", value: "No risk signals found" },
            ],
            copyText: `Satark KPI: Insufficient evidence\nCount: ${stats.counts.insufficient_evidence}\nNo signals is not evidence of safety.`,
          }}
        />
        <FlipKpiCard
          data={{
            title: "In Progress", value: show(stats.inProgress), change: stats.errors ? `${stats.errors} failed` : "all running normally", changeType: stats.errors ? "negative" : "neutral",
            icon: Hourglass, delay: 3, accent: "#38bdf8",
            details: [
              { label: "Queued or running", value: String(stats.inProgress) },
              { label: "Failed", value: String(stats.errors) },
            ],
            copyText: `Satark KPI: In progress\nActive: ${stats.inProgress}\nFailed: ${stats.errors}`,
          }}
        />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="text-base">Risk distribution</CardTitle>
            <CardDescription>Completed assessments by rating.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {stats.assessed === 0 && !loading && <p className="text-sm text-muted-foreground">Nothing has been assessed yet.</p>}
            {ORDER.map((level) => {
              const share = stats.assessed ? (stats.counts[level] / stats.assessed) * 100 : 0;
              return (
                <div key={level} className="space-y-1.5">
                  <div className="flex items-center justify-between text-sm">
                    <span className={cn("font-medium", RISK_STYLE[level].text)}>{RISK_STYLE[level].label}</span>
                    <span className="font-mono text-xs text-muted-foreground">{stats.counts[level]} · {share.toFixed(0)}%</span>
                  </div>
                  <Progress value={share} className={cn("h-2", BAR[level])} />
                </div>
              );
            })}
          </CardContent>
        </Card>

        <Card className="border-primary/30">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base"><ScanSearch className="size-4 text-primary" /> New assessment</CardTitle>
            <CardDescription>Messages, links, emails, screenshots, PDFs and call recordings.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <Button asChild className="w-full bg-primary text-primary-foreground hover:bg-primary/90">
              <Link href="/analyze">Analyse evidence <ArrowRight className="size-4" /></Link>
            </Button>
            <div className="space-y-1.5 text-xs text-muted-foreground">
              {Object.entries(stats.byKind).map(([kind, n]) => (
                <div key={kind} className="flex justify-between"><span>{KIND_LABEL[kind] ?? kind}</span><span className="font-mono text-foreground">{n}</span></div>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <div>
            <CardTitle className="text-base">Recent activity</CardTitle>
            <CardDescription>The latest submissions.</CardDescription>
          </div>
          <Button asChild variant="ghost" size="sm"><Link href="/history">View all</Link></Button>
        </CardHeader>
        <CardContent className="space-y-2">
          {failed && <p className="text-sm text-red-400">Could not load activity. Check that the backend is running.</p>}
          {!failed && (jobs ?? []).slice(0, 6).map((job) => (
            <Link
              key={job.id}
              href={`/history/${job.id}`}
              className="flex items-center justify-between gap-3 rounded-lg border border-border px-3 py-2 text-sm transition-colors hover:bg-secondary/50"
            >
              <span className="flex items-center gap-3">
                <CheckCircle2 className="size-4 text-muted-foreground" />
                <span className="text-foreground">{KIND_LABEL[job.kind ?? ""] ?? job.kind ?? "Evidence"}</span>
                <span className="font-mono text-xs text-muted-foreground">{formatTime(job.created_at)}</span>
              </span>
              <RiskBadge level={job.risk_level} finished={job.status !== "queued" && job.status !== "running"} />
            </Link>
          ))}
          {!failed && jobs && jobs.length === 0 && <p className="text-sm text-muted-foreground">No submissions yet.</p>}
        </CardContent>
      </Card>

      {user?.role === "admin" && <PublicUsageCard />}
    </div>
  );
});
