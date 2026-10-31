"use client";

/**
 * The analyst's side of an assessment: record a decision (the model never decides), see other analyses that
 * share the same indicators, file the job into a case, or delete it with its stored evidence.
 */
import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { FolderPlus, Gavel, Link2, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Textarea } from "@/components/ui/textarea";
import { RiskBadge } from "@/components/dashboard/result-dossier";
import { api, type CaseSummary, type Decision, type DecisionValue, type Related } from "@/lib/api";
import { cn, formatTime } from "@/lib/utils";

export const DECISION_LABEL: Record<DecisionValue, string> = {
  confirmed_fraud: "Confirmed fraud",
  suspicious: "Suspicious",
  not_fraud: "Not fraud",
  needs_more_information: "Needs more information",
};
const DECISION_STYLE: Record<DecisionValue, string> = {
  confirmed_fraud: "border-red-500/40 text-red-400",
  suspicious: "border-amber-500/40 text-amber-400",
  not_fraud: "border-primary/40 text-primary",
  needs_more_information: "border-sky-500/40 text-sky-400",
};

export function DecisionBadge({ value }: { value: DecisionValue | null }) {
  if (!value) return <Badge variant="outline" className="text-muted-foreground">No decision</Badge>;
  return <Badge variant="outline" className={DECISION_STYLE[value]}>{DECISION_LABEL[value]}</Badge>;
}

