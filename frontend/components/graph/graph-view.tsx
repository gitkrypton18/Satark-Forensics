"use client";

/**
 * Link graph view: a 2D SVG graph (always works) with an optional 3D WebGL view.
 * Nodes are coloured by kind and ringed by risk; edges are shared-indicator links. Layout is a small force
 * simulation computed once per dataset, so it is stable and cheap for the few hundred nodes the API returns.
 */
import React, { useMemo, useState } from "react";
import dynamic from "next/dynamic";
import { Box, Square } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import type { GraphData, GraphNode } from "@/lib/api";

const Graph3D = dynamic(() => import("./graph-3d"), { ssr: false, loading: () => <p className="p-6 text-sm text-muted-foreground">Loading 3D view…</p> });

export const KIND_COLOR: Record<string, string> = {
  job: "#3b82f6", case: "#a855f7", report: "#f59e0b", url: "#10b981", email: "#06b6d4", phone: "#ec4899", upi: "#eab308", file: "#94a3b8",
};
export const KIND_LABEL: Record<string, string> = {
  job: "Analysis", case: "Case", report: "Citizen report", url: "Link", email: "Email", phone: "Phone", upi: "Payment handle", file: "File",
};
export const RISK_RING: Record<string, string> = { high: "#ef4444", medium: "#f59e0b", low: "#38bdf8", insufficient_evidence: "#71717a" };
const W = 900, H = 560;

interface Placed extends GraphNode { x: number; y: number }

type Box = { x: number; y: number; w: number; h: number };

/** Splits a box among weighted groups (largest first), cutting along the longer side so each group gets area in proportion. */
function partition(weights: number[], box: Box): Box[] {
  if (weights.length === 0) return [];   // an empty graph must not recurse forever
  if (weights.length === 1) return [box];
  const total = weights.reduce((a, b) => a + b, 0);
  let acc = 0, cut = 0;
  for (; cut < weights.length - 1; cut++) { acc += weights[cut]; if (acc >= total / 2) break; }
  const left = weights.slice(0, cut + 1), right = weights.slice(cut + 1);
  const share = left.reduce((a, b) => a + b, 0) / total;
  const [a, b]: [Box, Box] = box.w >= box.h
    ? [{ ...box, w: box.w * share }, { ...box, x: box.x + box.w * share, w: box.w * (1 - share) }]
    : [{ ...box, h: box.h * share }, { ...box, y: box.y + box.h * share, h: box.h * (1 - share) }];
  return [...partition(left, a), ...partition(right, b)];
}

/** Each connected group is laid out in its own region, so separate clusters do not push each other to the edges. */
export function layout(nodes: GraphNode[], edges: { source: string; target: string }[]): Placed[] {
  const adj = new Map<string, string[]>(nodes.map((n) => [n.id, []]));
  for (const e of edges) { adj.get(e.source)?.push(e.target); adj.get(e.target)?.push(e.source); }
  const seen = new Set<string>();
  const groups: string[][] = [];
  for (const n of nodes) {
    if (seen.has(n.id)) continue;
    const stack = [n.id], group: string[] = [];
    seen.add(n.id);
    while (stack.length) { const id = stack.pop()!; group.push(id); for (const m of adj.get(id) ?? []) if (!seen.has(m)) { seen.add(m); stack.push(m); } }
    groups.push(group);
  }
  groups.sort((a, b) => b.length - a.length);
  const boxes = partition(groups.map((g) => Math.sqrt(g.length) + 1), { x: 0, y: 0, w: W, h: H });
  const byId = new Map(nodes.map((n) => [n.id, n]));
  const out: Placed[] = [];
  groups.forEach((group, gi) => {
    const box = boxes[gi];
    const members = group.map((id) => byId.get(id)!);
    const ids = new Set(group);
    const local = springLayout(members, edges.filter((e) => ids.has(e.source) && ids.has(e.target)), Math.max(box.w, 60), Math.max(box.h, 60));
    for (const p of local) out.push({ ...p, x: box.x + p.x, y: box.y + p.y });
  });
  const order = new Map(nodes.map((n, i) => [n.id, i]));
  return out.sort((a, b) => order.get(a.id)! - order.get(b.id)!);
}

