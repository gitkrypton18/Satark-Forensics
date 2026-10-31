"use client";

/**
 * Evidence panels for the parts of a result that are not model scores: decoded QR codes, email header
 * findings, and live link checks. Anything read from the message itself is labelled as a claim, and a
 * check that did not run says so instead of looking like a clean result.
 */
import React from "react";
import { Globe, Mail, QrCode as QrIcon } from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { CopyButton } from "@/components/ui/copy-button";
import { cn } from "@/lib/utils";
import type { AnalysisResult } from "@/lib/api";

const QR_KIND: Record<string, string> = {
  url: "Link", upi_payment: "UPI payment request", phone_or_sms: "Phone / SMS", email: "Email address", wifi: "Wi-Fi",
  otp_secret: "Login-code secret", contact: "Contact card", other_uri: "Other link type", text: "Text",
};

export function QrPanel({ qr }: { qr: NonNullable<NonNullable<AnalysisResult["media"]>["qr"]> }) {
  if (qr.status === "ok" && qr.codes.length === 0) return null;
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base"><QrIcon className="size-4 text-primary" aria-hidden="true" /> QR codes</CardTitle>
        <CardDescription>Decoded on the server. The destinations were not opened; a QR code can hide a link or a payment request.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-2">
        {qr.status !== "ok" && (
          <p className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-sm text-amber-400">
            QR scanning was {qr.status}{qr.reason ? ` (${qr.reason})` : ""}. A QR code in this evidence, if any, was not examined.
          </p>
        )}
        {qr.codes.map((code, index) => (
          <div key={`${code.payload}-${index}`} className="space-y-1 rounded-lg border border-border bg-secondary/40 px-3 py-2">
            <div className="flex items-center justify-between gap-2">
              <Badge variant="outline" className="font-mono text-[10px] uppercase">{QR_KIND[code.kind] ?? code.kind}{code.page ? ` · page ${code.page}` : ""}</Badge>
              <CopyButton content={code.payload} label="" copiedLabel="" />
            </div>
            <p className="break-all font-mono text-xs text-foreground">{code.payload}</p>
            {code.kind === "upi_payment" && code.parsed && (
              <p className="text-xs text-muted-foreground">
                Pays <span className="font-mono text-foreground">{code.parsed.payee ?? "unknown"}</span>
                {code.parsed.name ? ` (named “${code.parsed.name}” in the code, not verified)` : ""}
                {code.parsed.amount ? ` · amount ${code.parsed.amount}` : ""}
              </p>
            )}
            {code.kind === "otp_secret" && (
              <p className="text-xs text-amber-400">This code carries a login-code secret. It should never be shared as an image.</p>
            )}
          </div>
        ))}
        {qr.truncated && <p className="text-xs text-muted-foreground">More codes were found than are shown.</p>}
      </CardContent>
    </Card>
  );
}

const FLAG_STRENGTH = (code: string) =>
  code === "display_name_address_mismatch" ? "border-amber-500/40 text-amber-400"
    : code === "no_dkim_signature" ? "border-border text-muted-foreground"
      : "border-sky-500/40 text-sky-400";

function who(list: { display_name: string; address: string }[]) {
  return list.length ? list.map((a) => (a.display_name ? `${a.display_name} <${a.address}>` : a.address)).join(", ") : "—";
}

export function HeadersPanel({ headers }: { headers: NonNullable<NonNullable<AnalysisResult["media"]>["headers"]> }) {
  const claims = headers.authentication_results.flatMap((entry) => entry.results.map((r) => ({ ...r, by: entry.authserv })));
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base"><Mail className="size-4 text-primary" aria-hidden="true" /> Email headers</CardTitle>
        <CardDescription>{headers.verification.note}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4 text-sm">
        <dl className="grid grid-cols-[7rem_1fr] gap-x-3 gap-y-1.5">
          <dt className="text-muted-foreground">From</dt><dd className="break-all font-mono text-xs">{who(headers.from)}</dd>
          <dt className="text-muted-foreground">Reply-To</dt><dd className="break-all font-mono text-xs">{who(headers.reply_to)}</dd>
          <dt className="text-muted-foreground">Return-Path</dt><dd className="break-all font-mono text-xs">{who(headers.return_path)}</dd>
          <dt className="text-muted-foreground">Hops</dt><dd className="font-mono text-xs">{headers.received_hops_total} received header(s)</dd>
        </dl>
        {headers.flags.length > 0 && (
          <ul className="space-y-1.5">
            {headers.flags.map((flag) => (
              <li key={flag.code} className="flex items-start gap-2">
                <Badge variant="outline" className={cn("shrink-0 font-mono text-[10px]", FLAG_STRENGTH(flag.code))}>{flag.code.replace(/_/g, " ")}</Badge>
                <span className="text-muted-foreground">{flag.detail}</span>
              </li>
            ))}
          </ul>
        )}
        {claims.length > 0 && (
          <div>
            <p className="mb-1.5 font-mono text-[10px] uppercase tracking-wider text-muted-foreground">Authentication claimed by the message</p>
            <div className="flex flex-wrap gap-2">
              {claims.map((c, i) => (
                <Badge key={i} variant="outline" className="font-mono text-[10px]" title={`written by ${c.by || "unknown"}`}>
                  {c.method.toUpperCase()} {c.result}
                </Badge>
              ))}
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

const CHECK_FLAG: Record<string, string> = {
  redirects: "Redirects", redirects_to_a_different_domain: "Redirects to a different domain", no_https: "No HTTPS",
  certificate_invalid: "Certificate did not validate", certificate_expired: "Certificate expired",
  certificate_issued_in_last_14_days: "Certificate issued in the last 14 days", too_many_redirects: "More than five redirects",
};

export function NetworkPanel({ checks }: { checks: NonNullable<AnalysisResult["network_checks"]> }) {
  if (checks.status === "not_requested") return null;
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base"><Globe className="size-4 text-primary" aria-hidden="true" /> Live link checks</CardTitle>
        <CardDescription>
          Header-only requests to public addresses, made at one moment. No page content is read. A clean result does not mean a link is safe.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-3 text-sm">
        {checks.status !== "ok" && (
          <p className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-amber-400">
            Not run{checks.reason ? `: ${checks.reason}` : "."}
          </p>
        )}
        {checks.results.map((r) => (
          <div key={r.url} className="space-y-1.5 rounded-lg border border-border bg-secondary/40 px-3 py-2">
            <p className="break-all font-mono text-xs text-foreground">{r.url}</p>
            <p className="text-xs text-muted-foreground">
              {r.status === "ok" ? `Followed ${r.hops.length} hop(s)${r.final_url && r.final_url !== r.url ? ` to ${r.final_url}` : ""}`
                : r.status === "blocked" ? `Not contacted: ${r.reason}` : `Could not check: ${r.reason ?? "unavailable"}`}
            </p>
            {r.flags.length > 0 && (
              <div className="flex flex-wrap gap-1.5">
                {r.flags.map((f) => <Badge key={f} variant="outline" className="border-sky-500/40 font-mono text-[10px] text-sky-400">{CHECK_FLAG[f] ?? f}</Badge>)}
              </div>
            )}
          </div>
        ))}
        {!!checks.skipped && <p className="text-xs text-muted-foreground">{checks.skipped} more link(s) were not checked (limit per analysis).</p>}
      </CardContent>
    </Card>
  );
}
