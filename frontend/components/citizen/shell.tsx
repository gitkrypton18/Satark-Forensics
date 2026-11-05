"use client";

import Link from "next/link";
import { BookOpen, ClipboardList, Lock, ScanSearch, UserSearch } from "lucide-react";
import { Lockup } from "@/components/brand/logo";
import { ui } from "@/lib/citizen-content";
import { LangSwitch, useLang } from "@/lib/use-lang";
import { cn } from "@/lib/utils";

type Active = "home" | "check" | "lookup" | "learn" | "report";
type Lang = ReturnType<typeof useLang>[0];

const TAB = {
  check: { en: "Check", hi: "जाँचें", gu: "તપાસો" },
  lookup: { en: "Number", hi: "नंबर", gu: "નંબર" },
  learn: { en: "Learn", hi: "सीखें", gu: "શીખો" },
  report: { en: "Report", hi: "रिपोर्ट", gu: "રિપોર્ટ" },
} as const;
const SKIP = { en: "Skip to content", hi: "सीधे सामग्री पर जाएँ", gu: "સીધા સામગ્રી પર જાઓ" } as const;

/**
 * Frame for the public pages: a header with the brand lockup, a bottom tab bar on phones (where thumbs are), a quiet
 * brand glow behind the content, and a footer that repeats what the tool is not. Children receive the chosen language.
 */
export function CitizenShell({ active, children }: { active: Active; children: (lang: Lang) => React.ReactNode }) {
  const [lang, setLang] = useLang();
  const items: { key: Active; href: string; label: string; icon: React.ElementType }[] = [
    { key: "check", href: "/check", label: TAB.check[lang], icon: ScanSearch },
    { key: "lookup", href: "/lookup", label: TAB.lookup[lang], icon: UserSearch },
    { key: "learn", href: "/awareness", label: TAB.learn[lang], icon: BookOpen },
    { key: "report", href: "/report", label: TAB.report[lang], icon: ClipboardList },
  ];
  return (
    <div className="relative min-h-screen bg-background text-foreground">
      <a href="#main-content" className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-md focus:bg-primary focus:px-3 focus:py-2 focus:text-primary-foreground">{SKIP[lang]}</a>
      <div aria-hidden="true" className="pointer-events-none absolute inset-x-0 top-0 -z-0 h-[480px] bg-[radial-gradient(60%_80%_at_50%_0%,oklch(0.76_0.15_169/0.16),transparent_70%)]" />
      <header className="sticky top-0 z-30 border-b border-white/5 bg-background/80 backdrop-blur-md print:hidden">
        <div className="mx-auto flex max-w-5xl items-center justify-between gap-3 px-4 py-3">
          <Link href="/" aria-label="Satark Forensics home" className="rounded-md focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-primary"><Lockup className="h-9" priority /></Link>
          <nav className="hidden items-center gap-1 md:flex" aria-label="Public">
            {items.map(({ key, href, label }) => (
              <Link key={key} href={href} aria-current={active === key ? "page" : undefined}
                className={cn("rounded-full px-4 py-2 text-sm font-medium transition-colors focus-visible:outline-2 focus-visible:outline-primary",
                  active === key ? "bg-primary/15 text-primary" : "text-muted-foreground hover:bg-secondary hover:text-foreground")}>{label}</Link>
            ))}
            <Link href="/login" className="ml-1 flex items-center gap-1.5 rounded-full px-3 py-2 text-xs text-muted-foreground hover:text-foreground focus-visible:outline-2 focus-visible:outline-primary"><Lock className="size-3" aria-hidden="true" />{ui("staff", lang)}</Link>
          </nav>
          <LangSwitch lang={lang} onChange={setLang} />
        </div>
      </header>

      <main id="main-content" className="relative z-10 mx-auto max-w-5xl space-y-6 px-4 pb-28 pt-8 md:pb-14">{children(lang)}</main>

      <footer className="relative z-10 border-t border-white/5 print:hidden">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-3 px-4 py-6 pb-28 text-xs text-muted-foreground md:pb-6">
          <p className="max-w-xl">Satark warns about scams and risky links. It cannot catch everything and never says a message is safe. Not a police or banking service.</p>
          <nav className="flex gap-4" aria-label="Footer">
            <Link href="/privacy" className="hover:text-foreground">{ui("privacyLink", lang)}</Link>
            <Link href="/login" className="hover:text-foreground">{ui("staff", lang)}</Link>
          </nav>
        </div>
      </footer>

      <nav className="fixed inset-x-0 bottom-0 z-40 border-t border-white/10 bg-background/95 pb-[env(safe-area-inset-bottom)] backdrop-blur-md md:hidden print:hidden" aria-label="Public">
        <ul className="mx-auto grid max-w-md grid-cols-4">
          {items.map(({ key, href, label, icon: Icon }) => (
            <li key={key}>
              <Link href={href} aria-current={active === key ? "page" : undefined}
                className={cn("flex min-h-14 flex-col items-center justify-center gap-0.5 px-1 text-[11px] font-medium focus-visible:outline-2 focus-visible:-outline-offset-4 focus-visible:outline-primary",
                  active === key ? "text-primary" : "text-muted-foreground")}>
                <Icon className="size-5" aria-hidden="true" />
                <span className="max-w-full truncate">{label}</span>
              </Link>
            </li>
          ))}
        </ul>
      </nav>
    </div>
  );
}
