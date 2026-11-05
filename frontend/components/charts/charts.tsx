"use client";

/**
 * Small SVG charts, drawn here so no chart library is shipped. Every chart carries a text description
 * for screen readers and a <title> on each mark, so the numbers are never only colour.
 */
import React from "react";
import type { RiskLevel } from "@/lib/api";

export const LEVEL_COLOR: Record<RiskLevel, string> = {
  high: "#f43f5e", medium: "#f59e0b", low: "#38bdf8", insufficient_evidence: "#71717a",
};
export const LEVEL_LABEL: Record<RiskLevel, string> = {
  high: "High", medium: "Medium", low: "Low", insufficient_evidence: "Insufficient evidence",
};
const STACK_ORDER: RiskLevel[] = ["insufficient_evidence", "low", "medium", "high"];
export const BRAND = "#34d399";

export function Legend({ items }: { items: { label: string; color: string }[] }) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
      {items.map((item) => (
        <li key={item.label} className="flex items-center gap-1.5">
          <span aria-hidden="true" className="size-2.5 rounded-sm" style={{ background: item.color }} />
          {item.label}
        </li>
      ))}
    </ul>
  );
}

export function levelLegend() {
  return <Legend items={(["high", "medium", "low", "insufficient_evidence"] as RiskLevel[]).map((l) => ({ label: LEVEL_LABEL[l], color: LEVEL_COLOR[l] }))} />;
}

