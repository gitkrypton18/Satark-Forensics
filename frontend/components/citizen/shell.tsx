"use client";

import Link from "next/link";
import { Lockup } from "@/components/brand/logo";
import { ui } from "@/lib/citizen-content";
import { LangSwitch, useLang } from "@/lib/use-lang";

/** Page frame for the public (no sign-in) pages. Children receive the chosen language. */
export function CitizenShell({ active, children }: { active: "home" | "check" | "learn" | "report"; children: (lang: ReturnType<typeof useLang>[0]) => React.ReactNode }) {
  const [lang, setLang] = useLang();
  const tab = (on: boolean) =>
    `rounded-md px-3 py-1.5 text-sm transition-colors ${on ? "bg-primary/10 text-primary" : "text-muted-foreground hover:text-foreground"}`;
  return (
    <div className="min-h-screen bg-background text-foreground">
      <header className="sticky top-0 z-30 border-b border-border bg-background/90 backdrop-blur print:hidden">
        <div className="mx-auto flex max-w-4xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <Link href="/" aria-label="Satark Forensics home"><Lockup className="h-8" /></Link>
          <nav className="flex items-center gap-1" aria-label="Public">
            <Link href="/check" className={tab(active === "check")}>{ui("check2", lang)}</Link>
            <Link href="/awareness" className={tab(active === "learn")}>{ui("learn", lang)}</Link>
            <Link href="/report" className={tab(active === "report")}>{ui("report", lang)}</Link>
            <Link href="/login" className="rounded-md px-3 py-1.5 text-sm text-muted-foreground hover:text-foreground">{ui("staff", lang)}</Link>
          </nav>
          <LangSwitch lang={lang} onChange={setLang} />
        </div>
      </header>
      <main id="main-content" className="mx-auto max-w-4xl space-y-6 px-4 py-8">{children(lang)}</main>
      <footer className="mx-auto max-w-4xl px-4 pb-8 text-xs text-muted-foreground print:hidden"><Link href="/privacy" className="hover:text-foreground">{ui("privacyLink", lang)}</Link></footer>
    </div>
  );
}