export function AnalystPanel({ jobId, hasEvidenceFile }: { jobId: string; hasEvidenceFile: boolean }) {
  const router = useRouter();
  const [decisions, setDecisions] = useState<Decision[] | null>(null);
  const [related, setRelated] = useState<Related | null>(null);
  const [cases, setCases] = useState<CaseSummary[]>([]);
  const [choice, setChoice] = useState<DecisionValue | null>(null);
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState(false);
  const [caseId, setCaseId] = useState("");
  const [newTitle, setNewTitle] = useState("");
  const [confirmDelete, setConfirmDelete] = useState(false);

  const [version, setVersion] = useState(0);
  const load = () => setVersion((v) => v + 1);

  useEffect(() => {
    let stop = false;
    Promise.all([api.decisions(jobId), api.related(jobId), api.cases()]).then(
      ([d, r, c]) => {
        if (stop) return;
        setDecisions(d); setRelated(r); setCases(c.filter((x) => x.status === "open"));
      },
      (error) => { if (!stop) toast.error(error instanceof Error ? error.message : "Could not load the analyst panel."); },
    );
    return () => { stop = true; };
  }, [jobId, version]);

  const save = async () => {
    if (!choice || saving) return;
    setSaving(true);
    try {
      await api.addDecision(jobId, choice, note.trim());
      setChoice(null); setNote("");
      toast.success("Decision recorded.");
      load();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Could not record the decision.");
    } finally {
      setSaving(false);
    }
  };

  const addToCase = async () => {
    try {
      let target = caseId;
      if (!target && newTitle.trim()) target = (await api.createCase(newTitle.trim())).id;
      if (!target) return;
      await api.addToCase(target, jobId);
      setCaseId(""); setNewTitle("");
      toast.success("Added to the case.");
      load();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Could not add to the case.");
    }
  };

  const remove = async () => {
    try {
      await api.deleteJob(jobId);
      toast.success("Assessment deleted.");
      router.push("/history");
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Could not delete.");
    }
  };

  const latest = decisions?.[0]?.decision ?? null;

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base"><Gavel className="size-4 text-primary" aria-hidden="true" /> Your decision</CardTitle>
          <CardDescription>The model only rates risk signals. The call is yours; every change is kept and audited.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex items-center gap-2 text-sm"><span className="text-muted-foreground">Current:</span><DecisionBadge value={latest} /></div>
          <div className="flex flex-wrap gap-2" role="group" aria-label="Decision">
            {(Object.keys(DECISION_LABEL) as DecisionValue[]).map((value) => (
              <button
                key={value}
                type="button"
                aria-pressed={choice === value}
                onClick={() => setChoice(value)}
                className={cn(
                  "rounded-lg border px-3 py-1.5 text-xs transition-colors",
                  choice === value ? DECISION_STYLE[value] + " bg-secondary/60" : "border-border text-muted-foreground hover:bg-secondary/60 hover:text-foreground",
                )}
              >
                {DECISION_LABEL[value]}
              </button>
            ))}
          </div>
          <Textarea
            aria-label="Reason for the decision"
            rows={3}
            maxLength={2000}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Why? For example: the bank confirmed it did not send this."
            className="text-sm"
          />
          <Button size="sm" onClick={save} disabled={!choice || saving}>{saving ? "Saving…" : "Record decision"}</Button>
          {decisions && decisions.length > 0 && (
            <ul className="space-y-2 border-t border-border pt-3 text-xs">
              {decisions.map((d) => (
                <li key={d.id} className="space-y-0.5">
                  <span className="flex flex-wrap items-center gap-2"><DecisionBadge value={d.decision} /><span className="font-mono text-muted-foreground">{d.actor} · {formatTime(d.created_at)}</span></span>
                  {d.note && <span className="block whitespace-pre-wrap break-words text-muted-foreground">{d.note}</span>}
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>

      <div className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base"><Link2 className="size-4 text-primary" aria-hidden="true" /> Related analyses</CardTitle>
            <CardDescription>{related?.meaning ?? "Other analyses that contain the same link, sender, number, payment handle or file."}</CardDescription>
          </CardHeader>
          <CardContent>
            {related === null ? <p className="text-sm text-muted-foreground">Loading…</p>
              : related.related.length === 0 ? <p className="text-sm text-muted-foreground">No other analysis shares an indicator with this one.</p>
                : (
                  <ul className="space-y-2">
                    {related.related.map((r) => (
                      <li key={r.id}>
                        <Link href={`/history/${r.id}`} className="block space-y-1 rounded-lg border border-border bg-secondary/40 px-3 py-2 hover:bg-secondary/70">
                          <span className="flex flex-wrap items-center gap-2 text-xs">
                            <RiskBadge level={r.risk_level} finished /><DecisionBadge value={r.decision} />
                            <span className="font-mono text-muted-foreground">{formatTime(r.created_at)}</span>
                          </span>
                          <span className="block break-all font-mono text-[11px] text-muted-foreground">
                            shares {r.shared.map((s) => `${s.type.replace(/_/g, " ")} ${s.value}`).join("; ")}
                          </span>
                        </Link>
                      </li>
                    ))}
                  </ul>
                )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base"><FolderPlus className="size-4 text-primary" aria-hidden="true" /> Case</CardTitle>
            <CardDescription>Group assessments you believe belong together.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            {related && related.cases.length > 0 && (
              <p className="flex flex-wrap gap-2">
                {related.cases.map((c) => <Link key={c.id} href={`/cases/${c.id}`}><Badge variant="outline" className="hover:bg-secondary/60">{c.title}</Badge></Link>)}
              </p>
            )}
            <div className="flex flex-wrap items-center gap-2">
              <select
                aria-label="Add to an existing case"
                value={caseId}
                onChange={(e) => { setCaseId(e.target.value); setNewTitle(""); }}
                className="h-9 min-w-0 flex-1 rounded-md border border-input bg-background px-2 text-sm"
              >
                <option value="">Choose an open case…</option>
                {cases.map((c) => <option key={c.id} value={c.id}>{c.title}</option>)}
              </select>
              <span className="text-xs text-muted-foreground">or</span>
              <input
                aria-label="Name for a new case"
                value={newTitle}
                maxLength={200}
                onChange={(e) => { setNewTitle(e.target.value); setCaseId(""); }}
                placeholder="New case name"
                className="h-9 min-w-0 flex-1 rounded-md border border-input bg-background px-2 text-sm"
              />
              <Button size="sm" variant="outline" onClick={addToCase} disabled={!caseId && !newTitle.trim()}>Add</Button>
            </div>
          </CardContent>
        </Card>

        <Card className="border-red-500/20">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base"><Trash2 className="size-4 text-red-400" aria-hidden="true" /> Delete this assessment</CardTitle>
            <CardDescription>
              Removes the result and your decisions{hasEvidenceFile ? ", and the stored original file unless another assessment uses the same file" : ""}. This cannot be undone. The deletion itself is recorded in the audit log.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {confirmDelete ? (
              <div className="flex items-center gap-2">
                <Button size="sm" variant="destructive" onClick={remove}>Yes, delete permanently</Button>
                <Button size="sm" variant="ghost" onClick={() => setConfirmDelete(false)}>Cancel</Button>
              </div>
            ) : (
              <Button size="sm" variant="outline" onClick={() => setConfirmDelete(true)}>Delete…</Button>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
