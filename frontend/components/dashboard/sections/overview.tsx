"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, BadgeCheck, CheckCircle2, FolderOpen, GitFork, Inbox, Link2, ScanSearch, ShieldAlert } from "lucide-react";
import { FlipKpiCard } from "@/components/ui/flip-card";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { PublicUsageCard } from "@/components/dashboard/public-usage";
import { RiskBadge } from "@/components/dashboard/result-dossier";
import { CampaignCard } from "@/components/dashboard/campaign-card";
import { Donut, HBars, Heatmap, LEVEL_COLOR, LEVEL_LABEL, StackedTrend, levelLegend } from "@/components/charts/charts";
import { useAuth } from "@/lib/auth";
import { api, type InsightOverview, type JobSummary, type RiskLevel } from "@/lib/api";
import { formatTime } from "@/lib/utils";

const LEVELS: RiskLevel[] = ["high", "medium", "low", "insufficient_evidence"];
const KIND_LABEL: Record<string, string> = {
  message: "Message", url: "URL", email: "Email", transcript: "Transcript",
  image: "Screenshot", pdf: "PDF", email_file: "Email file", audio: "Call audio",
};
const SOURCE_LABEL: Record<string, string> = { android: "Phone app", extension: "Browser extension", web: "Public web check", analyst: "Entered by staff" };

