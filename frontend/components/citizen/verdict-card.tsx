"use client";

import { AlertTriangle, CheckCircle2, Info, ShieldAlert, ShieldQuestion, type LucideIcon } from "lucide-react";
import type { RiskLevel } from "@/lib/api";
import { cn } from "@/lib/utils";

/** Colour, icon and meter fill for each level. Teal is reserved for "good news"; warnings use warm colours. */
export const LEVEL_STYLE: Record<RiskLevel, { icon: LucideIcon; ring: string; panel: string; text: string; fill: string; label: string }> = {
  high: { icon: ShieldAlert, ring: "ring-red-500/50", panel: "border-red-500/40 bg-gradient-to-br from-red-500/15 to-red-500/5", text: "text-red-300", fill: "bg-red-400", label: "High risk" },
  medium: { icon: AlertTriangle, ring: "ring-amber-400/50", panel: "border-amber-400/40 bg-gradient-to-br from-amber-400/15 to-amber-400/5", text: "text-amber-300", fill: "bg-amber-400", label: "Needs caution" },
  low: { icon: Info, ring: "ring-sky-400/50", panel: "border-sky-400/40 bg-gradient-to-br from-sky-400/15 to-sky-400/5", text: "text-sky-300", fill: "bg-sky-400", label: "Minor signs only" },
  insufficient_evidence: { icon: ShieldQuestion, ring: "ring-zinc-400/40", panel: "border-zinc-400/30 bg-gradient-to-br from-zinc-400/10 to-zinc-400/5", text: "text-zinc-200", fill: "bg-zinc-400", label: "No strong warning found" },
};

/**
 * The headline of every result: what the level is, the single most important reason, what to do, and a labelled
 * meter. The meter summarises the evidence; it is not a probability and the text beside it says so.
 */
export function VerdictCard({ level, headline, reason, action, score, note, meterLabel, className }: {
  level: RiskLevel; headline: string; reason?: string | null; action?: string | null; score?: number | null;
  note?: string | null; meterLabel: string; className?: string;
}) {
  const style = LEVEL_STYLE[level];
  const Icon = style.icon;
  return (
    <section aria-live="polite" className={cn("overflow-hidden rounded-2xl border shadow-lg shadow-black/20 motion-safe:animate-in motion-safe:fade-in motion-safe:slide-in-from-bottom-2", style.panel, className)}>
      <div className="flex items-start gap-4 p-5 sm:p-6">
        <span className={cn("grid size-14 shrink-0 place-items-center rounded-full bg-background/60 ring-2", style.ring, style.text)}>
          <Icon className="size-7" aria-hidden="true" />
        </span>
        <div className="min-w-0 space-y-1.5">
          <h2 className={cn("text-2xl font-bold leading-tight", style.text)}>{headline}</h2>
          {reason && <p className="text-base font-medium leading-snug text-foreground">{reason}</p>}
          {action && <p className="text-sm leading-relaxed text-foreground/75">{action}</p>}
          {note && <p className="text-xs text-muted-foreground">{note}</p>}
        </div>
      </div>
      {typeof score === "number" && (
        <div className="border-t border-white/5 bg-background/30 px-5 py-3 sm:px-6">
          <div className="mb-1.5 flex items-baseline justify-between gap-3 text-xs text-muted-foreground">
            <span>{meterLabel}</span>
            <span className={cn("font-mono tabular-nums", style.text)}>{score}/100</span>
          </div>
          <div role="meter" aria-valuemin={0} aria-valuemax={100} aria-valuenow={score} aria-label={meterLabel} className="h-2 overflow-hidden rounded-full bg-secondary">
            <div className={cn("h-full rounded-full transition-[width] duration-700 motion-reduce:transition-none", style.fill)} style={{ width: `${Math.max(3, score)}%` }} />
          </div>
        </div>
      )}
    </section>
  );
}

export interface CheckItem { label: string; status: "ok" | "note" | "warn"; detail: string }

/** The checklist of what was examined, one icon per outcome so it can be scanned at a glance. */
export function ChecksList({ checks, owner, title }: { checks: CheckItem[]; owner?: string | null; title: string }) {
  if (!checks.length) return null;
  return (
    <section className="rounded-2xl border border-border bg-card p-5" aria-label={title}>
      <h3 className="mb-3 text-base font-semibold">{title}</h3>
      {owner && (
        <p className="mb-3 flex items-center gap-2 rounded-lg bg-primary/10 px-3 py-2 text-sm font-medium text-primary">
          <CheckCircle2 className="size-4 shrink-0" aria-hidden="true" />Recognised official domain: {owner}
        </p>
      )}
      <ul className="space-y-2.5">
        {checks.map((c) => {
          const Icon = c.status === "ok" ? CheckCircle2 : c.status === "warn" ? AlertTriangle : Info;
          const tone = c.status === "ok" ? "text-primary" : c.status === "warn" ? "text-red-300" : "text-amber-300";
          return (
            <li key={c.label} className="flex gap-3 text-sm">
              <Icon className={cn("mt-0.5 size-4 shrink-0", tone)} aria-hidden="true" />
              <span><span className="font-medium text-foreground">{c.label}.</span> <span className="text-muted-foreground">{c.detail}</span>
                <span className="sr-only"> ({c.status === "ok" ? "no concern" : c.status === "warn" ? "warning" : "note"})</span></span>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
