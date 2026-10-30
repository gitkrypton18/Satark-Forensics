"use client";

import React, { useCallback, useEffect, useState } from "react";
import { KeyRound, Loader2, RefreshCw, Server, ShieldCheck } from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/lib/auth";
import { api, fetchHealth, type Health } from "@/lib/api";
import { cn } from "@/lib/utils";

export const SettingsSection = React.memo(function SettingsSection() {
  const { user, logout } = useAuth();
  const [health, setHealth] = useState<Health | null | undefined>(undefined);
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [saving, setSaving] = useState(false);

  const probe = useCallback(() => {
    setHealth(undefined);
    fetchHealth().then(setHealth);
  }, []);
  useEffect(probe, [probe]);

  const changePassword = async (event: React.FormEvent) => {
    event.preventDefault();
    if (next.length < 10) { toast.error("The new password must be at least 10 characters."); return; }
    if (next !== confirm) { toast.error("The new password and its confirmation do not match."); return; }
    setSaving(true);
    try {
      const res = await api.changePassword(current, next);
      // The server ended every older session; keep this one by storing the fresh token.
      window.localStorage.setItem("backend_token", res.access_token);
      toast.success("Password updated. Other devices have been signed out.");
      setCurrent(""); setNext(""); setConfirm("");
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Could not update the password.");
    } finally {
      setSaving(false);
    }
  };

  const ok = health?.status === "ok";

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold text-foreground">Settings</h2>
        <p className="mt-1 text-sm text-muted-foreground">Your account and the state of the analysis service.</p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base"><ShieldCheck className="size-4 text-emerald-500" /> Account</CardTitle>
            <CardDescription>Signed in as {user?.username}.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center gap-2 text-sm">
              <span className="text-muted-foreground">Role</span>
              <Badge variant="outline" className="capitalize">{user?.role}</Badge>
            </div>
            <Button variant="outline" size="sm" onClick={logout}>Sign out</Button>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center gap-2">
            <Server className="size-5 text-emerald-500" />
            <div>
              <CardTitle className="text-base">Service status</CardTitle>
              <CardDescription>Database and model registry.</CardDescription>
            </div>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="flex items-center gap-2 text-sm">
              <span className={cn("size-2.5 animate-pulse rounded-full", health === undefined ? "bg-zinc-500" : ok ? "bg-emerald-500" : "bg-red-500")} />
              <span className="text-foreground">
                {health === undefined ? "Checking…" : health === null ? "Service unreachable" : ok ? "All checks passed" : "Not ready"}
              </span>
            </div>
            {health?.checks && Object.entries(health.checks).map(([name, check]) => (
              <div key={name} className="flex items-center justify-between text-xs text-muted-foreground">
                <span className="capitalize">{name.replace(/_/g, " ")}</span>
                <span className={cn("font-mono", check.ok ? "text-emerald-400" : "text-red-400")}>{check.ok ? "ok" : check.detail}</span>
              </div>
            ))}
            <Button variant="outline" size="sm" onClick={probe} disabled={health === undefined}>
              <RefreshCw className={cn("mr-2 size-3.5", health === undefined && "animate-spin")} /> Re-check
            </Button>
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base"><KeyRound className="size-4 text-emerald-500" /> Change password</CardTitle>
            <CardDescription>Changing it signs out your other sessions.</CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={changePassword} className="grid gap-4 md:grid-cols-3">
              <div className="space-y-1.5">
                <Label htmlFor="cur">Current password</Label>
                <Input id="cur" type="password" autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="new">New password</Label>
                <Input id="new" type="password" autoComplete="new-password" value={next} onChange={(e) => setNext(e.target.value)} placeholder="At least 10 characters" />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="conf">Confirm new password</Label>
                <Input id="conf" type="password" autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} />
              </div>
              <div className="md:col-span-3">
                <Button type="submit" disabled={saving || !current || !next} className="bg-emerald-600 text-white hover:bg-emerald-700">
                  {saving ? <><Loader2 className="mr-2 size-4 animate-spin" /> Saving…</> : "Update password"}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      </div>
    </div>
  );
});
