"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { FolderOpen, Loader2 } from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { useAuth } from "@/lib/auth";
import { api, type CaseSummary } from "@/lib/api";
import { formatTime } from "@/lib/utils";

export const CasesSection = React.memo(function CasesSection() {
  const { user } = useAuth();
  const [cases, setCases] = useState<CaseSummary[] | null>(null);
  const [title, setTitle] = useState("");
  const [creating, setCreating] = useState(false);

  const load = useCallback(async () => {
    try {
      setCases(await api.cases());
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Could not load cases.");
      setCases([]);
    }
  }, []);
  useEffect(() => { void load(); }, [load]);

  const create = async () => {
    if (!title.trim() || creating) return;
    setCreating(true);
    try {
      await api.createCase(title.trim());
      setTitle("");
      await load();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Could not create the case.");
    } finally {
      setCreating(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold text-foreground">Cases</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          {user?.role === "admin" ? "Every investigator's cases." : "Your cases."} A case groups assessments you believe belong together,
          such as one campaign. Add assessments to a case from their dossier.
        </p>
      </div>

      <form className="flex flex-wrap gap-2" onSubmit={(e) => { e.preventDefault(); void create(); }}>
        <input
          aria-label="New case name"
          value={title}
          maxLength={200}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="New case name, e.g. Fake electricity-bill SMS wave"
          className="h-9 min-w-0 flex-1 rounded-md border border-input bg-background px-3 text-sm"
        />
        <Button type="submit" size="sm" disabled={!title.trim() || creating}>Create case</Button>
      </form>

      <Card>
        <CardContent className="p-0">
          {cases === null ? (
            <div className="flex items-center justify-center gap-2 py-16 text-sm text-muted-foreground"><Loader2 className="size-4 animate-spin" /> Loading…</div>
          ) : cases.length === 0 ? (
            <div className="flex flex-col items-center gap-3 py-16 text-center">
              <FolderOpen className="size-10 text-primary/70" />
              <p className="text-sm text-muted-foreground">No cases yet.</p>
            </div>
          ) : (
            <ul className="divide-y divide-border">
              {cases.map((c) => (
                <li key={c.id}>
                  <Link href={`/cases/${c.id}`} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 hover:bg-secondary/50">
                    <span className="min-w-0">
                      <span className="block truncate font-medium text-foreground">{c.title}</span>
                      <span className="font-mono text-xs text-muted-foreground">
                        {c.job_count} assessment{c.job_count === 1 ? "" : "s"} · updated {formatTime(c.updated_at)}
                        {user?.role === "admin" ? ` · ${c.owner}` : ""}
                      </span>
                    </span>
                    <Badge variant="outline" className={c.status === "open" ? "border-primary/40 text-primary" : "text-muted-foreground"}>{c.status}</Badge>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  );
});
