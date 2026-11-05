"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { BarChart3, Download, GitFork, GanttChart, Inbox, Link2, Radar, Search } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Briefing } from "@/components/dashboard/copilot-widget";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { CampaignCard } from "@/components/dashboard/campaign-card";
import { Donut, HBars, Heatmap, StackedTrend, levelLegend } from "@/components/charts/charts";
import { useAuth } from "@/lib/auth";
import { api, type CopilotAnswer, type InsightOverview } from "@/lib/api";

const STATUS_COLOR: Record<string, string> = { new: "#f59e0b", reviewing: "#38bdf8", forwarded: "#a78bfa", closed: "#71717a" };
const KIND_ICON: Record<string, string> = { phone: "Phone number", url: "Link", upi: "Payment handle", email: "Email address", file: "File hash" };

const DAY_MS = 86_400_000;

/** One bar per proposed campaign, from the day it was first seen to the day it was last seen. */
function CampaignTimeline({ campaigns, days, until }: { campaigns: InsightOverview["campaigns"]; days: number; until: string }) {
  const end = new Date(until).getTime(), start = end - days * DAY_MS;
  const width = 720, left = 150, rowH = 30, top = 18;
  const x = (t: number) => left + ((Math.min(Math.max(t, start), end) - start) / (end - start)) * (width - left - 8);
  const rows = campaigns.filter((c) => c.first_seen && c.last_seen);
  const height = top + rows.length * rowH + 8;
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((f) => start + f * (end - start));
  return (
    <svg viewBox={`0 0 ${width} ${height}`} role="img" className="h-auto w-full" aria-label={`Timeline of ${rows.length} proposed campaigns over ${days} days`}>
      {ticks.map((t) => (
        <g key={t}>
          <line x1={x(t)} x2={x(t)} y1={top - 4} y2={height - 4} stroke="currentColor" className="text-border" strokeDasharray="3 4" />
          <text x={x(t)} y={10} textAnchor="middle" className="fill-muted-foreground" fontSize="10">{new Date(t).toLocaleDateString("en-IN", { day: "numeric", month: "short" })}</text>
        </g>
      ))}
      {rows.map((c, i) => {
        const a = x(new Date(c.first_seen!).getTime()), b = Math.max(x(new Date(c.last_seen!).getTime()), a + 4);
        const y = top + i * rowH;
        const high = c.risk_levels.high ?? 0, total = Object.values(c.risk_levels).reduce((p, q) => p + q, 0) || 1;
        return (
          <g key={c.id}>
            <title>{`${c.dominant_type ?? "Mixed"}: ${c.analyses} assessments, ${c.reports} reports, ${c.first_seen!.slice(0, 10)} to ${c.last_seen!.slice(0, 10)}`}</title>
            <text x={left - 8} y={y + 16} textAnchor="end" className="fill-foreground" fontSize="11">{(c.dominant_type ?? "Mixed").slice(0, 22)}</text>
            <rect x={a} y={y + 6} width={b - a} height={14} rx={4} fill="#f59e0b" fillOpacity={0.35} />
            <rect x={a} y={y + 6} width={(b - a) * (high / total)} height={14} rx={4} fill="#f43f5e" />
            <text x={b + 5} y={y + 17} className="fill-muted-foreground" fontSize="10">{c.analyses + c.reports}</text>
          </g>
        );
      })}
    </svg>
  );
}

