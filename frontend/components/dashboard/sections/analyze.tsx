"use client";

/**
 * Evidence ingestion: paste text or upload a file, submit it as a background job,
 * follow it through queued -> running -> assessed, and show the dossier.
 */
import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { AnimatePresence, motion } from "framer-motion";
import { toast } from "sonner";
import {
  AudioLines, CheckCircle2, FileText, FileUp, Image as ImageIcon, Link2, Loader2, Mail, MessageSquareText, PhoneCall, X,
} from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { EyeSpinner } from "@/components/omni/eye-spinner";
import { ResultDossier } from "@/components/dashboard/result-dossier";
import { ACCEPTED_FILES, ApiError, api, type Job, type TextKind } from "@/lib/api";
import { cn } from "@/lib/utils";

const KINDS: { value: TextKind; label: string; icon: React.ElementType; hint: string }[] = [
  { value: "message", label: "Message / SMS", icon: MessageSquareText, hint: "A suspicious SMS, WhatsApp or chat message." },
  { value: "url", label: "URL", icon: Link2, hint: "A single link. The page itself is not opened." },
  { value: "email", label: "Email text", icon: Mail, hint: "The subject and body of a suspicious email." },
  { value: "transcript", label: "Call transcript", icon: PhoneCall, hint: "The text of a call you already transcribed." },
];

const POLL_MS = 1500;
const GIVE_UP_MS = 6 * 60 * 1000;
const MAX_FILE_MB = 25;

type Stage = "idle" | "submitting" | "queued" | "running";

