"use client";

import React from "react";
import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import { LEVEL_COLOR } from "@/components/charts/charts";
import { cn } from "@/lib/utils";
import type { InsightOverview, RiskLevel } from "@/lib/api";

const day = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short" }) : "—");

/** One proposed campaign: how many assessments and reports share indicators, when, and what an analyst still has to do. */
export function CampaignCard({ campaign, rank, compact = false }: { campaign: InsightOverview["campaigns"][number]; rank: number; compact?: boolean }) {
  const levels = (["high", "medium", "low", "insufficient_evidence"] as RiskLevel[]).filter((l) => campaign.risk_levels[l]);
  const total = levels.reduce((s, l) => s + campaign.risk_levels[l], 0) || 1;
  const decided = Object.values(campaign.decisions).reduce((a, b) => a + b, 0);
  return (
    <div className="rounded-lg border border-border bg-secondary/20 p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="font-mono text-xs text-muted-foreground">#{rank}</span>
          <span className="text-sm font-medium text-foreground">{campaign.dominant_type ?? "Mixed"}</span>
          <Badge variant="outline" className="border-amber-500/40 bg-amber-500/10 text-amber-300">Proposed</Badge>
        </div>
        <span className="text-xs text-muted-foreground">
          {campaign.analyses} assessments{campaign.reports ? ` · ${campaign.reports} citizen reports` : ""} · {day(campaign.first_seen)} to {day(campaign.last_seen)}
        </span>
      </div>
      <div className="mt-2 flex h-1.5 overflow-hidden rounded-full bg-secondary" aria-hidden="true">
        {levels.map((l) => <div key={l} style={{ width: `${(campaign.risk_levels[l] / total) * 100}%`, background: LEVEL_COLOR[l] }} />)}
      </div>
      <ul className={cn("mt-2 flex flex-wrap gap-1.5", compact && "max-h-14 overflow-hidden")}>
        {campaign.indicators.map((i) => (
          <li key={`${i.kind}:${i.label}`} className="max-w-full truncate rounded-md border border-border bg-background/60 px-2 py-0.5 font-mono text-[11px] text-foreground" title={`${i.kind} · seen in ${i.analyses}`}>
            <span className="text-muted-foreground">{i.kind}</span> {i.label} <span className="text-muted-foreground">×{i.analyses}</span>
          </li>
        ))}
      </ul>
      {!compact && (
        <p className="mt-2 text-xs text-muted-foreground">
          {decided ? `${decided} of ${campaign.analyses} reviewed by an analyst. ` : "No analyst has reviewed this group yet. "}{campaign.needs}{" "}
          <Link href={`/graph?focus=${encodeURIComponent(campaign.indicators[0]?.label ?? "")}`} className="text-primary hover:underline">Open in graph</Link>
        </p>
      )}
    </div>
  );
}
