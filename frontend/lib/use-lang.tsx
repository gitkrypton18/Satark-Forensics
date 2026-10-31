"use client";

import { useSyncExternalStore } from "react";
import { LANGS, type Lang } from "@/lib/citizen-content";

const KEY = "satark_lang";
const EVENT = "satark:lang";

function read(): Lang {
  try {
    const stored = window.localStorage.getItem(KEY);
    if (stored === "en" || stored === "hi" || stored === "gu") return stored;
  } catch {
    /* storage can be blocked; fall back to English */
  }
  return "en";
}

function subscribe(onChange: () => void) {
  window.addEventListener(EVENT, onChange);
  window.addEventListener("storage", onChange);
  return () => {
    window.removeEventListener(EVENT, onChange);
    window.removeEventListener("storage", onChange);
  };
}

/** The visitor's language for the public pages, remembered in this browser only. */
export function useLang(): [Lang, (lang: Lang) => void] {
  const lang = useSyncExternalStore(subscribe, read, () => "en" as Lang);
  const set = (next: Lang) => {
    try {
      window.localStorage.setItem(KEY, next);
    } catch {
      /* not remembered, still applied for this page view */
    }
    window.dispatchEvent(new Event(EVENT));
  };
  return [lang, set];
}

export function LangSwitch({ lang, onChange }: { lang: Lang; onChange: (lang: Lang) => void }) {
  return (
    <div role="group" aria-label="Language" className="flex gap-1">
      {LANGS.map(({ code, label }) => (
        <button
          key={code}
          type="button"
          lang={code}
          aria-pressed={lang === code}
          onClick={() => onChange(code)}
          className={`rounded-md border px-2.5 py-1 text-sm transition-colors ${
            lang === code ? "border-primary/60 bg-primary/10 text-primary" : "border-border text-muted-foreground hover:bg-secondary/60 hover:text-foreground"
          }`}
        >
          {label}
        </button>
      ))}
    </div>
  );
}
