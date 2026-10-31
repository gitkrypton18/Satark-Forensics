"use client";

import { useEffect, useState } from "react";
import { Send } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { ui, type Lang } from "@/lib/citizen-content";

interface Msg { q: string; a?: string; none?: boolean }

/** Public help bot: answers common questions from a fixed FAQ (no AI model, nothing stored). */
export function HelpBot({ lang }: { lang: Lang }) {
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [chips, setChips] = useState<string[]>([]);

  useEffect(() => {
    let stop = false;
    api.publicHelpSuggestions(lang).then((c) => { if (!stop) setChips(c); }, () => { if (!stop) setChips([]); });
    return () => { stop = true; };
  }, [lang]);

  const ask = async (text: string) => {
    const q = text.trim();
    if (!q || busy) return;
    setBusy(true); setDraft("");
    setMsgs((m) => [...m.slice(-3), { q }]);
    try {
      const r = await api.publicHelp(q, lang);
      setMsgs((m) => m.map((x, i) => (i === m.length - 1 ? { ...x, a: r.answer, none: !r.matched } : x)));
    } catch {
      setMsgs((m) => m.map((x, i) => (i === m.length - 1 ? { ...x, a: ui("helpFailed", lang), none: true } : x)));
    } finally { setBusy(false); }
  };

  return (
    <Card>
      <CardHeader><CardTitle className="text-base">{ui("helpTitle", lang)}</CardTitle></CardHeader>
      <CardContent className="space-y-3 text-sm">
        <p className="text-xs text-muted-foreground">{ui("helpHint", lang)}</p>
        <div className="flex flex-wrap gap-1.5" aria-label={ui("helpTitle", lang)}>
          {chips.map((c) => <button key={c} type="button" onClick={() => void ask(c)} className="rounded-full border border-border px-2.5 py-1 text-xs text-muted-foreground hover:bg-secondary/60">{c}</button>)}
        </div>
        <div className="space-y-2" aria-live="polite">
          {msgs.map((m, i) => (
            <div key={i} className="space-y-1">
              <p className="ml-6 rounded-lg bg-primary/10 px-3 py-2">{m.q}</p>
              {m.a ? <p className={`rounded-lg border px-3 py-2 ${m.none ? "border-amber-500/40 bg-amber-500/10" : "border-border bg-secondary/30"}`}>{m.a}</p> : <p className="text-muted-foreground">…</p>}
            </div>
          ))}
        </div>
        <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); void ask(draft); }}>
          <input value={draft} onChange={(e) => setDraft(e.target.value)} maxLength={400} aria-label={ui("helpPlaceholder", lang)} placeholder={ui("helpPlaceholder", lang)} className="h-9 min-w-0 flex-1 rounded-md border border-input bg-background px-3" />
          <Button type="submit" size="icon" disabled={busy || !draft.trim()} aria-label={ui("helpAsk", lang)}><Send className="size-4" /></Button>
        </form>
      </CardContent>
    </Card>
  );
}
