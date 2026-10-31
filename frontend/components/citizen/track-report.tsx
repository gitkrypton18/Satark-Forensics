"use client";

import { useState } from "react";
import { Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api, type TrackedReport } from "@/lib/api";
import { ui, type Lang, type UiKey } from "@/lib/citizen-content";

const when = (iso: string, lang: Lang) =>
  new Date(iso).toLocaleString(lang === "en" ? "en-IN" : lang === "hi" ? "hi-IN" : "gu-IN", { dateStyle: "medium", timeStyle: "short" });

/** A citizen looks up the status of a report they sent, using the reference they were given. */
export function TrackReport({ lang }: { lang: Lang }) {
  const [reference, setReference] = useState("");
  const [busy, setBusy] = useState(false);
  const [found, setFound] = useState<TrackedReport | null>(null);
  const [problem, setProblem] = useState<UiKey | null>(null);

  const look = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!reference.trim()) return;
    setBusy(true);
    setFound(null);
    setProblem(null);
    try {
      setFound(await api.trackReport(reference));
    } catch (error) {
      const text = error instanceof Error ? error.message : "";
      setProblem(/not found|no report/i.test(text) ? "trackNotFound" : "trackFailed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card>
      <CardHeader><CardTitle className="text-base">{ui("trackTitle", lang)}</CardTitle></CardHeader>
      <CardContent className="space-y-3 text-sm">
        <p className="text-muted-foreground">{ui("trackIntro", lang)}</p>
        <form onSubmit={look} className="flex flex-wrap gap-2">
          <input
            value={reference} onChange={(e) => setReference(e.target.value)} maxLength={20} autoComplete="off" spellCheck={false}
            placeholder="SK-XXXXXXXX" aria-label={ui("trackTitle", lang)}
            className="h-10 min-w-0 flex-1 rounded-md border border-input bg-background px-3 font-mono uppercase"
          />
          <Button type="submit" disabled={busy || !reference.trim()}>
            {busy ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : ui("trackButton", lang)}
          </Button>
        </form>
        <div aria-live="polite">
          {problem && <p className="text-amber-400">{ui(problem, lang)}</p>}
          {found && (
            <div className="space-y-1 rounded-lg border border-primary/40 bg-primary/10 p-3">
              <p className="font-mono font-semibold">{found.reference}</p>
              <p className="font-medium text-primary">{ui(`status_${found.status}` as UiKey, lang)}</p>
              <p className="text-xs text-muted-foreground">
                {ui("trackReceived", lang)}: {when(found.received_at, lang)} · {ui("trackUpdated", lang)}: {when(found.updated_at, lang)}
              </p>
              <p className="text-xs text-muted-foreground">{ui("trackNote", lang)}</p>
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