/** Deterministic spring layout (Fruchterman-Reingold style) inside a w by h box, seeded from the node order. */
function springLayout(nodes: GraphNode[], edges: { source: string; target: string }[], W: number, H: number): Placed[] {
  const n = nodes.length;
  const pts = nodes.map((node, i) => ({ ...node, x: W / 2 + Math.cos((i / Math.max(n, 1)) * Math.PI * 2) * W * 0.35, y: H / 2 + Math.sin((i / Math.max(n, 1)) * Math.PI * 2) * H * 0.35, dx: 0, dy: 0 }));
  const index = new Map(pts.map((p, i) => [p.id, i]));
  const k = Math.min(110, Math.sqrt((W * H) / Math.max(n, 1)) * 0.8);
  const links = edges.map((e) => [index.get(e.source), index.get(e.target)] as const).filter((l): l is readonly [number, number] => l[0] !== undefined && l[1] !== undefined);
  for (let step = 0, t = W / 8; step < 220; step++, t *= 0.975) {
    for (const p of pts) { p.dx = 0; p.dy = 0; }
    for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) {
      let ddx = pts[i].x - pts[j].x, ddy = pts[i].y - pts[j].y;
      const d = Math.max(Math.hypot(ddx, ddy), 0.01);
      const f = (k * k) / d;
      ddx /= d; ddy /= d;
      pts[i].dx += ddx * f; pts[i].dy += ddy * f; pts[j].dx -= ddx * f; pts[j].dy -= ddy * f;
    }
    for (const [a, b] of links) {
      let ddx = pts[a].x - pts[b].x, ddy = pts[a].y - pts[b].y;
      const d = Math.max(Math.hypot(ddx, ddy), 0.01);
      const f = (d * d) / k;
      ddx /= d; ddy /= d;
      pts[a].dx -= ddx * f; pts[a].dy -= ddy * f; pts[b].dx += ddx * f; pts[b].dy += ddy * f;
    }
    for (const p of pts) {
      p.dx += (W / 2 - p.x) * 0.02; p.dy += (H / 2 - p.y) * 0.02;   // gentle pull to the centre keeps components on screen
      const m = Math.max(Math.hypot(p.dx, p.dy), 0.01);
      p.x = Math.min(W - 20, Math.max(20, p.x + (p.dx / m) * Math.min(m, t)));
      p.y = Math.min(H - 20, Math.max(20, p.y + (p.dy / m) * Math.min(m, t)));
    }
  }
  return pts.map((p, i) => ({ ...nodes[i], x: p.x, y: p.y }));
}

export function webglAvailable(): boolean {
  try {
    const canvas = document.createElement("canvas");
    return !!(canvas.getContext("webgl2") || canvas.getContext("webgl"));
  } catch {
    return false;
  }
}

/** Filters the drawn graph without refetching: hide node kinds, keep only reused indicators, or only medium/high items. */
function applyFilters(source: GraphData, hidden: Set<string>, reusedOnly: boolean, riskyOnly: boolean): GraphData {
  const isItem = (n: GraphNode) => n.kind === "job" || n.kind === "report";
  let nodes = source.nodes.filter((n) => !hidden.has(n.kind));
  if (reusedOnly) nodes = nodes.filter((n) => isItem(n) || n.kind === "case" || (n.jobs ?? 0) >= 2);
  if (riskyOnly) nodes = nodes.filter((n) => !isItem(n) || n.risk === "high" || n.risk === "medium");
  let keep = new Set(nodes.map((n) => n.id));
  let edges = source.edges.filter((e) => keep.has(e.source) && keep.has(e.target));
  if (reusedOnly || riskyOnly) {   // drop what the filters left with no connection at all
    const linked = new Set(edges.flatMap((e) => [e.source, e.target]));
    nodes = nodes.filter((n) => linked.has(n.id));
    keep = new Set(nodes.map((n) => n.id));
    edges = edges.filter((e) => keep.has(e.source) && keep.has(e.target));
  }
  return { ...source, nodes, edges };
}

