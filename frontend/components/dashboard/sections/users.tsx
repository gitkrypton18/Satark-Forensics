"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Loader2, ShieldCheck, UserPlus } from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useAuth } from "@/lib/auth";
import { api, type ManagedUser, type Role } from "@/lib/api";
import { cn, formatTime } from "@/lib/utils";

export const UsersSection = React.memo(function UsersSection() {
  const { user } = useAuth();
  const router = useRouter();
  const [users, setUsers] = useState<ManagedUser[] | null>(null);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<Role>("analyst");
  const [saving, setSaving] = useState(false);

  // The server enforces this too; the redirect only avoids showing a page that cannot load.
  useEffect(() => {
    if (user && user.role !== "admin") router.replace("/dashboard");
  }, [user, router]);

  const load = useCallback(() => {
    api.listUsers().then(setUsers).catch((e) => toast.error(e instanceof Error ? e.message : "Could not load investigators."));
  }, []);
  useEffect(() => { if (user?.role === "admin") load(); }, [user, load]);

  const create = async (event: React.FormEvent) => {
    event.preventDefault();
    if (password.length < 10) { toast.error("Password must be at least 10 characters."); return; }
    setSaving(true);
    try {
      await api.createUser(username.trim().toLowerCase(), password, role);
      toast.success(`Account created for ${username.trim().toLowerCase()}.`);
      setUsername(""); setPassword(""); setRole("analyst");
      load();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Could not create the account.");
    } finally {
      setSaving(false);
    }
  };

  const toggle = async (target: ManagedUser) => {
    try {
      await api.setUserDisabled(target.username, !target.disabled);
      toast.success(`${target.username} ${target.disabled ? "enabled" : "disabled"}. Their sessions ${target.disabled ? "can sign in again" : "have ended"}.`);
      load();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Could not update the account.");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold text-foreground">Investigators</h2>
        <p className="mt-1 text-sm text-muted-foreground">Create accounts and end access. Public sign-up is closed.</p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base"><UserPlus className="size-4 text-emerald-500" /> New account</CardTitle>
            <CardDescription>Share the password through a separate channel.</CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={create} className="space-y-4">
              <div className="space-y-1.5">
                <Label htmlFor="new-username">Username</Label>
                <Input id="new-username" autoComplete="off" value={username} onChange={(e) => setUsername(e.target.value)} placeholder="3-64 letters, digits . _ -" />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="new-password">Temporary password</Label>
                <Input id="new-password" type="password" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="At least 10 characters" />
              </div>
              <div className="space-y-1.5">
                <Label>Role</Label>
                <div className="flex gap-2">
                  {(["analyst", "admin"] as Role[]).map((r) => (
                    <button
                      key={r} type="button" onClick={() => setRole(r)} aria-pressed={role === r}
                      className={cn("flex-1 rounded-lg border px-3 py-2 text-sm capitalize transition-colors",
                        role === r ? "border-emerald-500/60 bg-emerald-500/10 text-emerald-400" : "border-border text-muted-foreground hover:bg-secondary/60")}
                    >
                      {r}
                    </button>
                  ))}
                </div>
              </div>
              <Button type="submit" disabled={saving || !username || !password} className="w-full bg-emerald-600 text-white hover:bg-emerald-700">
                {saving ? <><Loader2 className="mr-2 size-4 animate-spin" /> Creating…</> : "Create account"}
              </Button>
            </form>
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardContent className="p-0">
            {users === null ? (
              <div className="flex items-center justify-center gap-2 py-16 text-sm text-muted-foreground"><Loader2 className="size-4 animate-spin" /> Loading…</div>
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Username</TableHead>
                    <TableHead>Role</TableHead>
                    <TableHead>Created</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead className="text-right" />
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {users.map((u) => (
                    <TableRow key={u.username}>
                      <TableCell className="font-mono text-sm">{u.username}</TableCell>
                      <TableCell>
                        <Badge variant="outline" className={cn("gap-1 capitalize", u.role === "admin" && "border-emerald-500/40 text-emerald-400")}>
                          {u.role === "admin" && <ShieldCheck />} {u.role}
                        </Badge>
                      </TableCell>
                      <TableCell className="font-mono text-xs">{formatTime(u.created_at, true)}</TableCell>
                      <TableCell className={cn("text-xs uppercase tracking-wider font-mono", u.disabled ? "text-red-400" : "text-emerald-400")}>{u.disabled ? "disabled" : "active"}</TableCell>
                      <TableCell className="text-right">
                        {u.username !== user?.username && (
                          <Button variant="ghost" size="sm" onClick={() => toggle(u)}>{u.disabled ? "Enable" : "Disable"}</Button>
                        )}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
});
