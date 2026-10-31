"use client";

import { useEffect, useState } from "react";
import { Users } from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { api, type PublicUsage } from "@/lib/api";

const LEVELS = [
  ["high", "High risk"], ["medium", "Suspicious"], ["low", "A few warning signs"], ["insufficient_evidence", "No warning signs found"],
] as const;

/** Anonymous totals from the public Check page, for the district office. Administrators only. */
export function PublicUsageCard() {
  const [data, setData] = useState<PublicUsage | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    api.publicUsage(30).then(setData).catch(() => setFailed(true));
  }, []);

  const total = data?.checks ?? 0;
  const peak = Math.max(1, ...(data?.daily_checks.map((d) => d.count) ?? [1]));
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base"><Users className="size-4 text-primary" aria-hidden="true" /> Public Check page, last 30 days</CardTitle>
        <CardDescription>Anonymous counts only. No message, link, file or personal detail is stored for these figures.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-5 text-sm">
        {failed && <p className="text-red-400">Could not load the totals.</p>}
        {!failed && !data && <p className="text-muted-foreground">Loading…</p>}
        {data && (
          <>
            <dl className="grid grid-cols-3 gap-3 text-center">
              {[["Checks", data.checks], ["Reports started", data.reports_opened], ["Summaries copied", data.reports_copied]].map(([label, value]) => (
                <div key={label} className="rounded-lg border border-border p-3"><dt className="text-xs text-muted-foreground">{label}</dt><dd className="text-2xl font-bold">{Number(value).toLocaleString()}</dd></div>
              ))}
            </dl>
            {total === 0 ? <p className="text-muted-foreground">No checks yet.</p> : (
              <div className="grid gap-5 md:grid-cols-2">
                <div className="space-y-2">
                  <p className="font-medium">Result levels</p>
                  {LEVELS.map(([key, label]) => (
                    <div key={key} className="space-y-1"><div className="flex justify-between text-xs"><span>{label}</span><span>{data.by_level[key] ?? 0}</span></div><Progress value={((data.by_level[key] ?? 0) / total) * 100} className="h-1.5" /></div>
                  ))}
                </div>
                <div className="space-y-2">
                  <p className="font-medium">Most frequent suspected scam types</p>
                  {data.top_scam_types.length === 0 ? <p className="text-muted-foreground">None identified yet.</p> : (
                    <ul className="space-y-1">{data.top_scam_types.map((t) => <li key={t.type} className="flex justify-between"><span>{t.type}</span><span className="font-mono">{t.count}</span></li>)}</ul>
                  )}
                  <p className="pt-2 font-medium">Checks per day</p>
                  <div className="flex h-16 items-end gap-1" aria-label="Checks per day">
                    {data.daily_checks.map((d) => <div key={d.day} title={`${d.day}: ${d.count}`} className="w-3 rounded-t bg-primary/70" style={{ height: `${(d.count / peak) * 100}%` }} />)}
                  </div>
                </div>
              </div>
            )}
          </>
        )}
      </CardContent>
    </Card>
  );
}