export function GraphView({ data: source, selected, onSelect, height = 480 }: { data: GraphData; selected: string | null; onSelect: (node: GraphNode | null) => void; height?: number }) {
  const [mode, setMode] = useState<"2d" | "3d">("2d");
  const [hover, setHover] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [hidden, setHidden] = useState<Set<string>>(new Set());
  const [reusedOnly, setReusedOnly] = useState(false);
  const [riskyOnly, setRiskyOnly] = useState(false);
  const data = useMemo(() => applyFilters(source, hidden, reusedOnly, riskyOnly), [source, hidden, reusedOnly, riskyOnly]);
  const toggleKind = (kind: string) => setHidden((h) => { const next = new Set(h); if (next.has(kind)) next.delete(kind); else next.add(kind); return next; });
  const placed = useMemo(() => layout(data.nodes, data.edges), [data]);
  const byId = useMemo(() => new Map(placed.map((p) => [p.id, p])), [placed]);
  const neighbours = useMemo(() => {
    const m = new Map<string, Set<string>>();
    for (const e of data.edges) {
      (m.get(e.source) ?? m.set(e.source, new Set()).get(e.source)!).add(e.target);
      (m.get(e.target) ?? m.set(e.target, new Set()).get(e.target)!).add(e.source);
    }
    return m;
  }, [data]);
  const focus = hover ?? selected;
  const lit = (id: string) => !focus || id === focus || neighbours.get(focus)?.has(id);

  const to3d = () => {
    if (!webglAvailable()) { setNotice("3D needs WebGL, which this browser or device does not provide. The 2D view shows the same data."); return; }
    setNotice(null); setMode("3d");
  };

  const present = Object.entries(KIND_LABEL).filter(([k]) => source.nodes.some((n) => n.kind === k));
  const chip = (on: boolean) => cn("rounded-full border px-2.5 py-0.5 text-[11px] transition-colors", on ? "border-primary/60 bg-primary/10 text-primary" : "border-border text-muted-foreground hover:bg-secondary/60");
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-muted-foreground" aria-label="Legend and filters">
          {present.map(([k, label]) => {
            const count = source.nodes.filter((n) => n.kind === k).length;
            return (
              <button key={k} type="button" aria-pressed={!hidden.has(k)} onClick={() => toggleKind(k)} title={hidden.has(k) ? `Show ${label}` : `Hide ${label}`}
                className={cn("flex items-center gap-1.5 rounded-full border border-border px-2.5 py-0.5 transition-opacity", hidden.has(k) && "opacity-40")}>
                <span className="size-2.5 rounded-full" style={{ background: KIND_COLOR[k] }} />{label} <span className="font-mono">{count}</span>
              </button>
            );
          })}
          <button type="button" aria-pressed={reusedOnly} onClick={() => setReusedOnly((v) => !v)} className={chip(reusedOnly)}>Reused only</button>
          <button type="button" aria-pressed={riskyOnly} onClick={() => setRiskyOnly((v) => !v)} className={chip(riskyOnly)}>Medium + high only</button>
          <span className="ml-1">ring colour = risk · {data.nodes.length}/{source.nodes.length} shown</span>
        </div>
        <div className="flex gap-1">
          <Button size="sm" variant={mode === "2d" ? "secondary" : "ghost"} onClick={() => setMode("2d")}><Square className="mr-1 size-3.5" />2D</Button>
          <Button size="sm" variant={mode === "3d" ? "secondary" : "ghost"} onClick={to3d}><Box className="mr-1 size-3.5" />3D</Button>
        </div>
      </div>
      {notice && <p className="rounded-md border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-xs text-amber-400">{notice}</p>}
      {source.truncated && <p className="text-xs text-muted-foreground">Showing the most connected part of a larger graph.</p>}
      {data.nodes.length === 0 ? (
        <p className="rounded-lg border border-dashed border-border p-8 text-center text-sm text-muted-foreground">
          {source.nodes.length === 0 ? "Nothing to draw yet." : "The current filters hide everything. Turn one off."}
        </p>
      ) : mode === "3d" ? (
        <div className="overflow-hidden rounded-lg border border-border bg-black/40" style={{ height }}>
          <Graph3D data={data} selected={selected} onSelect={onSelect} height={height} onFail={() => { setMode("2d"); setNotice("The 3D view could not start here, so the 2D view is shown."); }} />
        </div>
      ) : (
        <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Link graph" className="w-full rounded-lg border border-border bg-black/30" style={{ maxHeight: height }}
          onClick={() => onSelect(null)}>
          {data.edges.map((e, i) => {
            const a = byId.get(e.source), b = byId.get(e.target);
            if (!a || !b) return null;
            const on = !focus || e.source === focus || e.target === focus;
            return <line key={i} x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke="#64748b" strokeOpacity={on ? 0.7 : 0.12} strokeWidth={Math.min(1 + e.weight * 0.5, 4)} />;
          })}
          {placed.map((n) => {
            const r = n.kind === "job" || n.kind === "report" || n.kind === "case" ? 7 : 6 + Math.min((n.jobs ?? 1) * 1.5, 10);
            return (
              <g key={n.id} opacity={lit(n.id) ? 1 : 0.2} className="cursor-pointer" tabIndex={0} role="button" aria-label={`${KIND_LABEL[n.kind] ?? n.kind}: ${n.label}`}
                onClick={(ev) => { ev.stopPropagation(); onSelect(n); }} onKeyDown={(ev) => ev.key === "Enter" && onSelect(n)}
                onMouseEnter={() => setHover(n.id)} onMouseLeave={() => setHover(null)} onFocus={() => setHover(n.id)} onBlur={() => setHover(null)}>
                <circle cx={n.x} cy={n.y} r={r + 3} fill="none" stroke={n.risk ? RISK_RING[n.risk] : "transparent"} strokeWidth={n.id === selected ? 3 : 2} />
                <circle cx={n.x} cy={n.y} r={r} fill={KIND_COLOR[n.kind] ?? "#6b7280"} />
                {(n.id === focus || n.id === selected || (n.jobs ?? 0) >= 2) && (
                  <text x={n.x} y={n.y - r - 6} textAnchor="middle" fontSize="11" fill="#e5e7eb" className="pointer-events-none select-none">{n.label.length > 34 ? `${n.label.slice(0, 33)}…` : n.label}</text>
                )}
              </g>
            );
          })}
        </svg>
      )}
    </div>
  );
}

