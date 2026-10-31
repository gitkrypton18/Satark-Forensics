"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { ArrowLeft, Loader2 } from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { RiskBadge } from "@/components/dashboard/result-dossier";
import { DecisionBadge } from "@/components/dashboard/analyst-panel";
import { ApiError, api, type CaseDetail } from "@/lib/api";
import { formatTime } from "@/lib/utils";

export default function CaseDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [detail, setDetail] = useState<CaseDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);

  const [version, setVersion] = useState(0);
  const load = () => setVersion((v) => v + 1);

  useEffect(() => {
    let stop = false;
    api.getCase(id).then(
      (loaded) => { if (!stop) setDetail(loaded); },
      (e) => {
        if (!stop) setError(e instanceof ApiError && e.status === 404 ? "This case was not found, or it belongs to another investigator." : "Could not load this case.");
      },
    );
    return () => { stop = true; };
  }, [id, version]);

  const act = async (work: () => Promise<unknown>, done: string) => {
    try { await work(); toast.success(done); load(); }
    catch (e) { toast.error(e instanceof Error ? e.message : "That did not work."); }
  };

  return (
    <div className="space-y-6">
      <Link href="/cases" className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4" /> Cases
      </Link>
      {error ? (
        <p className="rounded-lg border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm text-red-400">{error}</p>
      ) : !detail ? (
        <div className="flex items-center gap-2 py-16 text-sm text-muted-foreground"><Loader2 className="size-4 animate-spin" /> Loading…</div>
      ) : (
        <>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h2 className="text-xl font-semibold text-foreground">{detail.title}</h2>
              <p className="mt-1 font-mono text-xs text-muted-foreground">Opened {formatTime(detail.created_at)} · {detail.owner}</p>
            </div>
            <div className="flex items-center gap-2">
              <Button asChild size="sm" variant="outline"><a href={`/api/v1/cases/${id}/report.pdf`}>Summary report (PDF)</a></Button>
              <Button asChild size="sm" variant="outline"><Link href="/graph">Link graph</Link></Button>
              <Badge variant="outline" className={detail.status === "open" ? "border-primary/40 text-primary" : "text-muted-foreground"}>{detail.status}</Badge>
              <Button size="sm" variant="outline"
                onClick={() => act(() => api.updateCase(id, { status: detail.status === "open" ? "closed" : "open" }), detail.status === "open" ? "Case closed." : "Case reopened.")}>
                {detail.status === "open" ? "Close case" : "Reopen"}
              </Button>
            </div>
          </div>

          <Card>
            <CardContent className="p-0">
              {detail.jobs.length === 0 ? (
                <p className="px-4 py-12 text-center text-sm text-muted-foreground">No assessments in this case yet. Open an assessment and use “Case” to add it.</p>
              ) : (
                <ul className="divide-y divide-border">
                  {detail.jobs.map((j) => (
                    <li key={j.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
                      <Link href={`/history/${j.id}`} className="min-w-0 flex-1 hover:underline">
                        <span className="flex flex-wrap items-center gap-2">
                          <Badge variant="outline">{j.kind ?? "—"}</Badge>
                          <RiskBadge level={j.risk_level} finished={j.status !== "queued" && j.status !== "running"} />
                          <DecisionBadge value={j.decision} />
                        </span>
                        <span className="mt-1 block font-mono text-xs text-muted-foreground">{formatTime(j.created_at)}</span>
                      </Link>
                      <Button size="sm" variant="ghost" onClick={() => act(() => api.removeFromCase(id, j.id), "Removed from the case.")}>Remove</Button>
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>

          <div className="border-t border-border pt-4">
            {confirmDelete ? (
              <span className="flex items-center gap-2 text-sm">
                <span className="text-muted-foreground">Delete this case? The assessments in it are kept.</span>
                <Button size="sm" variant="destructive" onClick={async () => { try { await api.deleteCase(id); router.push("/cases"); } catch (e) { toast.error(e instanceof Error ? e.message : "Could not delete."); } }}>Delete case</Button>
                <Button size="sm" variant="ghost" onClick={() => setConfirmDelete(false)}>Cancel</Button>
              </span>
            ) : (
              <Button size="sm" variant="ghost" onClick={() => setConfirmDelete(true)}>Delete case…</Button>
            )}
          </div>
        </>
      )}
    </div>
  );
}
