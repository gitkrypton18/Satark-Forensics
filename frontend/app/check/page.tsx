"use client";

import { Suspense, useEffect, useSyncExternalStore } from "react";
import { useSearchParams } from "next/navigation";
import { Advisories } from "@/components/citizen/advisories";
import { CheckView } from "@/components/citizen/check-view";
import { CitizenShell } from "@/components/citizen/shell";
import type { Lang } from "@/lib/citizen-content";
import { clearPrefill, readPrefill } from "@/lib/prefill";

const subscribe = () => () => {};

/**
 * Text arrives from the Android Share menu as ?title=&text=&url=, or from the landing page's quick box through session
 * storage. Either way it only fills the box; nothing is sent until the person presses Check.
 */
function SharedCheck({ lang }: { lang: Lang }) {
  const params = useSearchParams();
  const shared = ["title", "text", "url"].map((key) => params.get(key)).filter(Boolean).join(String.fromCharCode(10)).slice(0, 5000);
  // null on the server and while hydrating (so both render the same placeholder), then the stored text, if any.
  const stored = useSyncExternalStore(subscribe, readPrefill, () => null);
  useEffect(() => { clearPrefill(); }, []);
  const initial = stored === null ? null : shared || stored;
  if (initial === null) return <div className="h-72 animate-pulse rounded-2xl bg-secondary/40 motion-reduce:animate-none" aria-hidden="true" />;
  return <CheckView lang={lang} initialText={initial} />;
}

export default function CheckPage() {
  return (
    <CitizenShell active="check">
      {(lang) => (
        <>
          <Advisories lang={lang} />
          <Suspense fallback={null}><SharedCheck lang={lang} /></Suspense>
        </>
      )}
    </CitizenShell>
  );
}
