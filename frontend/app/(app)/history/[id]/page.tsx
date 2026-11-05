"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, Loader2 } from "lucide-react";
import { ResultDossier } from "@/components/dashboard/result-dossier";
import { ExplainPanel } from "@/components/dashboard/explain-panel";
import { Button } from "@/components/ui/button";
import { ApiError, api, type Job } from "@/lib/api";

export default function CaseDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let stop = false;
    let timer: ReturnType<typeof setTimeout>;
    const load = async () => {
      try {
        const current = await api.job(id);
        if (stop) return;
        setJob(current);
        if (current.status === "queued" || current.status === "running") timer = setTimeout(load, 2000);
      } catch (e) {
        if (stop) return;
        setError(e instanceof ApiError && e.status === 404 ? "This assessment was not found, or it belongs to another investigator." : "Could not load this assessment.");
      }
    };
    void load();
    return () => { stop = true; clearTimeout(timer); };
  }, [id]);

  return (
    <div className="space-y-6">
      <Link href="/history" className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4" /> Incident Explorer
      </Link>
      {error ? (
        <p className="rounded-lg border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm text-red-400">{error}</p>
      ) : !job ? (
        <div className="flex items-center gap-2 py-16 text-sm text-muted-foreground"><Loader2 className="size-4 animate-spin" /> Loading…</div>
      ) : (
        <div className="space-y-6">
          {job.status === "succeeded" && (
            <div className="flex flex-wrap gap-2">
              <Button asChild size="sm" variant="outline"><a href={`/api/v1/jobs/${job.id}/report.pdf`}>Incident report (PDF)</a></Button>
              <Button asChild size="sm" variant="outline"><a href={`/api/v1/jobs/${job.id}/manifest`} target="_blank" rel="noopener noreferrer">Evidence manifest (SHA-256)</a></Button>
            </div>
          )}
          <ExplainPanel job={job} />
          <ResultDossier job={job} />
        </div>
      )}
    </div>
  );
}