const shortDay = (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short" });

/** One stacked bar per day, split by risk rating. */
export function StackedTrend({ data, height = 220 }: { data: ({ day: string } & Record<RiskLevel, number>)[]; height?: number }) {
  const width = 720, left = 30, bottom = 22, top = 8;
  const totals = data.map((d) => STACK_ORDER.reduce((sum, l) => sum + d[l], 0));
  const peak = Math.max(1, ...totals);
  const niceMax = Math.max(4, Math.ceil(peak / 4) * 4);   // a multiple of 4 keeps the middle gridline a whole number
  const plotH = height - bottom - top;
  const slot = (width - left) / Math.max(1, data.length);
  const barW = Math.max(3, slot * 0.7);
  const ticks = [0, 0.5, 1].map((f) => Math.round(niceMax * f));
  return (
    <svg viewBox={`0 0 ${width} ${height}`} role="img" className="h-auto w-full" aria-label={`Assessments per day over ${data.length} days, split by rating. Busiest day: ${peak}.`}>
      {ticks.map((t) => {
        const y = top + plotH - (t / niceMax) * plotH;
        return (
          <g key={t}>
            <line x1={left} x2={width} y1={y} y2={y} stroke="currentColor" className="text-border" strokeDasharray={t === 0 ? undefined : "3 4"} />
            <text x={left - 6} y={y + 3} textAnchor="end" className="fill-muted-foreground" fontSize="10">{t}</text>
          </g>
        );
      })}
      {data.map((d, i) => {
        let y = top + plotH;
        const x = left + i * slot + (slot - barW) / 2;
        return (
          <g key={d.day}>
            <title>{`${shortDay(d.day)}: ${totals[i]} assessments`}</title>
            {STACK_ORDER.map((level) => {
              const h = (d[level] / niceMax) * plotH;
              y -= h;
              return h > 0 ? <rect key={level} x={x} y={y} width={barW} height={h} rx={1.5} fill={LEVEL_COLOR[level]}><title>{`${shortDay(d.day)} · ${LEVEL_LABEL[level]}: ${d[level]}`}</title></rect> : null;
            })}
            {i % 5 === 0 || i === data.length - 1 ? (
              <text x={x + barW / 2} y={height - 6} textAnchor="middle" className="fill-muted-foreground" fontSize="10">{shortDay(d.day)}</text>
            ) : null}
          </g>
        );
      })}
    </svg>
  );
}

/** Horizontal bars; `emphasis` draws a darker inner bar (for example, how many of the count were high risk). */
export function HBars({ rows, color = BRAND, emphasis, emphasisColor = LEVEL_COLOR.high, emptyText = "Nothing to show yet." }: {
  rows: { label: string; value: number; emphasis?: number }[]; color?: string; emphasis?: boolean; emphasisColor?: string; emptyText?: string;
}) {
  const max = Math.max(1, ...rows.map((r) => r.value));
  if (!rows.length) return <p className="text-sm text-muted-foreground">{emptyText}</p>;
  return (
    <ul className="space-y-2.5" role="list">
      {rows.map((r) => (
        <li key={r.label} className="space-y-1">
          <div className="flex items-baseline justify-between gap-3 text-sm">
            <span className="truncate text-foreground" title={r.label}>{r.label}</span>
            <span className="shrink-0 font-mono text-xs text-muted-foreground">
              {r.value}{emphasis && r.emphasis !== undefined ? ` · ${r.emphasis} high` : ""}
            </span>
          </div>
          <div className="relative h-2 overflow-hidden rounded-full bg-secondary" aria-hidden="true">
            <div className="absolute inset-y-0 left-0 rounded-full opacity-60" style={{ width: `${(r.value / max) * 100}%`, background: color }} />
            {emphasis && r.emphasis !== undefined && (
              <div className="absolute inset-y-0 left-0 rounded-full" style={{ width: `${(r.emphasis / max) * 100}%`, background: emphasisColor }} />
            )}
          </div>
        </li>
      ))}
    </ul>
  );
}

export function Donut({ parts, size = 150, centre }: { parts: { label: string; value: number; color: string }[]; size?: number; centre?: { top: string; bottom: string } }) {
  const total = parts.reduce((s, p) => s + p.value, 0);
  const r = 52, c = 2 * Math.PI * r;
  let offset = 0;
  return (
    <svg viewBox="0 0 140 140" width={size} height={size} role="img" aria-label={parts.map((p) => `${p.label} ${p.value}`).join(", ") || "No data"}>
      <circle cx="70" cy="70" r={r} fill="none" stroke="currentColor" className="text-secondary" strokeWidth="16" />
      {total > 0 && parts.map((p) => {
        const len = (p.value / total) * c;
        const el = (
          <circle key={p.label} cx="70" cy="70" r={r} fill="none" stroke={p.color} strokeWidth="16" strokeDasharray={`${len} ${c - len}`}
            strokeDashoffset={-offset} transform="rotate(-90 70 70)"><title>{`${p.label}: ${p.value}`}</title></circle>
        );
        offset += len;
        return el;
      })}
      {centre && (
        <>
          <text x="70" y="68" textAnchor="middle" className="fill-foreground" fontSize="22" fontWeight="600">{centre.top}</text>
          <text x="70" y="84" textAnchor="middle" className="fill-muted-foreground" fontSize="9">{centre.bottom}</text>
        </>
      )}
    </svg>
  );
}

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

/** Weekday by hour of day; darker cells are busier. */
export function Heatmap({ cells, max, zone }: { cells: number[][]; max: number; zone: string }) {
  const cw = 24, ch = 22, left = 34, top = 16;
  const width = left + 24 * cw, height = top + 7 * ch + 4;
  return (
    <svg viewBox={`0 0 ${width} ${height}`} role="img" className="h-auto w-full"
      aria-label={`Medium and high risk assessments by weekday and hour of day (${zone}). Busiest cell: ${max}.`}>
      {Array.from({ length: 24 }, (_, h) => h % 3 === 0 && (
        <text key={h} x={left + h * cw + cw / 2} y={10} textAnchor="middle" className="fill-muted-foreground" fontSize="9">{String(h).padStart(2, "0")}</text>
      ))}
      {cells.map((row, d) => (
        <g key={DAYS[d]}>
          <text x={left - 6} y={top + d * ch + ch / 2 + 3} textAnchor="end" className="fill-muted-foreground" fontSize="10">{DAYS[d]}</text>
          {row.map((v, h) => (
            <rect key={h} x={left + h * cw + 1} y={top + d * ch + 1} width={cw - 2} height={ch - 2} rx={3}
              fill={v ? BRAND : "currentColor"} className={v ? undefined : "text-secondary"} fillOpacity={v ? 0.18 + 0.82 * (v / Math.max(1, max)) : 0.6}>
              <title>{`${DAYS[d]} ${String(h).padStart(2, "0")}:00 · ${v}`}</title>
            </rect>
          ))}
        </g>
      ))}
    </svg>
  );
}

export function Sparkline({ values, color = BRAND, height = 28 }: { values: number[]; color?: string; height?: number }) {
  const w = 100, max = Math.max(1, ...values);
  const pts = values.map((v, i) => `${(i / Math.max(1, values.length - 1)) * w},${height - 2 - (v / max) * (height - 4)}`).join(" ");
  return (
    <svg viewBox={`0 0 ${w} ${height}`} className="h-7 w-full" preserveAspectRatio="none" aria-hidden="true">
      <polyline points={pts} fill="none" stroke={color} strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}
