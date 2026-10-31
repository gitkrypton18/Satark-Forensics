"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Loader2, Megaphone, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/lib/auth";
import { api, type Advisory, type AdvisorySeverity } from "@/lib/api";
import { cn, formatTime } from "@/lib/utils";

const SEVERITIES: AdvisorySeverity[] = ["info", "warning", "urgent"];
const STYLE: Record<AdvisorySeverity, string> = {
  info: "border-sky-500/40 text-sky-400", warning: "border-amber-500/40 text-amber-400", urgent: "border-red-500/40 text-red-400",
};
const field = "h-9 w-full rounded-md border border-input bg-background px-2 text-sm";
const area = "min-h-20 w-full rounded-md border border-input bg-background px-2 py-1 text-sm";

export default function AdvisoriesPage() {
  const { user } = useAuth();
  const router = useRouter();
  const [rows, setRows] = useState<Advisory[] | null>(null);
  const [severity, setSeverity] = useState<AdvisorySeverity>("warning");
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [hi, setHi] = useState({ title: "", body: "" });
  const [gu, setGu] = useState({ title: "", body: "" });
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (user && user.role !== "admin") router.replace("/dashboard");
  }, [user, router]);

  const load = useCallback(() => {
    api.advisories().then(setRows, (error) => {
      toast.error(error instanceof Error ? error.message : "Could not load alerts.");
      setRows([]);
    });
  }, []);
  useEffect(load, [load]);

  const publish = async () => {
    setSaving(true);
    try {
      await api.createAdvisory({
        severity, title, body,
        ...(hi.title.trim() && hi.body.trim() ? { hi } : {}),
        ...(gu.title.trim() && gu.body.trim() ? { gu } : {}),
      });
      toast.success("Published. It now shows on the public pages.");
      setTitle(""); setBody(""); setHi({ title: "", body: "" }); setGu({ title: "", body: "" });
      load();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Could not publish.");
    } finally {
      setSaving(false);
    }
  };

  const toggle = async (item: Advisory) => {
    try { await api.setAdvisoryActive(item.id, !item.active); load(); } catch (error) { toast.error(error instanceof Error ? error.message : "Could not update."); }
  };
  const remove = async (item: Advisory) => {
    try { await api.deleteAdvisory(item.id); load(); } catch (error) { toast.error(error instanceof Error ? error.message : "Could not delete."); }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold text-foreground">Public Alerts</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          Warnings you publish here appear at the top of the public Check, Learn and Report pages. Keep them factual and free of names, phone numbers and case details.
        </p>
      </div>
      <Card>
        <CardHeader><CardTitle className="text-base">New alert</CardTitle></CardHeader>
        <CardContent className="space-y-3 text-sm">
          <div className="flex flex-wrap gap-2">
            {SEVERITIES.map((s) => (
              <button key={s} onClick={() => setSeverity(s)} aria-pressed={severity === s}
                className={cn("rounded-lg border px-3 py-1.5 text-xs capitalize", severity === s ? STYLE[s] + " bg-secondary" : "border-border text-muted-foreground")}>{s}</button>
            ))}
          </div>
          <input className={field} placeholder="Title (English)" maxLength={120} value={title} onChange={(e) => setTitle(e.target.value)} aria-label="Title in English" />
          <textarea className={area} placeholder="What people should watch for and do (English)" maxLength={1200} value={body} onChange={(e) => setBody(e.target.value)} aria-label="Message in English" />
          <details className="rounded-lg border border-border p-3">
            <summary className="cursor-pointer text-muted-foreground">Hindi and Gujarati versions (optional; a version needs both title and message)</summary>
            <div className="mt-3 space-y-2">
              <input className={field} placeholder="शीर्षक (हिन्दी)" maxLength={120} value={hi.title} onChange={(e) => setHi({ ...hi, title: e.target.value })} aria-label="Title in Hindi" />
              <textarea className={area} placeholder="संदेश (हिन्दी)" maxLength={1200} value={hi.body} onChange={(e) => setHi({ ...hi, body: e.target.value })} aria-label="Message in Hindi" />
              <input className={field} placeholder="શીર્ષક (ગુજરાતી)" maxLength={120} value={gu.title} onChange={(e) => setGu({ ...gu, title: e.target.value })} aria-label="Title in Gujarati" />
              <textarea className={area} placeholder="સંદેશ (ગુજરાતી)" maxLength={1200} value={gu.body} onChange={(e) => setGu({ ...gu, body: e.target.value })} aria-label="Message in Gujarati" />
            </div>
          </details>
          <Button onClick={publish} disabled={saving || title.trim().length < 3 || body.trim().length < 10}>{saving ? "Publishing…" : "Publish"}</Button>
        </CardContent>
      </Card>
      <Card>
        <CardContent className="p-0">
          {rows === null ? (
            <div className="flex items-center justify-center gap-2 py-12 text-sm text-muted-foreground"><Loader2 className="size-4 animate-spin" /> Loading…</div>
          ) : rows.length === 0 ? (
            <div className="flex flex-col items-center gap-3 py-12 text-center"><Megaphone className="size-9 text-primary/70" /><p className="text-sm text-muted-foreground">No alerts yet.</p></div>
          ) : (
            <ul className="divide-y divide-border">
              {rows.map((item) => (
                <li key={item.id} className="space-y-2 px-4 py-4 text-sm">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="outline" className={cn("capitalize", STYLE[item.severity])}>{item.severity}</Badge>
                    <span className="font-semibold">{item.title}</span>
                    {!item.active && <Badge variant="outline" className="text-muted-foreground">hidden</Badge>}
                    <span className="font-mono text-xs text-muted-foreground">{formatTime(item.created_at)} · {item.created_by}</span>
                  </div>
                  <p className="whitespace-pre-wrap text-muted-foreground">{item.body}</p>
                  <p className="text-xs text-muted-foreground">Translations: {Object.keys(item.translations).join(", ") || "none"}</p>
                  <div className="flex gap-2">
                    <Button size="sm" variant="outline" onClick={() => toggle(item)}>{item.active ? "Hide from public" : "Show to public"}</Button>
                    <Button size="sm" variant="ghost" onClick={() => remove(item)} aria-label="Delete alert"><Trash2 className="size-4" /></Button>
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
