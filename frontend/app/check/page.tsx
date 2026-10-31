"use client";

import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { Advisories } from "@/components/citizen/advisories";
import { CheckView } from "@/components/citizen/check-view";
import { CitizenShell } from "@/components/citizen/shell";
import type { Lang } from "@/lib/citizen-content";

/** Text shared from another app (Android Share menu) arrives as ?title=&text=&url=. It only fills the box. */
function SharedCheck({ lang }: { lang: Lang }) {
  const params = useSearchParams();
  const shared = ["title", "text", "url"].map((key) => params.get(key)).filter(Boolean).join(String.fromCharCode(10)).slice(0, 5000);
  return <CheckView lang={lang} initialText={shared} />;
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
