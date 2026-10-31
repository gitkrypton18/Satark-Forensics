"use client";

import { useState } from "react";
import Link from "next/link";
import { CitizenShell } from "@/components/citizen/shell";
import { HelpBot } from "@/components/citizen/help-bot";
import { Advisories } from "@/components/citizen/advisories";
import { Quiz } from "@/components/citizen/quiz";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { SCAM_CARDS, cardAction, cardName, cardSigns, passwordReview, ui, uiList, type Lang } from "@/lib/citizen-content";
import { cn } from "@/lib/utils";

function PasswordCheck({ lang }: { lang: Lang }) {
  const [value, setValue] = useState("");
  const review = value ? passwordReview(value) : null;
  const colour = review?.level === "strong" ? "bg-primary" : review?.level === "fair" ? "bg-amber-400" : "bg-red-500";
  const width = review?.level === "strong" ? "w-full" : review?.level === "fair" ? "w-2/3" : "w-1/3";
  return (
    <Card>
      <CardHeader><CardTitle className="text-base">{ui("pwTitle", lang)}</CardTitle></CardHeader>
      <CardContent className="space-y-3 text-sm">
        <p className="text-muted-foreground">{ui("pwNote", lang)}</p>
        <input
          type="password" autoComplete="off" spellCheck={false} value={value} onChange={(e) => setValue(e.target.value)}
          placeholder={ui("pwPlaceholder", lang)} aria-label={ui("pwPlaceholder", lang)}
          className="h-10 w-full rounded-md border border-input bg-background px-3"
        />
        {review && (
          <div className="space-y-2" aria-live="polite">
            <div className="h-2 rounded bg-secondary"><div className={cn("h-2 rounded transition-all", colour, width)} /></div>
            <p className="font-medium">{ui(review.level === "strong" ? "pwStrong" : review.level === "fair" ? "pwFair" : "pwWeak", lang)}</p>
            {review.problems.length > 0 && <ul className="list-disc pl-5 text-muted-foreground">{review.problems.map((p) => <li key={p}>{ui(p, lang)}</li>)}</ul>}
          </div>
        )}
        <ul className="list-disc space-y-1 pl-5 text-muted-foreground">{uiList("pwTips", lang).map((t) => <li key={t}>{t}</li>)}</ul>
      </CardContent>
    </Card>
  );
}

export default function AwarenessPage() {
  return (
    <CitizenShell active="learn">
      {(lang) => (
        <>
          <Advisories lang={lang} />
          <div>
            <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">{ui("awarenessTitle", lang)}</h1>
            <p className="mt-2 text-sm text-muted-foreground">{ui("awarenessSub", lang)}</p>
          </div>

          <Card className="border-primary/30">
            <CardHeader><CardTitle className="text-base">{ui("habitsTitle", lang)}</CardTitle></CardHeader>
            <CardContent><ol className="list-decimal space-y-2 pl-5 text-sm">{uiList("habits", lang).map((h) => <li key={h}>{h}</li>)}</ol></CardContent>
          </Card>

          <Quiz lang={lang} />

          <p className="text-sm"><Link href="/awareness/staff" className="text-primary hover:underline">{ui("kitTitle", lang)} →</Link></p>

          <div className="grid gap-4 md:grid-cols-2">
            {SCAM_CARDS.map((card) => (
              <Card key={card.id}>
                <CardHeader><CardTitle className="text-base">{cardName(card, lang)}</CardTitle></CardHeader>
                <CardContent className="space-y-3 text-sm">
                  <div><p className="mb-1 font-medium">{ui("signs", lang)}</p><ul className="list-disc space-y-1 pl-5 text-muted-foreground">{cardSigns(card, lang).map((s) => <li key={s}>{s}</li>)}</ul></div>
                  <div><p className="mb-1 font-medium">{ui("whatToDo", lang)}</p><ul className="list-disc space-y-1 pl-5 text-muted-foreground">{cardAction(card, lang).map((s) => <li key={s}>{s}</li>)}</ul></div>
                </CardContent>
              </Card>
            ))}
          </div>

          <PasswordCheck lang={lang} />

          <HelpBot lang={lang} />

          <p className="text-center text-sm"><Link href="/check" className="text-primary hover:underline">{ui("check2", lang)} →</Link></p>
        </>
      )}
    </CitizenShell>
  );
}
