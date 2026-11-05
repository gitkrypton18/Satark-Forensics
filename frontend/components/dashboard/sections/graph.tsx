"use client";

import React, { useEffect, useState } from "react";
import { ListSkeleton } from "@/components/ui/skeleton";
import { GitFork, Search } from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { GraphView, NodeDetail } from "@/components/graph/graph-view";
import { NodeReport } from "@/components/graph/node-report";
import { useAuth } from "@/lib/auth";
import { api, type GraphData, type GraphNode, type GraphOverview, type GraphTree } from "@/lib/api";

/** Link graph: which links, numbers and handles recur across analyses, proposed groups, and an annotated tree. */
export const GraphSection = React.memo(function GraphSection() {
  const { user } = useAuth();
  const [scope, setScope] = useState<"mine" | "all">(user?.role === "admin" ? "all" : "mine");
  const [overview, setOverview] = useState<GraphOverview | null>(null);
  const [failed, setFailed] = useState(false);
  const [data, setData] = useState<GraphData | null>(null);
  const [tree, setTree] = useState<GraphTree | null>(null);
  const [selected, setSelected] = useState<GraphNode | null>(null);
  const [query, setQuery] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let stop = false;
    // A link such as /graph?focus=9000000011 opens straight on that indicator's neighbourhood.
    const focus = new URLSearchParams(window.location.search).get("focus")?.slice(0, 300);
    api.graphOverview(scope).then(
      async (o) => {
        if (stop) return;
        setOverview(o); setData(o.graph); setTree(null); setSelected(null);
        if (!focus) return;
        const ego = await api.graphEgo(focus, 2, scope).catch(() => null);
        if (!stop && ego?.found) { setData(ego); setSelected(ego.nodes.find((n) => n.id === ego.root) ?? null); setQuery(focus); }
      },
      () => { if (!stop) setFailed(true); },
    );
    return () => { stop = true; };
  }, [scope]);

  const search = async () => {
    if (!query.trim() || busy) return;
    setBusy(true);
    try {
      const ego = await api.graphEgo(query.trim(), 2, scope);
      if (!ego.found) toast.info("Nothing in your data matches that.");
      else { setData(ego); setTree(null); setSelected(ego.nodes.find((n) => n.id === ego.root) ?? null); }
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Search failed.");
    } finally { setBusy(false); }
  };

  const build = async (id: string) => {
    setBusy(true);
    try {
      const t = await api.graphTree(id, 2);
      if (!t.found) { toast.info("That node is not in your data."); return; }
      setTree(t); setData(t);
      setSelected(t.nodes.find((n) => n.id === t.root) ?? null);
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Could not build the tree.");
    } finally { setBusy(false); }
  };

  const reset = () => { if (overview) { setData(overview.graph); setTree(null); setSelected(null); } };
  const ask = () => {
    if (selected) window.dispatchEvent(new CustomEvent("satark:ask", { detail: { text: "Explain this", context: { id: selected.id, label: selected.label } } }));
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 text-xl font-semibold text-foreground"><GitFork className="size-5 text-primary" aria-hidden="true" /> Link Graph</h2>
          <p className="mt-1 max-w-2xl text-sm text-muted-foreground">
            Shows where the same link, number, payment handle or file appears in more than one analysis. A connection shows reuse, not who is behind it, and groups are proposals for an analyst to confirm.
          </p>
        </div>
        {user?.role === "admin" && (
          <div className="flex gap-1" role="group" aria-label="Scope">
            {(["mine", "all"] as const).map((s) => (
              <Button key={s} size="sm" variant={scope === s ? "secondary" : "ghost"} onClick={() => { setOverview(null); setFailed(false); setScope(s); }}>
                {s === "mine" ? "My analyses" : "District (incl. citizen reports)"}
              </Button>
            ))}
          </div>
        )}
      </div>

      {failed && <p className="rounded-lg border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm text-red-400">Could not load the graph. Check that the backend is running.</p>}
      {!overview && !failed && <ListSkeleton />}

      {overview && data && (
        <>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {[["Nodes", overview.summary.nodes], ["Connections", overview.summary.edges], ["Reused indicators", overview.summary.indicators_reused], ["Proposed groups", overview.campaigns.length]].map(([label, value]) => (
              <Card key={label}><CardContent className="p-4"><p className="text-xs text-muted-foreground">{label}</p><p className="text-2xl font-bold">{Number(value).toLocaleString()}</p></CardContent></Card>
            ))}
          </div>

          <form className="flex flex-wrap gap-2" onSubmit={(e) => { e.preventDefault(); void search(); }}>
            <input aria-label="Find a link, number, handle, reference or analysis id" value={query} onChange={(e) => setQuery(e.target.value)} maxLength={300}
              placeholder="Find a link, number, UPI handle, SK- reference or analysis id" className="h-9 min-w-0 flex-1 rounded-md border border-input bg-background px-3 text-sm" />
            <Button type="submit" size="sm" disabled={busy || !query.trim()}><Search className="mr-1 size-3.5" />Find</Button>
            <Button type="button" size="sm" variant="ghost" onClick={reset}>Show overview</Button>
          </form>

          <div className="grid gap-4 lg:grid-cols-[1fr_20rem]">
            <GraphView data={data} selected={selected?.id ?? null} onSelect={setSelected} />
            <Card>
              <CardHeader className="pb-2"><CardTitle className="text-base">Selected</CardTitle></CardHeader>
              <CardContent><NodeDetail node={selected} onTree={build} onAsk={ask} busy={busy} /></CardContent>
            </Card>
          </div>

          <NodeReport node={selected} scope={scope} />

          {tree?.narrative && (
            <Card className="border-primary/30">
              <CardHeader className="pb-2">
                <CardTitle className="flex items-center gap-2 text-base">Tree summary {tree.annotated ? <Badge variant="outline" className="border-primary/40 text-primary">AI-annotated</Badge> : <Badge variant="outline">rule-based</Badge>}</CardTitle>
                <CardDescription>{tree.annotated ? "Roles and notes were phrased by an AI model from the facts shown; check them against the nodes." : "Roles and notes come from fixed rules."}</CardDescription>
              </CardHeader>
              <CardContent className="text-sm">{tree.narrative}</CardContent>
            </Card>
          )}

          <div className="grid gap-4 md:grid-cols-2">
            <Card>
              <CardHeader className="pb-2"><CardTitle className="text-base">Reused indicators</CardTitle><CardDescription>Appear in more than one analysis.</CardDescription></CardHeader>
              <CardContent className="space-y-2">
                {overview.hubs.length === 0 && <p className="text-sm text-muted-foreground">None yet.</p>}
                {overview.hubs.map((h) => (
                  <button key={h.id} type="button" onClick={() => { setSelected(h); void build(h.id); }} className="flex w-full items-center justify-between gap-2 rounded-lg border border-border px-3 py-2 text-left text-xs hover:bg-secondary/50">
                    <span className="min-w-0 break-all font-mono">{h.label}</span><Badge variant="outline">{h.analyses}×</Badge>
                  </button>
                ))}
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="pb-2"><CardTitle className="text-base">Proposed linked groups</CardTitle><CardDescription>Analysts must confirm. Not established campaigns.</CardDescription></CardHeader>
              <CardContent className="space-y-2">
                {overview.campaigns.length === 0 && <p className="text-sm text-muted-foreground">No group of analyses shares an indicator yet.</p>}
                {overview.campaigns.map((c) => (
                  <button key={c.id} type="button" onClick={() => void build(c.shared_indicators[0].id)} className="w-full space-y-1 rounded-lg border border-border px-3 py-2 text-left text-xs hover:bg-secondary/50">
                    <span className="flex flex-wrap items-center gap-2"><Badge variant="outline">proposed</Badge><span>{c.size} items</span>
                      {Object.entries(c.scam_types).slice(0, 2).map(([t, n]) => <Badge key={t} variant="outline">{t} {n}</Badge>)}</span>
                    <span className="block text-muted-foreground">{c.reasons[0]}</span>
                  </button>
                ))}
              </CardContent>
            </Card>
          </div>
        </>
      )}
    </div>
  );
});
