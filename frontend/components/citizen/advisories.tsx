"use client";

import { useEffect, useState } from "react";
import { Megaphone } from "lucide-react";
import { api, type Advisory } from "@/lib/api";
import { ui, type Lang } from "@/lib/citizen-content";
import { cn } from "@/lib/utils";

const STYLE = {
  info: "border-sky-500/40 bg-sky-500/10",
  warning: "border-amber-500/40 bg-amber-500/10",
  urgent: "border-red-500/40 bg-red-500/10",
} as const;

export const advisoryText = (item: Advisory, lang: Lang) => (lang === "en" ? undefined : item.translations[lang]) ?? { title: item.title, body: item.body };

/** Warnings the district office has published. Renders nothing when there are none or the service is unreachable. */
export function Advisories({ lang }: { lang: Lang }) {
  const [items, setItems] = useState<Advisory[]>([]);
  useEffect(() => {
    let stop = false;
    api.publicAdvisories().then((list) => { if (!stop) setItems(list); }, () => undefined);
    return () => { stop = true; };
  }, []);
  if (items.length === 0) return null;
  return (
    <section aria-label={ui("advTitle", lang)} className="space-y-2">
      <h2 className="flex items-center gap-2 text-sm font-semibold"><Megaphone className="size-4 text-primary" aria-hidden="true" />{ui("advTitle", lang)}</h2>
      <ul className="space-y-2">
        {items.slice(0, 3).map((item) => {
          const text = advisoryText(item, lang);
          return (
            <li key={item.id} className={cn("rounded-lg border p-3 text-sm", STYLE[item.severity])}>
              <p className="font-semibold">{text.title}</p>
              <p className="mt-1 whitespace-pre-wrap text-muted-foreground">{text.body}</p>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