export const OverviewSection = React.memo(function OverviewSection() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const [data, setData] = useState<InsightOverview | null>(null);
  const [recent, setRecent] = useState<JobSummary[]>([]);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!user) return;
    api.insightOverview(isAdmin ? "all" : "mine").then(setData).catch(() => setFailed(true));
    api.jobs(8).then(setRecent).catch(() => undefined);
  }, [user, isAdmin]);

  const k = data?.kpis;
  const show = (n: number | null | undefined) => (failed ? "—" : n === null || n === undefined ? "..." : n.toLocaleString());
  const assessed = k ? LEVELS.reduce((s, l) => s + k.by_level[l], 0) : 0;
  const last7 = data?.trend.slice(-7).reduce((s, d) => s + LEVELS.reduce((a, l) => a + d[l], 0), 0) ?? 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold text-foreground">Command centre</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            {isAdmin ? "All investigators' assessments and citizen reports" : "Your assessments"}, last {data?.period_days ?? 30} days. Ratings are research outputs, not verdicts.
          </p>
        </div>
        <div className="flex gap-2">
          <Button asChild variant="outline" size="sm"><Link href="/insights">Intelligence reports</Link></Button>
          <Button asChild size="sm" className="bg-primary text-primary-foreground hover:bg-primary/90"><Link href="/analyze">Check evidence <ArrowRight className="size-4" /></Link></Button>
        </div>
      </div>

      {failed && <p className="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-300">Could not load the overview. Check that the backend is running.</p>}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <FlipKpiCard data={{
          title: "Assessments", value: show(k?.analyses), change: `${last7} in the last 7 days`, changeType: "neutral",
          icon: ScanSearch, delay: 0, accent: "#34d399",
          details: [
            { label: "Completed", value: String(assessed) },
            { label: "In progress", value: String(k?.in_progress ?? 0) },
            { label: "Reviewed by an analyst", value: String(k?.decided ?? 0) },
          ],
          copyText: `Satark KPI: Assessments\nCompleted: ${assessed}\nIn progress: ${k?.in_progress ?? 0}`,
        }} />
        <FlipKpiCard data={{
          title: "High Risk Signals", value: show(k?.by_level.high), change: "needs review first", changeType: "negative",
          icon: ShieldAlert, delay: 1, accent: "#f43f5e",
          details: LEVELS.map((l) => ({ label: LEVEL_LABEL[l], value: String(k?.by_level[l] ?? 0) })),
          copyText: `Satark KPI: High risk signals\nHigh: ${k?.by_level.high ?? 0}\nMedium: ${k?.by_level.medium ?? 0}`,
        }} />
        <FlipKpiCard data={{
          title: "Reused Indicators", value: show(k?.reused_indicators), change: "seen in 2+ analyses", changeType: "neutral",
          icon: Link2, delay: 2, accent: "#38bdf8",
          details: [
            { label: "Proposed groups", value: String(data?.campaigns.length ?? 0) },
            { label: "Meaning", value: "Reuse, not attribution" },
          ],
          copyText: `Satark KPI: Reused indicators\nCount: ${k?.reused_indicators ?? 0}\nReuse shows a link, not who is behind it.`,
        }} />
        <FlipKpiCard data={{
          title: isAdmin ? "New Citizen Reports" : "Open Cases", value: show(isAdmin ? k?.reports_new : k?.open_cases),
          change: isAdmin ? `${data?.reports?.total ?? 0} reports in all` : `${k?.confirmed_fraud ?? 0} confirmed by analysts`, changeType: "neutral",
          icon: isAdmin ? Inbox : FolderOpen, delay: 3, accent: "#a78bfa",
          details: [
            { label: "Open cases", value: String(k?.open_cases ?? 0) },
            { label: "Confirmed by analysts", value: String(k?.confirmed_fraud ?? 0) },
            ...(isAdmin ? [{ label: "Reports with a stated loss", value: String(data?.reports?.reporting_a_loss ?? 0) }] : []),
          ],
          copyText: `Satark KPI: ${isAdmin ? "New citizen reports" : "Open cases"}`,
        }} />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="text-base">Assessments per day</CardTitle>
            <CardDescription>Every completed assessment in the last {data?.period_days ?? 30} days, by rating.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {data ? <StackedTrend data={data.trend} /> : <div className="h-[220px] animate-pulse rounded-lg bg-secondary/50" />}
            {levelLegend()}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Ratings</CardTitle>
            <CardDescription>Share of all assessments. Insufficient evidence is not the same as safe.</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col items-center gap-3">
            <Donut size={150} centre={{ top: String(assessed), bottom: "assessments" }}
              parts={LEVELS.map((l) => ({ label: LEVEL_LABEL[l], value: k?.by_level[l] ?? 0, color: LEVEL_COLOR[l] }))} />
            <ul className="w-full space-y-1 text-xs">
              {LEVELS.map((l) => (
                <li key={l} className="flex justify-between"><span className="flex items-center gap-1.5 text-muted-foreground"><span className="size-2 rounded-sm" style={{ background: LEVEL_COLOR[l] }} />{LEVEL_LABEL[l]}</span>
                  <span className="font-mono text-foreground">{k?.by_level[l] ?? 0}</span></li>
              ))}
            </ul>
          </CardContent>
        </Card>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Scam types</CardTitle>
            <CardDescription>What the message classifier named; the dark part is rated high.</CardDescription>
          </CardHeader>
          <CardContent>
            <HBars emphasis rows={(data?.scam_types ?? []).map((s) => ({ label: s.label, value: s.count, emphasis: s.high }))} />
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Where checks come from</CardTitle>
            <CardDescription>The phone app, browser extension, public web check and staff.</CardDescription>
          </CardHeader>
          <CardContent>
            <HBars color="#38bdf8" rows={(data?.sources ?? []).map((s) => ({ label: SOURCE_LABEL[s.source] ?? s.source, value: s.count }))} />
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Analyst decisions</CardTitle>
            <CardDescription>The latest decision on each reviewed assessment.</CardDescription>
          </CardHeader>
          <CardContent>
            <HBars color="#a78bfa" rows={Object.entries(data?.decisions ?? {}).sort((a, b) => b[1] - a[1]).map(([d, n]) => ({ label: d.replace(/_/g, " "), value: n }))}
              emptyText="No analyst decisions recorded yet." />
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">When risky messages arrive</CardTitle>
          <CardDescription>Medium and high rated assessments by weekday and hour ({data?.heatmap.timezone ?? "Asia/Kolkata"}). Darker is busier.</CardDescription>
        </CardHeader>
        <CardContent>
          {data ? <Heatmap cells={data.heatmap.cells} max={data.heatmap.max} zone={data.heatmap.timezone} /> : <div className="h-[190px] animate-pulse rounded-lg bg-secondary/50" />}
        </CardContent>
      </Card>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader className="flex flex-row items-start justify-between">
            <div>
              <CardTitle className="flex items-center gap-2 text-base"><GitFork className="size-4 text-primary" /> Proposed campaigns</CardTitle>
              <CardDescription>Groups of assessments that share an indicator. An analyst has to confirm each one.</CardDescription>
            </div>
            <Button asChild variant="ghost" size="sm"><Link href="/insights">All</Link></Button>
          </CardHeader>
          <CardContent className="space-y-3">
            {(data?.campaigns ?? []).slice(0, 3).map((c, i) => <CampaignCard key={c.id} campaign={c} rank={i + 1} compact />)}
            {data && data.campaigns.length === 0 && <p className="text-sm text-muted-foreground">No two assessments share an indicator yet.</p>}
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-start justify-between">
            <div>
              <CardTitle className="flex items-center gap-2 text-base"><BadgeCheck className="size-4 text-primary" /> Most reused indicators</CardTitle>
              <CardDescription>Numbers, links and payment handles that keep appearing.</CardDescription>
            </div>
            <Button asChild variant="ghost" size="sm"><Link href="/graph">Open graph</Link></Button>
          </CardHeader>
          <CardContent>
            <HBars color="#f59e0b" rows={(data?.hubs ?? []).slice(0, 7).map((h) => ({ label: `${h.kind} · ${h.label}`, value: h.analyses }))} emptyText="No indicator appears in more than one assessment yet." />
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
          {recent.map((job) => (
            <Link key={job.id} href={`/history/${job.id}`}
              className="flex items-center justify-between gap-3 rounded-lg border border-border px-3 py-2 text-sm transition-colors hover:bg-secondary/50">
              <span className="flex items-center gap-3">
                <CheckCircle2 className="size-4 text-muted-foreground" />
                <span className="text-foreground">{KIND_LABEL[job.kind ?? ""] ?? job.kind ?? "Evidence"}</span>
                <span className="font-mono text-xs text-muted-foreground">{formatTime(job.created_at)}</span>
              </span>
              <RiskBadge level={job.risk_level} finished={job.status !== "queued" && job.status !== "running"} />
            </Link>
          ))}
          {!failed && data && recent.length === 0 && <p className="text-sm text-muted-foreground">No submissions yet.</p>}
        </CardContent>
      </Card>

      <p className="text-xs text-muted-foreground">{data?.meaning}</p>
      {isAdmin && <PublicUsageCard />}
    </div>
  );
});
