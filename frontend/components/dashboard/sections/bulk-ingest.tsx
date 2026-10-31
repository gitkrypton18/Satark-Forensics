"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle2, Download, FileSpreadsheet, GitFork, Loader2, MessageSquare, Upload } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { api, type BulkResult, type CaseDetail } from "@/lib/api";
import { RiskBadge } from "@/components/dashboard/result-dossier";

const MAX_MB = 2;

/** Ingest a whole dataset: the models analyse every row, then the case summary, graph and copilot work on top of it. */
export const BulkIngestSection = React.memo(function BulkIngestSection() {
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<BulkResult | null>(null);
  const [detail, setDetail] = useState<CaseDetail | null>(null);

  const submit = async () => {
    if (!file || busy) return;
    if (file.size > MAX_MB * 1_000_000) { toast.error(`The file is larger than ${MAX_MB} MB.`); return; }
    setBusy(true); setResult(null); setDetail(null);
    try {
      setResult(await api.bulkIngest(file, title.trim() || undefined));
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Upload failed.");
    } finally { setBusy(false); }
  };

  const caseId = result?.case_id;
  const pending = detail ? detail.jobs.filter((j) => j.status === "queued" || j.status === "running").length : result?.accepted ?? 0;
  useEffect(() => {
    if (!caseId) return;
    let stop = false;
    let timer: ReturnType<typeof setTimeout>;
    const poll = async () => {
      try {
        const d = await api.getCase(caseId);
        if (stop) return;
        setDetail(d);
        if (d.jobs.some((j) => j.status === "queued" || j.status === "running")) timer = setTimeout(poll, 2000);
      } catch { if (!stop) timer = setTimeout(poll, 4000); }
    };
    void poll();
    return () => { stop = true; clearTimeout(timer); };
  }, [caseId]);

  const total = result?.accepted ?? 0;
  const done = total - pending;
  const levels = detail ? detail.jobs.reduce<Record<string, number>>((m, j) => ({ ...m, [j.risk_level ?? "unrated"]: (m[j.risk_level ?? "unrated"] ?? 0) + 1 }), {}) : {};

  return (
    <div className="space-y-6">
      <div>
        <h2 className="flex items-center gap-2 text-xl font-semibold text-foreground"><FileSpreadsheet className="size-5 text-primary" aria-hidden="true" /> Ingest a dataset</h2>
        <p className="mt-1 max-w-2xl text-sm text-muted-foreground">
          Upload a CSV or JSON file of messages, links or emails. Each row is analysed by the models and the rows are grouped into one case. Then you get a summary report, the link graph, and the copilot on top.
        </p>
      </div>
      <Card>
        <CardHeader>
          <CardTitle className="text-base">File</CardTitle>
          <CardDescription>
            CSV with a header containing one of <span className="font-mono">text, message, body, content, sms, url, email</span> and optionally <span className="font-mono">kind</span> (message, url, email, transcript).
            JSON as a list of strings or <span className="font-mono">{"{kind, text}"}</span> objects. Up to 200 rows and {MAX_MB} MB.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <label className="flex cursor-pointer flex-col items-center gap-2 rounded-lg border-2 border-dashed border-border p-8 text-center text-sm text-muted-foreground hover:bg-secondary/40">
            <Upload className="size-8 text-primary" aria-hidden="true" />
            <span>{file ? `${file.name} · ${(file.size / 1024).toFixed(0)} KB` : "Choose a CSV or JSON file"}</span>
            <input type="file" accept=".csv,.json" className="sr-only" onChange={(e) => { setFile(e.target.files?.[0] ?? null); setResult(null); setDetail(null); }} />
          </label>
          <input aria-label="Name for the case" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={200} placeholder="Case name (optional)" className="h-9 w-full rounded-md border border-input bg-background px-3 text-sm" />
          <div className="flex justify-end">
            <Button onClick={submit} disabled={!file || busy}>{busy ? <><Loader2 className="mr-2 size-4 animate-spin" />Uploading…</> : "Analyse dataset"}</Button>
          </div>
        </CardContent>
      </Card>

      {result && (
        <Card className="border-primary/30">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">{pending === 0 ? <CheckCircle2 className="size-5 text-primary" aria-hidden="true" /> : <Loader2 className="size-4 animate-spin" aria-hidden="true" />}{result.title}</CardTitle>
            <CardDescription>{result.accepted} rows accepted{result.skipped_count ? `, ${result.skipped_count} skipped` : ""}. {pending === 0 ? "All analysed." : `${done} of ${total} analysed…`}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <Progress value={total ? (done / total) * 100 : 0} className="h-2" />
            {result.skipped.length > 0 && (
              <details className="text-xs text-muted-foreground"><summary className="cursor-pointer">Skipped rows</summary>
                <ul className="mt-1 list-disc pl-5">{result.skipped.map((s) => <li key={s.row}>Row {s.row}: {s.reason}</li>)}</ul></details>
            )}
            {detail && pending === 0 && (
              <div className="flex flex-wrap gap-2 text-xs">
                {(["high", "medium", "low", "insufficient_evidence"] as const).map((l) => <span key={l} className="flex items-center gap-1"><RiskBadge level={l} finished /> {levels[l] ?? 0}</span>)}
              </div>
            )}
            <div className="flex flex-wrap gap-2">
              <Button asChild size="sm" variant="outline"><Link href={`/cases/${result.case_id}`}>Open case</Link></Button>
              <Button asChild size="sm" variant="outline"><a href={`/api/v1/cases/${result.case_id}/report.pdf`}><Download className="mr-1 size-3.5" />Summary report (PDF)</a></Button>
              <Button asChild size="sm" variant="outline"><Link href="/graph"><GitFork className="mr-1 size-3.5" />Link graph</Link></Button>
              <Button size="sm" variant="outline" onClick={() => window.dispatchEvent(new CustomEvent("satark:ask", { detail: "Give me a summary" }))}><MessageSquare className="mr-1 size-3.5" />Ask the copilot</Button>
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
});