export function NodeDetail({ node, onTree, onAsk, busy }: { node: GraphNode | null; onTree?: (id: string) => void; onAsk?: (text: string) => void; busy?: boolean }) {
  if (!node) return <p className="text-sm text-muted-foreground">Select a node to see what it is and where it appears.</p>;
  return (
    <div className="space-y-2 text-sm">
      <div className="flex flex-wrap items-center gap-2">
        <span className="size-3 rounded-full" style={{ background: KIND_COLOR[node.kind] }} />
        <span className="font-medium">{node.role ?? KIND_LABEL[node.kind] ?? node.kind}</span>
        {node.risk && <span className={cn("rounded border px-1.5 py-0.5 font-mono text-[10px] uppercase")} style={{ borderColor: RISK_RING[node.risk], color: RISK_RING[node.risk] }}>{node.risk.replace(/_/g, " ")}</span>}
      </div>
      <p className="break-all font-mono text-xs">{node.label}</p>
      {node.suspicion && <p className="text-muted-foreground">{node.suspicion}</p>}
      <p className="text-xs text-muted-foreground">
        {node.degree} connection(s){node.jobs ? ` · in ${node.jobs} analysis(es)` : ""}{node.scam_type ? ` · ${node.scam_type}` : ""}{node.decision ? ` · decision: ${node.decision.replace(/_/g, " ")}` : ""}
      </p>
      <div className="flex flex-wrap gap-2 pt-1">
        {onTree && <Button size="sm" variant="outline" disabled={busy} onClick={() => onTree(node.id)}>Build tree</Button>}
        {onAsk && <Button size="sm" variant="ghost" onClick={() => onAsk(node.kind === "job" ? node.id.replace("job:", "") : node.label)}>Ask copilot</Button>}
        {node.kind === "job" && <Button asChild size="sm" variant="ghost"><a href={`/history/${node.id.replace("job:", "")}`}>Open analysis</a></Button>}
      </div>
    </div>
  );
}
