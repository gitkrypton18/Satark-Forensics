"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ui, type Lang } from "@/lib/citizen-content";
import { QUIZ, quizMessage, quizWhy } from "@/lib/quiz-content";
import { cn } from "@/lib/utils";

/** Ten practice messages. Answers stay in this browser; nothing is sent or stored. */
export function Quiz({ lang }: { lang: Lang }) {
  const [started, setStarted] = useState(false);
  const [index, setIndex] = useState(0);
  const [answer, setAnswer] = useState<boolean | null>(null);
  const [score, setScore] = useState(0);

  const item = QUIZ[index];
  const done = started && index >= QUIZ.length;
  const reset = () => { setStarted(true); setIndex(0); setAnswer(null); setScore(0); };
  const choose = (scam: boolean) => {
    if (answer !== null) return;
    setAnswer(scam);
    if (scam === item.scam) setScore((s) => s + 1);
  };
  const next = () => { setAnswer(null); setIndex((i) => i + 1); };

  return (
    <Card>
      <CardHeader><CardTitle className="text-base">{ui("quizTitle", lang)}</CardTitle></CardHeader>
      <CardContent className="space-y-4 text-sm">
        {!started ? (
          <>
            <p className="text-muted-foreground">{ui("quizIntro", lang)}</p>
            <Button onClick={reset}>{ui("quizStart", lang)}</Button>
          </>
        ) : done ? (
          <div className="space-y-3" aria-live="polite">
            <p className="text-lg font-semibold">{ui("quizScore", lang)}: {score} / {QUIZ.length}</p>
            <p className="text-muted-foreground">{ui("quizNote", lang)}</p>
            <Button variant="outline" onClick={reset}>{ui("quizAgain", lang)}</Button>
          </div>
        ) : (
          <>
            <p className="text-xs text-muted-foreground">{index + 1} / {QUIZ.length}</p>
            <blockquote className="rounded-lg border border-border bg-secondary/40 p-3 font-mono text-sm leading-relaxed">{quizMessage(item, lang)}</blockquote>
            <div className="flex flex-wrap gap-2">
              {([true, false] as const).map((scam) => (
                <Button
                  key={String(scam)} variant="outline" disabled={answer !== null} onClick={() => choose(scam)}
                  className={cn(answer === scam && (scam === item.scam ? "border-primary text-primary" : "border-red-500 text-red-400"))}
                >
                  {ui(scam ? "quizScam" : "quizGenuine", lang)}
                </Button>
              ))}
            </div>
            {answer !== null && (
              <div className="space-y-3" aria-live="polite">
                <p className="font-semibold">{ui(answer === item.scam ? "quizCorrect" : "quizWrong", lang)} {ui(item.scam ? "quizScam" : "quizGenuine", lang)}.</p>
                <p className="text-muted-foreground">{quizWhy(item, lang)}</p>
                <Button size="sm" onClick={next}>{ui(index === QUIZ.length - 1 ? "quizSeeScore" : "quizNext", lang)}</Button>
              </div>
            )}
          </>
        )}
      </CardContent>
    </Card>
  );
}
