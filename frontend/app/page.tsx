"use client";

import Link from "next/link";
import { BookOpen, ClipboardList, ScanSearch } from "lucide-react";
import { Advisories } from "@/components/citizen/advisories";
import { CitizenShell } from "@/components/citizen/shell";
import { ui, type UiKey } from "@/lib/citizen-content";

const ACTIONS: { href: string; icon: React.ElementType; title: UiKey; sub: UiKey }[] = [
  { href: "/check", icon: ScanSearch, title: "heroCheck", sub: "heroCheckSub" },
  { href: "/awareness", icon: BookOpen, title: "heroLearn", sub: "heroLearnSub" },
  { href: "/report", icon: ClipboardList, title: "heroReport", sub: "heroReportSub" },
];

/** The first screen is for the public: check, learn, report. Staff sign in from the link in the header. */
export default function LandingPage() {
  return (
    <CitizenShell active="home">
      {(lang) => (
        <>
          <Advisories lang={lang} />
          <div className="space-y-3 pt-4">
            <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">{ui("heroTitle", lang)}</h1>
            <p className="max-w-2xl text-muted-foreground">{ui("heroSub", lang)}</p>
          </div>
          <div className="grid gap-4 md:grid-cols-3">
            {ACTIONS.map(({ href, icon: Icon, title, sub }) => (
              <Link
                key={href} href={href}
                className="group flex flex-col gap-3 rounded-xl border border-border bg-card p-5 transition-colors hover:border-primary/60 focus-visible:outline-2 focus-visible:outline-primary"
              >
                <Icon className="size-7 text-primary" aria-hidden="true" />
                <span className="text-lg font-semibold">{ui(title, lang)}</span>
                <span className="text-sm text-muted-foreground">{ui(sub, lang)}</span>
              </Link>
            ))}
          </div>
          <p className="text-sm text-muted-foreground">{ui("heroNote", lang)}</p>
        </>
      )}
    </CitizenShell>
  );
}
