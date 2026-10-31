"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Inbox, Loader2 } from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { ReportTrendsCard } from "@/components/dashboard/report-trends";
import { useAuth } from "@/lib/auth";
import { api, type CitizenReport, type ReportStatus } from "@/lib/api";
import { cn, formatTime } from "@/lib/utils";

const STATUSES: ReportStatus[] = ["new", "reviewing", "forwarded", "closed"];
const STYLE: Record<ReportStatus, string> = {
  new: "border-red-500/40 text-red-400", reviewing: "border-amber-500/40 text-amber-400",
  forwarded: "border-primary/40 text-primary", closed: "text-muted-foreground",
};

export default function ReportsPage() {
  const { user } = useAuth();
  const router = useRouter();
  const [filter, setFilter] = useState<ReportStatus | "all">("all");
  const [rows, setRows] = useState<CitizenReport[] | null>(null);
  const [version, setVersion] = useState(0);
  const [notes, setNotes] = useState<Record<number, string>>({});

  useEffect(() => {
    if (user && user.role !== "admin") router.replace("/dashboard");
  }, [user, router]);

  useEffect(() => {
    let stop = false;
    api.reports(filter === "all" ? undefined : filter).then(
      (list) => { if (!stop) setRows(list); },
      (error) => { if (!stop) { toast.error(error instanceof Error ? error.message : "Could not load reports."); setRows([]); } },
    );
    return () => { stop = true; };
  }, [filter, version]);

  const change = async (id: number, body: { status?: ReportStatus; admin_note?: string }) => {
    try {
      await api.updateReport(id, body);
      toast.success("Saved.");
      setVersion((v) => v + 1);
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Could not save.");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold text-foreground">Citizen Reports</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          Incident reports citizens chose to send, with their consent. These are not police complaints: forward serious cases to the cyber cell or 1930 / cybercrime.gov.in and record it here.
        </p>
      </div>
      <ReportTrendsCard key={version} />
      <div className="flex flex-wrap gap-2">
        {(["all", ...STATUSES] as const).map((s) => (
          <button key={s} onClick={() => { setRows(null); setFilter(s); }} aria-pressed={filter === s}
            className={cn("rounded-lg border px-3 py-1.5 text-xs capitalize", filter === s ? "border-primary/60 bg-primary/10 text-primary" : "border-border text-muted-foreground")}>{s}</button>
        ))}
      </div>
      <Card>
        <CardContent className="p-0">
          {rows === null ? (
            <div className="flex items-center justify-center gap-2 py-16 text-sm text-muted-foreground"><Loader2 className="size-4 animate-spin" /> Loading…</div>
          ) : rows.length === 0 ? (
            <div className="flex flex-col items-center gap-3 py-16 text-center"><Inbox className="size-10 text-primary/70" /><p className="text-sm text-muted-foreground">No reports.</p></div>
          ) : (
            <ul className="divide-y divide-border">
              {rows.map((r) => (
                <li key={r.id} className="space-y-3 px-4 py-4 text-sm">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono font-semibold">{r.reference}</span>
                    <Badge variant="outline" className={STYLE[r.status]}>{r.status}</Badge>
                    {r.scam_type && <Badge variant="outline">{r.scam_type}</Badge>}
                    {r.reporter_type && <Badge variant="outline">{r.reporter_type.replace(/_/g, " ")}</Badge>}
                    {r.risk_level && <Badge variant="outline">{r.risk_level.replace(/_/g, " ")}</Badge>}
                    <span className="font-mono text-xs text-muted-foreground">{formatTime(r.created_at)}</span>
                  </div>
                  <dl className="grid gap-x-4 gap-y-1 sm:grid-cols-[8rem_1fr]">
                    <dt className="text-muted-foreground">When / how</dt><dd>{[r.incident_when, r.channel].filter(Boolean).join(" · ") || "—"}</dd>
                    <dt className="text-muted-foreground">Amount lost</dt><dd>{r.amount_lost || "—"}</dd>
                    <dt className="text-muted-foreground">Contact</dt><dd className="break-all">{r.contact || "not given"}</dd>
                    <dt className="text-muted-foreground">Details</dt><dd className="whitespace-pre-wrap break-words">{r.details || "—"}</dd>
                    {r.indicators.length > 0 && (<><dt className="text-muted-foreground">Seen</dt><dd className="break-all font-mono text-xs">{r.indicators.join("  ")}</dd></>)}
                  </dl>
                  <div className="flex flex-wrap items-center gap-2">
                    {STATUSES.filter((s) => s !== r.status).map((s) => (
                      <Button key={s} size="sm" variant="outline" className="capitalize" onClick={() => change(r.id, { status: s })}>Mark {s}</Button>
                    ))}
                  </div>
                  <div className="flex gap-2">
                    <input aria-label="Note" maxLength={2000} defaultValue={r.admin_note} onChange={(e) => setNotes((n) => ({ ...n, [r.id]: e.target.value }))}
                      placeholder="Note (for example: forwarded to SP cyber cell on …)" className="h-9 min-w-0 flex-1 rounded-md border border-input bg-background px-2 text-sm" />
                    <Button size="sm" variant="ghost" disabled={notes[r.id] === undefined} onClick={() => change(r.id, { admin_note: notes[r.id] })}>Save note</Button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
