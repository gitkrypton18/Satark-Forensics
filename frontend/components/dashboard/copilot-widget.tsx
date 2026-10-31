"use client";

/**
 * Investigative copilot: a floating chat on every signed-in page. Answers come from fixed database queries over
 * the user's own analyses (an AI model may only rephrase them, when an administrator has enabled that), always
 * with the records they came from. The Tree tab draws the graph around what the answer was about.
 */
import React, { useCallback, useEffect, useRef, useState } from "react";
import { MessageSquare, Send, Trash2, X } from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { GraphView, NodeDetail } from "@/components/graph/graph-view";
import { api, type CopilotAnswer, type GraphNode, type GraphTree } from "@/lib/api";
import { LANGS, type Lang } from "@/lib/citizen-content";
import { cn } from "@/lib/utils";

interface Turn { q: string; a?: CopilotAnswer; error?: string }
type Tab = "answer" | "evidence" | "tree";

export function CopilotWidget() {
  const [open, setOpen] = useState(false);
  const [lang, setLang] = useState<Lang>("en");
  const [draft, setDraft] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [busy, setBusy] = useState(false);
  const [tab, setTab] = useState<Tab>("answer");
  const [tree, setTree] = useState<GraphTree | null>(null);
  const [picked, setPicked] = useState<GraphNode | null>(null);
  const [llm, setLlm] = useState<boolean | null>(null);
  const end = useRef<HTMLDivElement>(null);

  const last = turns[turns.length - 1]?.a;

  const ask = useCallback(async (text: string) => {
    const q = text.trim();
    if (!q || busy) return;
    setOpen(true); setBusy(true); setDraft(""); setTab("answer"); setTree(null); setPicked(null);
    setTurns((t) => [...t, { q }]);
    try {
      const a = await api.copilotQuery(q, lang);
      setTurns((t) => t.map((x, i) => (i === t.length - 1 ? { ...x, a } : x)));
    } catch (error) {
      const message = error instanceof Error ? error.message : "The copilot could not answer.";
      setTurns((t) => t.map((x, i) => (i === t.length - 1 ? { ...x, error: message } : x)));
    } finally {
      setBusy(false);
      setTimeout(() => end.current?.scrollIntoView({ behavior: "smooth" }), 50);
    }
  }, [busy, lang]);

  useEffect(() => {
    const handler = (event: Event) => void ask(String((event as CustomEvent).detail ?? ""));
    window.addEventListener("satark:ask", handler);
    return () => window.removeEventListener("satark:ask", handler);
  }, [ask]);

  useEffect(() => {
    if (!open || llm !== null) return;
    api.copilotStatus().then((s) => setLlm(s.llm_enabled), () => setLlm(false));
  }, [open, llm]);

  const showTree = async () => {
    setTab("tree");
    if (!last?.tree_entity || tree) return;
    try { setTree(await api.graphTree(last.tree_entity, 2)); } catch { toast.error("Could not build the tree."); }
  };

  const forget = async () => {
    try { await api.copilotForget(); setTurns([]); setTree(null); toast.success("Conversation cleared."); } catch { toast.error("Could not clear."); }
  };

  return (
    <>
      {!open && (
        <button type="button" onClick={() => setOpen(true)} aria-label="Open the investigative copilot"
          className="fixed bottom-5 right-5 z-40 grid size-13 place-items-center rounded-full border border-primary/50 bg-primary text-primary-foreground shadow-lg hover:bg-primary/90">
          <MessageSquare className="size-6" aria-hidden="true" />
        </button>
      )}
      {open && (
        <section aria-label="Investigative copilot" className="fixed inset-x-2 bottom-2 z-50 flex max-h-[85vh] flex-col rounded-xl border border-border bg-background shadow-2xl sm:inset-x-auto sm:bottom-5 sm:right-5 sm:w-[28rem]">
          <header className="flex items-center justify-between gap-2 border-b border-border px-3 py-2">
            <div>
              <p className="text-sm font-semibold">Investigative copilot</p>
              <p className="text-[11px] text-muted-foreground">{llm ? "AI rephrasing on · answers still come from your data" : "Answers come from fixed queries on your data"}</p>
            </div>
            <div className="flex items-center gap-1">
              <select aria-label="Answer language" value={lang} onChange={(e) => setLang(e.target.value as Lang)} className="h-8 rounded-md border border-input bg-background px-1 text-xs">
                {LANGS.map((l) => <option key={l.code} value={l.code}>{l.label}</option>)}
              </select>
              <Button size="icon" variant="ghost" onClick={forget} aria-label="Clear conversation"><Trash2 className="size-4" /></Button>
              <Button size="icon" variant="ghost" onClick={() => setOpen(false)} aria-label="Close the copilot"><X className="size-4" /></Button>
            </div>
          </header>

          <div className="min-h-40 flex-1 space-y-3 overflow-y-auto px-3 py-3 text-sm">
            {turns.length === 0 && <p className="text-muted-foreground">Ask about your analyses in plain English, Hindi or Gujarati. Paste a link, number, UPI handle or analysis id to see where else it appears.</p>}
            {turns.map((t, i) => (
              <div key={i} className="space-y-2">
                <p className="ml-8 rounded-lg bg-primary/10 px-3 py-2">{t.q}</p>
                {t.error && <p className="rounded-lg border border-red-500/40 bg-red-500/10 px-3 py-2 text-red-400">{t.error}</p>}
                {t.a && i === turns.length - 1 && (
                  <div className="space-y-2 rounded-lg border border-border bg-secondary/30 p-3">
                    <div className="flex gap-1" role="tablist">
                      {(["answer", "evidence", "tree"] as const).map((x) => (
                        <button key={x} role="tab" aria-selected={tab === x} onClick={() => (x === "tree" ? void showTree() : setTab(x))}
                          disabled={x === "tree" && !t.a?.tree_entity}
                          className={cn("rounded-md border px-2 py-0.5 text-xs capitalize disabled:opacity-40", tab === x ? "border-primary/60 bg-primary/10 text-primary" : "border-border text-muted-foreground")}>{x}</button>
                      ))}
                      <Badge variant="outline" className="ml-auto font-mono text-[10px]">{t.a.mode === "llm" ? "AI-phrased" : "rules"}</Badge>
                    </div>
                    {tab === "answer" && <p className="whitespace-pre-wrap leading-relaxed">{t.a.answer}</p>}
                    {tab === "evidence" && (
                      <div className="space-y-2 text-xs">
                        {t.a.citations.length === 0 && <p className="text-muted-foreground">This answer is a count or summary and cites no single record.{t.a.unknown.length ? ` Not found: ${t.a.unknown.join(", ")}.` : ""}</p>}
                        {t.a.citations.map((c, n) => (
                          <p key={n} className="break-all"><Badge variant="outline" className="mr-2 text-[10px]">{c.type}</Badge>
                            {c.type === "job" ? <a className="text-primary hover:underline" href={`/history/${c.id}`}>{c.label ?? c.id}</a> : <span className="font-mono">{c.label ?? c.id}</span>}</p>
                        ))}
                        <details><summary className="cursor-pointer text-muted-foreground">Raw records ({t.a.records.length})</summary>
                          <pre className="mt-1 max-h-40 overflow-auto whitespace-pre-wrap break-words rounded bg-black/30 p-2">{JSON.stringify(t.a.records, null, 1)}</pre></details>
                        {t.a.llm?.error && <p className="text-amber-400">AI rephrasing was skipped ({t.a.llm.error}); the answer above is the rule-based one.</p>}
                      </div>
                    )}
                    {tab === "tree" && (!tree ? <p className="text-muted-foreground">Building…</p> : (
                      <div className="space-y-2">
                        <GraphView data={tree} selected={picked?.id ?? tree.root} onSelect={setPicked} height={260} />
                        {tree.narrative && <p className="text-xs text-muted-foreground">{tree.narrative}</p>}
                        <NodeDetail node={picked ?? tree.nodes.find((n) => n.id === tree.root) ?? null} />
                      </div>
                    ))}
                  </div>
                )}
                {!t.a && !t.error && i === turns.length - 1 && <p className="text-muted-foreground">Thinking…</p>}
              </div>
            ))}
            <div ref={end} />
          </div>

          {(turns.length === 0 || last) && (
            <div className="flex gap-1.5 overflow-x-auto px-3 pb-2" aria-label="Suggested questions">
              {(last?.suggestions ?? ["Give me a summary", "Show recent high-risk items", "What scam types do I have?", "Which links are reused?", "Are any analyses linked?"]).map((s) => (
                <button key={s} type="button" onClick={() => void ask(s)} className="shrink-0 rounded-full border border-border px-2.5 py-1 text-[11px] text-muted-foreground hover:bg-secondary/60">{s}</button>
              ))}
            </div>
          )}
          <form className="flex gap-2 border-t border-border p-2" onSubmit={(e) => { e.preventDefault(); void ask(draft); }}>
            <input value={draft} onChange={(e) => setDraft(e.target.value)} maxLength={500} aria-label="Your question" placeholder="Ask about your analyses…" className="h-9 min-w-0 flex-1 rounded-md border border-input bg-background px-3 text-sm" />
            <Button type="submit" size="icon" disabled={busy || !draft.trim()} aria-label="Send"><Send className="size-4" /></Button>
          </form>
        </section>
      )}
    </>
  );
}
