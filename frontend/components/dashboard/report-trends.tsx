"use client";

import { useEffect, useState } from "react";
import { Download } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api, type ReportTrends } from "@/lib/api";

function Bars({ title, rows }: { title: string; rows: { label: string; count: number }[] }) {
  const max = Math.max(1, ...rows.map((r) => r.count));
  return (
    <div className="space-y-2">
      <p className="text-xs font-medium text-muted-foreground">{title}</p>
      {rows.length === 0 ? <p className="text-xs text-muted-foreground">No data yet.</p> : (
        <ul className="space-y-1.5">
          {rows.map((r) => (
            <li key={r.label} className="grid grid-cols-[minmax(0,9rem)_1fr_2rem] items-center gap-2 text-xs">
              <span className="truncate" title={r.label}>{r.label}</span>
              <span className="h-2 rounded bg-secondary"><span className="block h-2 rounded bg-primary" style={{ width: `${(r.count / max) * 100}%` }} /></span>
              <span className="text-right font-mono">{r.count}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/** What citizens have reported lately: counts only, for the district office. */
export function ReportTrendsCard() {
  const [data, setData] = useState<ReportTrends | null>(null);
  useEffect(() => {
    api.reportTrends(12).then(setData, () => setData(null));
  }, []);
  if (!data) return null;
  return (
    <Card>
      <CardHeader className="flex-row items-start justify-between gap-3 space-y-0">
        <CardTitle className="text-base">Last {data.weeks} weeks</CardTitle>
        <Button asChild size="sm" variant="outline">
          <a href="/api/v1/reports/export.csv" download><Download className="mr-2 size-4" aria-hidden="true" />Export CSV</a>
        </Button>
      </CardHeader>
      <CardContent className="space-y-4">
        <dl className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
          <div><dt className="text-xs text-muted-foreground">Reports</dt><dd className="text-xl font-semibold">{data.total}</dd></div>
          <div><dt className="text-xs text-muted-foreground">With a loss stated</dt><dd className="text-xl font-semibold">{data.reports_with_a_loss_stated}</dd></div>
          <div><dt className="text-xs text-muted-foreground">Updated by an officer</dt><dd className="text-xl font-semibold">{data.updated_reports}</dd></div>
          <div><dt className="text-xs text-muted-foreground">Avg hours to first update</dt><dd className="text-xl font-semibold">{data.average_hours_to_first_update ?? "—"}</dd></div>
        </dl>
        <div className="grid gap-6 md:grid-cols-2 xl:grid-cols-4">
          <Bars title="By scam type" rows={data.by_scam_type} />
          <Bars title="By channel" rows={data.by_channel} />
          <Bars title="Reported by" rows={data.by_reporter_type.map((r) => ({ label: r.label.replace(/_/g, " "), count: r.count }))} />
          <Bars title="Per week" rows={data.weekly.map((w) => ({ label: w.week, count: w.count }))} />
        </div>
        <p className="text-xs text-muted-foreground">{data.note}</p>
      </CardContent>
    </Card>
  );
}