/** Looks one indicator up across everything stored: a rule-based briefing, with the graph a click away. */
function IndicatorSearch() {
  const [query, setQuery] = useState("");
  const [busy, setBusy] = useState(false);
  const [answer, setAnswer] = useState<CopilotAnswer | null>(null);
  const [error, setError] = useState<string | null>(null);
  const run = async () => {
    const q = query.trim();
    if (!q || busy) return;
    setBusy(true); setError(null);
    try { setAnswer(await api.copilotQuery(q)); } catch (e) { setAnswer(null); setError(e instanceof Error ? e.message : "The search failed."); } finally { setBusy(false); }
  };
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Look up a number, link, handle or reference</CardTitle>
        <CardDescription>Shows where it appears, how those items were rated and reviewed, and what it is often found with. Exact matches only.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <form className="flex flex-wrap gap-2" onSubmit={(e) => { e.preventDefault(); void run(); }}>
          <input aria-label="Indicator to look up" value={query} onChange={(e) => setQuery(e.target.value)} maxLength={300}
            placeholder="9000000011, http://example.top/, name@bank or SK-… reference" className="h-9 min-w-0 flex-1 rounded-md border border-input bg-background px-3 text-sm" />
          <Button type="submit" size="sm" disabled={busy || !query.trim()}><Search className="mr-1 size-3.5" />{busy ? "Looking…" : "Look up"}</Button>
        </form>
        {error && <p className="text-sm text-red-400">{error}</p>}
        {answer && (
          <div className="space-y-3 rounded-lg border border-border bg-secondary/20 p-4 text-sm">
            <p className="whitespace-pre-wrap leading-relaxed">{answer.answer}</p>
            {answer.briefing && <Briefing b={answer.briefing} />}
            {answer.tree_entity && (
              <Link href={`/graph?focus=${encodeURIComponent(query.trim())}`} className="inline-block text-xs text-primary hover:underline">Open it in the graph</Link>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  );
}

/** Intelligence reports: patterns across everything stored, in tabs. Descriptive only; nothing here names a person. */
export const InsightsSection = React.memo(function InsightsSection() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const [data, setData] = useState<InsightOverview | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!user) return;
    api.insightOverview(isAdmin ? "all" : "mine").then(setData).catch(() => setFailed(true));
  }, [user, isAdmin]);

  const total = data ? data.trend.reduce((s, d) => s + d.high + d.medium + d.low + d.insufficient_evidence, 0) : 0;
  const highShare = data && total ? Math.round((data.trend.reduce((s, d) => s + d.high, 0) / total) * 100) : 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
       <div>
        <h2 className="flex items-center gap-2 text-xl font-semibold text-foreground"><BarChart3 className="size-5 text-primary" aria-hidden="true" /> Intelligence reports</h2>
        <p className="mt-1 max-w-3xl text-sm text-muted-foreground">
          Patterns across {isAdmin ? "every investigator's assessments and the citizen reports" : "your assessments"}. {data ? `Generated ${new Date(data.generated_at).toLocaleString("en-IN")}. ` : ""}
          These describe what was submitted, not who is behind it.
        </p>
       </div>
       <Button asChild size="sm" variant="outline"><a href={`/api/v1/insight/report.pdf?scope=${isAdmin ? "all" : "mine"}`}><Download className="mr-1 size-3.5" />Download report (PDF)</a></Button>
      </div>
      {failed && <p className="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-300">Could not load the reports. Check that the backend is running.</p>}

      <Tabs defaultValue="trends" className="space-y-4">
        <TabsList className="flex-wrap">
          <TabsTrigger value="trends"><Radar className="size-4" /> Trends</TabsTrigger>
          <TabsTrigger value="campaigns"><GitFork className="size-4" /> Campaigns{data ? ` (${data.campaigns.length})` : ""}</TabsTrigger>
          <TabsTrigger value="timeline"><GanttChart className="size-4" /> Timeline</TabsTrigger>
          <TabsTrigger value="indicators"><Link2 className="size-4" /> Reused indicators</TabsTrigger>
          <TabsTrigger value="search"><Search className="size-4" /> Look up</TabsTrigger>
          {isAdmin && <TabsTrigger value="reports"><Inbox className="size-4" /> Citizen reports</TabsTrigger>}
        </TabsList>

        <TabsContent value="trends" className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Last {data?.period_days ?? 30} days</CardTitle>
              <CardDescription>{total} assessments, {highShare}% rated high. Insufficient evidence means no signal was found, not that something is safe.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {data && <StackedTrend data={data.trend} height={260} />}
              {levelLegend()}
            </CardContent>
          </Card>
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader><CardTitle className="text-base">Scam types</CardTitle><CardDescription>Named by the message classifier; dark part rated high.</CardDescription></CardHeader>
              <CardContent><HBars emphasis rows={(data?.scam_types ?? []).map((s) => ({ label: s.label, value: s.count, emphasis: s.high }))} /></CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle className="text-base">Time of day</CardTitle><CardDescription>Medium and high rated, weekday by hour. Use it to plan when staff and alerts matter most.</CardDescription></CardHeader>
              <CardContent>{data && <Heatmap cells={data.heatmap.cells} max={data.heatmap.max} zone={data.heatmap.timezone} />}</CardContent>
            </Card>
          </div>
        </TabsContent>

        <TabsContent value="campaigns" className="space-y-3">
          <p className="text-sm text-muted-foreground">
            Each group is a proposal: assessments that share at least one indicator. Confirm or reject it by opening the graph and the individual assessments.
          </p>
          {(data?.campaigns ?? []).map((c, i) => <CampaignCard key={c.id} campaign={c} rank={i + 1} />)}
          {data && data.campaigns.length === 0 && <p className="text-sm text-muted-foreground">No two assessments share an indicator yet.</p>}
        </TabsContent>

        <TabsContent value="timeline">
          <Card>
            <CardHeader><CardTitle className="text-base">When each proposed campaign was active</CardTitle>
              <CardDescription>From first to last sighting in the last {data?.period_days ?? 30} days. The red part is the share rated high. The number is how many items.</CardDescription></CardHeader>
            <CardContent>
              {data && data.campaigns.length > 0 ? <CampaignTimeline campaigns={data.campaigns} days={data.period_days} until={data.generated_at} /> : <p className="text-sm text-muted-foreground">No proposed campaigns yet.</p>}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="search"><IndicatorSearch /></TabsContent>

        <TabsContent value="indicators">
          <Card>
            <CardHeader><CardTitle className="text-base">Seen in more than one assessment</CardTitle><CardDescription>The number is how many separate assessments contain the indicator. Select one to see what it connects to.</CardDescription></CardHeader>
            <CardContent>
              <ul className="divide-y divide-border">
                {(data?.hubs ?? []).map((h) => (
                  <li key={h.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-sm">
                    <span className="min-w-0">
                      <span className="mr-2 text-xs text-muted-foreground">{KIND_ICON[h.kind] ?? h.kind}</span>
                      <span className="break-all font-mono text-foreground">{h.label}</span>
                    </span>
                    <span className="flex items-center gap-3">
                      <span className="font-mono text-xs text-muted-foreground">{h.analyses} assessments</span>
                      <Link href={`/graph?focus=${encodeURIComponent(h.label)}`} className="text-xs text-primary hover:underline">Open in graph</Link>
                    </span>
                  </li>
                ))}
              </ul>
              {data && data.hubs.length === 0 && <p className="text-sm text-muted-foreground">No indicator appears in more than one assessment yet.</p>}
            </CardContent>
          </Card>
        </TabsContent>

        {isAdmin && (
          <TabsContent value="reports" className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader><CardTitle className="text-base">Where reports stand</CardTitle><CardDescription>{data?.reports?.total ?? 0} citizen reports, {data?.reports?.reporting_a_loss ?? 0} mention a loss.</CardDescription></CardHeader>
              <CardContent className="flex items-center gap-6">
                <Donut size={140} centre={{ top: String(data?.reports?.total ?? 0), bottom: "reports" }}
                  parts={Object.entries(data?.reports?.by_status ?? {}).map(([s, n]) => ({ label: s, value: n, color: STATUS_COLOR[s] ?? "#71717a" }))} />
                <ul className="space-y-1 text-sm">
                  {Object.entries(data?.reports?.by_status ?? {}).map(([s, n]) => (
                    <li key={s} className="flex items-center gap-2"><span className="size-2.5 rounded-sm" style={{ background: STATUS_COLOR[s] ?? "#71717a" }} /><span className="capitalize text-muted-foreground">{s}</span><span className="font-mono text-foreground">{n}</span></li>
                  ))}
                </ul>
              </CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle className="text-base">How people were contacted</CardTitle><CardDescription>The channel named in the report.</CardDescription></CardHeader>
              <CardContent><HBars color="#a78bfa" rows={(data?.reports?.by_channel ?? []).map((c) => ({ label: c.channel, value: c.count }))} /></CardContent>
            </Card>
          </TabsContent>
        )}
      </Tabs>
      <p className="text-xs text-muted-foreground">{data?.meaning}</p>
    </div>
  );
});
