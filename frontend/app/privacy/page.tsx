"use client";

import { CitizenShell } from "@/components/citizen/shell";
import { ui, uiList } from "@/lib/citizen-content";

/** Plain-language notice of what is and is not kept. Have the district office confirm the retention period before launch. */
export default function PrivacyPage() {
  return (
    <CitizenShell active="home">
      {(lang) => (
        <>
          <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">{ui("privacyTitle", lang)}</h1>
          <ul className="list-disc space-y-3 pl-5 text-sm leading-relaxed">
            {uiList("privacyPoints", lang).map((point) => <li key={point}>{point}</li>)}
          </ul>
        </>
      )}
    </CitizenShell>
  );
}