export const AnalyzeSection = React.memo(function AnalyzeSection() {
  const [mode, setMode] = useState<"text" | "file">("text");
  const [kind, setKind] = useState<TextKind>("message");
  const [text, setText] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [dragging, setDragging] = useState(false);
  const [networkChecks, setNetworkChecks] = useState(false);
  const [stage, setStage] = useState<Stage>("idle");
  const [elapsed, setElapsed] = useState(0);
  const [job, setJob] = useState<Job | null>(null);
  const cancelled = useRef(false);
  // One key per submission attempt: a double click or a retry cannot create a second job.
  const attemptKey = useRef<string | null>(null);

  useEffect(() => {
    cancelled.current = false;
    return () => { cancelled.current = true; };
  }, []);

  const busy = stage !== "idle";
  const ready = mode === "text" ? text.trim().length > 0 : file !== null;

  useEffect(() => {
    if (!busy) return;
    const timer = setInterval(() => setElapsed((s) => s + 1), 1000);
    return () => clearInterval(timer);
  }, [busy]);

  const pick = useCallback((candidate: File | undefined) => {
    if (!candidate) return;
    if (candidate.size > MAX_FILE_MB * 1024 * 1024) {
      toast.error(`That file is larger than ${MAX_FILE_MB} MB.`);
      return;
    }
    const extension = candidate.name.slice(candidate.name.lastIndexOf(".")).toLowerCase();
    if (!ACCEPTED_FILES.split(",").includes(extension)) {
      toast.error("Unsupported file type. Use PNG, JPG, PDF, EML, WAV or MP3.");
      return;
    }
    setFile(candidate);
    attemptKey.current = null;
  }, []);

  const follow = async (id: string) => {
    const started = Date.now();
    while (!cancelled.current) {
      const current = await api.job(id);
      if (current.status === "succeeded" || current.status === "failed") return current;
      setStage(current.status === "running" ? "running" : "queued");
      if (Date.now() - started > GIVE_UP_MS) {
        throw new Error("The analysis is taking longer than expected. Check Case History later.");
      }
      await new Promise((resolve) => setTimeout(resolve, POLL_MS));
    }
    return null;
  };

  const submit = async () => {
    if (!ready || busy) return;
    setJob(null);
    setElapsed(0);
    setStage("submitting");
    attemptKey.current ??= crypto.randomUUID();
    try {
      const created = mode === "text"
        ? await api.submitText(kind, text, attemptKey.current, networkChecks)
        : await api.submitFile(file as File, attemptKey.current, networkChecks);
      const done = await follow(created.id);
      if (!done) return;
      setJob(done);
      attemptKey.current = null; // the next submit is a new analysis
      if (done.status === "failed") toast.error("The analysis could not be completed.");
      else toast.success("Assessment ready.");
    } catch (error) {
      toast.error(error instanceof ApiError || error instanceof Error ? error.message : "Submission failed.");
    } finally {
      setStage("idle");
    }
  };

  const active = KINDS.find((k) => k.value === kind)!;
  const stageLabel =
    stage === "submitting" ? "submitting evidence…" : stage === "queued" ? "queued for analysis…" : "extracting and assessing…";

  return (
    <div className="space-y-6">
      <AnimatePresence>{busy && <EyeSpinner label={stageLabel} detail={`${elapsed}s elapsed`} />}</AnimatePresence>

      <Tabs value={mode} onValueChange={(v) => setMode(v as "text" | "file")}>
        <TabsList>
          <TabsTrigger value="text"><FileText className="size-4" /> Paste text</TabsTrigger>
          <TabsTrigger value="file"><FileUp className="size-4" /> Upload file</TabsTrigger>
        </TabsList>
      </Tabs>

      {mode === "text" ? (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">What are you checking?</CardTitle>
            <div className="mt-3 flex flex-wrap gap-2">
              {KINDS.map(({ value, label, icon: Icon }) => (
                <button
                  key={value}
                  type="button"
                  onClick={() => setKind(value)}
                  aria-pressed={kind === value}
                  className={cn(
                    "flex items-center gap-2 rounded-lg border px-3 py-2 text-sm transition-colors",
                    kind === value
                      ? "border-primary/60 bg-primary/10 text-primary"
                      : "border-border text-muted-foreground hover:bg-secondary/60 hover:text-foreground",
                  )}
                >
                  <Icon className="size-4" /> {label}
                </button>
              ))}
            </div>
            <p className="mt-2 text-xs text-muted-foreground">{active.hint}</p>
          </CardHeader>
          <CardContent>
            <Textarea
              aria-label={`Evidence to analyse: ${active.label}`}
              rows={9}
              value={text}
              onChange={(e) => { setText(e.target.value); attemptKey.current = null; }}
              maxLength={100000}
              placeholder={kind === "url" ? "https://…" : "Paste the suspicious content exactly as received"}
              className="font-mono text-sm"
            />
            <p className="mt-2 text-right font-mono text-[10px] text-muted-foreground">{text.length.toLocaleString()} / 100,000</p>
          </CardContent>
        </Card>
      ) : (
        <Card
          className={cn(
            "border-2 border-dashed bg-muted/20 transition-colors",
            dragging ? "border-primary/70 bg-primary/5" : "hover:bg-muted/40",
          )}
          onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => { e.preventDefault(); setDragging(false); pick(e.dataTransfer.files?.[0]); }}
        >
          <CardContent className="relative flex h-60 flex-col items-center justify-center">
            <input
              type="file"
              accept={ACCEPTED_FILES}
              aria-label="Choose an evidence file"
              onChange={(e) => pick(e.target.files?.[0])}
              className="absolute inset-0 cursor-pointer opacity-0"
            />
            <FileUp className="mb-4 size-12 animate-pulse text-primary" />
            <h3 className="text-lg font-semibold text-foreground">Drop evidence here, or click to browse</h3>
            <p className="mt-2 max-w-md text-center text-sm text-muted-foreground">
              Screenshots (PNG, JPG), documents (PDF), email files (EML) and call recordings (WAV, MP3). One file, up to {MAX_FILE_MB} MB.
            </p>
            <AnimatePresence>
              {file && (
                <motion.div
                  initial={{ opacity: 0, scale: 0.8 }}
                  animate={{ opacity: 1, scale: 1 }}
                  exit={{ opacity: 0, scale: 0.8 }}
                  className="pointer-events-none mt-4 flex items-center gap-2 rounded-full border border-primary/20 bg-primary/10 px-3 py-1 font-mono text-xs text-primary"
                >
                  <CheckCircle2 className="size-3" /> {file.name} · {(file.size / 1024).toFixed(0)} KB
                </motion.div>
              )}
            </AnimatePresence>
          </CardContent>
          {file && (
            <div className="flex justify-center pb-4">
              <Button variant="ghost" size="sm" onClick={() => setFile(null)}><X className="size-3.5" /> Remove file</Button>
            </div>
          )}
        </Card>
      )}

      <div className="grid gap-4 md:grid-cols-3">
        {[
          { icon: ImageIcon, title: "Screenshots & PDFs", body: "Text is read with OCR in English, Hindi and Gujarati, then assessed." },
          { icon: AudioLines, title: "Call recordings", body: "Audio is transcribed locally, then the transcript is assessed. This can take a minute." },
          { icon: Link2, title: "Links in the evidence", body: "URLs, emails, phone numbers and payment handles are extracted and checked separately." },
        ].map(({ icon: Icon, title, body }) => (
          <Card key={title}>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-sm font-medium">{title}</CardTitle>
              <Icon className="size-4 text-primary" />
            </CardHeader>
            <CardContent><p className="text-xs text-muted-foreground">{body}</p></CardContent>
          </Card>
        ))}
      </div>

      <label className="flex cursor-pointer items-start gap-3 rounded-lg border border-border p-3 text-sm">
        <input
          type="checkbox"
          checked={networkChecks}
          onChange={(e) => { setNetworkChecks(e.target.checked); attemptKey.current = null; }}
          className="mt-0.5 size-4 accent-[var(--primary)]"
        />
        <span>
          <span className="font-medium text-foreground">Also check where the links lead</span>
          <span className="mt-0.5 block text-xs text-muted-foreground">
            The server makes header-only requests to public addresses to see redirects and the TLS certificate. No page is opened or read,
            but the link&apos;s owner may see a request from this server. Off by default; your administrator can disable it entirely.
          </span>
        </span>
      </label>

      <div className="flex items-center justify-between gap-3">
        <p className="text-xs text-muted-foreground">Results are research assessments. Review them before acting.</p>
        <Button
          size="lg"
          onClick={submit}
          disabled={!ready || busy}
          className="holographic-border border border-primary/50 bg-primary text-primary-foreground shadow-[0_0_15px_rgba(0,208,160,0.3)] transition-all hover:bg-primary/90"
        >
          {busy ? <><Loader2 className="mr-2 size-4 animate-spin" /> ANALYSING…</> : "BEGIN ANALYSIS"}
        </Button>
      </div>

      {job && (
        <div className="space-y-4 border-t border-border pt-6">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold text-foreground">Assessment</h2>
            <Link href={`/history/${job.id}`} className="text-sm text-primary hover:text-primary">Open in Case History →</Link>
          </div>
          <ResultDossier job={job} />
        </div>
      )}
    </div>
  );
});
