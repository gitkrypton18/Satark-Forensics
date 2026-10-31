"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Loader2, RefreshCw, ScrollText } from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useAuth } from "@/lib/auth";
import { api, type AuditEntry } from "@/lib/api";
import { cn, formatTime } from "@/lib/utils";

const ACTION_STYLE: Record<string, string> = {
  "auth.login_failed": "border-red-500/40 text-red-400",
  "user.disable": "border-amber-500/40 text-amber-400",
  "user.enable": "border-primary/40 text-primary",
  "user.create": "border-primary/40 text-primary",
  "evidence.view": "border-sky-500/40 text-sky-400",
};

/** A short, human-readable summary of an entry's details. */
function summary(entry: AuditEntry): string {
  return Object.entries(entry.detail)
    .map(([key, value]) => `${key}: ${String(value)}`)
    .join(" · ");
}

export const AuditSection = React.memo(function AuditSection() {
  const { user } = useAuth();
  const router = useRouter();
  const [entries, setEntries] = useState<AuditEntry[] | null>(null);
  const [actor, setActor] = useState("");
  const [action, setAction] = useState("");
  const [loading, setLoading] = useState(false);

  // The server enforces this too; the redirect only avoids showing a page that cannot load.
  useEffect(() => {
    if (user && user.role !== "admin") router.replace("/dashboard");
  }, [user, router]);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setEntries(await api.audit(200, actor.trim().toLowerCase() || undefined, action.trim() || undefined));
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Could not load the audit log.");
    } finally {
      setLoading(false);
    }
  }, [actor, action]);

  useEffect(() => {
    if (user?.role === "admin") void load();
    // Filters apply on submit, not on every keystroke.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user]);

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    void load();
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold text-foreground">Audit Log</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          Sign-ins, failed attempts, account changes, submissions and evidence views, newest first.
        </p>
      </div>

      <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
        <div className="space-y-1.5">
          <Label htmlFor="audit-actor">Investigator</Label>
          <Input id="audit-actor" value={actor} onChange={(e) => setActor(e.target.value)} placeholder="username" className="w-44" />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="audit-action">Action starts with</Label>
          <Input id="audit-action" value={action} onChange={(e) => setAction(e.target.value)} placeholder="auth. / user. / job." className="w-48" />
        </div>
        <Button type="submit" variant="outline" disabled={loading}>
          <RefreshCw className={cn("mr-2 size-3.5", loading && "animate-spin")} aria-hidden="true" /> Apply
        </Button>
      </form>

      <Card>
        <CardContent className="p-0">
          {entries === null ? (
            <div className="flex items-center justify-center gap-2 py-16 text-sm text-muted-foreground" role="status">
              <Loader2 className="size-4 animate-spin" aria-hidden="true" /> Loading…
            </div>
          ) : entries.length === 0 ? (
            <div className="flex flex-col items-center gap-3 py-16 text-center">
              <ScrollText className="size-10 text-primary/70" aria-hidden="true" />
              <p className="text-sm text-muted-foreground">No matching entries.</p>
            </div>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>When</TableHead>
                  <TableHead>Investigator</TableHead>
                  <TableHead>Action</TableHead>
                  <TableHead>Details</TableHead>
                  <TableHead>Address</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {entries.map((entry) => (
                  <TableRow key={entry.id}>
                    <TableCell className="whitespace-nowrap font-mono text-xs">{formatTime(entry.at)}</TableCell>
                    <TableCell className="font-mono text-xs">{entry.actor ?? "—"}</TableCell>
                    <TableCell>
                      <Badge variant="outline" className={cn("font-mono text-[11px]", ACTION_STYLE[entry.action])}>{entry.action}</Badge>
                    </TableCell>
                    <TableCell className="max-w-[320px] truncate text-xs text-muted-foreground" title={summary(entry)}>{summary(entry) || "—"}</TableCell>
                    <TableCell className="font-mono text-xs text-muted-foreground">{entry.ip ?? "—"}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>
    </div>
  );
});
