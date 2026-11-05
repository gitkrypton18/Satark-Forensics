"use client";

import React, { useEffect, useState } from "react";
import { Sparkles } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { KIND_LABEL, RISK_RING } from "@/components/graph/graph-view";
import { Briefing } from "@/components/dashboard/copilot-widget";
import { api, type CopilotAnswer, type GraphData, type GraphNode } from "@/lib/api";

function tally<T>(items: T[], key: (item: T) => string | null | undefined): [string, number][] {
  const counts = new Map<string, number>();
  for (const item of items) {
    const k = key(item);
    if (k) counts.set(k, (counts.get(k) ?? 0) + 1);
  }
  return [...counts.entries()].sort((a, b) => b[1] - a[1]);
}

/**
 * A short report on the selected node. The facts come from its neighbourhood in the stored data; the copilot
 * button asks the investigative copilot to explain the same node, and says whether a rule or an AI model answered.
 */
export function NodeReport({ node, scope }: { node: GraphNode | null; scope: "mine" | "all" }) {
  // Keyed so that selecting another node starts with empty state instead of resetting it inside an effect.
  return node ? <NodeReportBody key={`${scope}:${node.id}`} node={node} scope={scope} /> : null;
}

function NodeReportBody({ node, scope }: { node: GraphNode; scope: "mine" | "all" }) {
  const [ego, setEgo] = useState<(GraphData & { found: boolean }) | null>(null);
  const [answer, setAnswer] = useState<CopilotAnswer | null>(null);
  const [asking, setAsking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const id = node.id;

  useEffect(() => {
    let stop = false;
    api.graphEgo(id, 2, scope).then((e) => { if (!stop) setEgo(e); }, () => undefined);
    return () => { stop = true; };
  }, [id, scope]);

  const others = (ego?.nodes ?? []).filter((n) => n.id !== node.id);
  const items = others.filter((n) => n.kind === "job" || n.kind === "report");
  const indicators = others.filter((n) => !["job", "report", "case"].includes(n.kind));
  const cases = others.filter((n) => n.kind === "case");
  const risks = tally(items, (n) => n.risk);
  const types = tally(items, (n) => n.scam_type);
  const decisions = tally(items, (n) => n.decision?.replace(/_/g, " "));

  const ask = async () => {
    setAsking(true); setError(null);
    try {
      setAnswer(await api.copilotQuery("Explain this", "en", node.id));
    } catch (e) {
      setError(e instanceof Error ? e.message : "The copilot could not answer.");
    } finally { setAsking(false); }
  };

  return (
    <Card className="border-primary/30">
      <CardHeader className="pb-2">
        <CardTitle className="flex flex-wrap items-center gap-2 text-base">
          Report on this {KIND_LABEL[node.kind]?.toLowerCase() ?? node.kind}
          <span className="break-all font-mono text-xs font-normal text-muted-foreground">{node.label}</span>
        </CardTitle>
        <CardDescription>Built from what is stored around this node. It describes links between items, not who is behind them.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3 text-sm">
        {!ego && <div className="h-16 animate-pulse rounded-lg bg-secondary/50" />}
        {ego && (
          <>
            <p className="text-muted-foreground">
              Within two hops: <span className="text-foreground">{items.length}</span> assessments or reports, <span className="text-foreground">{indicators.length}</span> other indicators
              {cases.length ? <>, in <span className="text-foreground">{cases.length}</span> case(s)</> : null}.
            </p>
            <div className="flex flex-wrap gap-1.5">
              {risks.map(([r, n]) => <Badge key={r} variant="outline" style={{ borderColor: RISK_RING[r], color: RISK_RING[r] }}>{r.replace(/_/g, " ")} {n}</Badge>)}
              {types.slice(0, 4).map(([t, n]) => <Badge key={t} variant="outline">{t} {n}</Badge>)}
              {decisions.map(([d, n]) => <Badge key={d} variant="outline" className="text-muted-foreground">{d} {n}</Badge>)}
            </div>
            {indicators.length > 0 && (
              <ul className="flex flex-wrap gap-1.5">
                {indicators.slice(0, 8).map((n) => (
                  <li key={n.id} className="max-w-full truncate rounded-md border border-border bg-background/60 px-2 py-0.5 font-mono text-[11px]" title={`${KIND_LABEL[n.kind] ?? n.kind} · in ${n.jobs ?? 1}`}>
                    <span className="text-muted-foreground">{KIND_LABEL[n.kind] ?? n.kind}</span> {n.label} <span className="text-muted-foreground">×{n.jobs ?? 1}</span>
                  </li>
                ))}
              </ul>
            )}
          </>
        )}
        <div className="space-y-2 border-t border-border pt-3">
          <Button size="sm" variant="outline" onClick={() => void ask()} disabled={asking}>
            <Sparkles className="mr-1.5 size-3.5" /> {asking ? "Asking…" : "Explain with the copilot"}
          </Button>
          {error && <p className="text-xs text-red-400">{error}</p>}
          {answer && (
            <div className="space-y-2 rounded-lg border border-border bg-secondary/20 p-3">
              <Badge variant="outline" className={answer.mode === "llm" ? "border-primary/40 text-primary" : ""}>{answer.mode === "llm" ? "AI-phrased from the stored facts" : "Rule-based answer"}</Badge>
              <p className="whitespace-pre-wrap">{answer.answer}</p>
              {answer.briefing && <Briefing b={answer.briefing} />}
              {answer.unknown.length > 0 && <p className="text-xs text-muted-foreground">Not known: {answer.unknown.join("; ")}</p>}
              {answer.citations.length > 0 && <p className="text-xs text-muted-foreground">Based on {answer.citations.length} stored record(s).</p>}
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
