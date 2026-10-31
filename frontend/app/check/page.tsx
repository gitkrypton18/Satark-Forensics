"use client";

import { Advisories } from "@/components/citizen/advisories";
import { CheckView } from "@/components/citizen/check-view";
import { CitizenShell } from "@/components/citizen/shell";

export default function CheckPage() {
  return (
    <CitizenShell active="check">
      {(lang) => (
        <>
          <Advisories lang={lang} />
          <CheckView lang={lang} />
        </>
      )}
    </CitizenShell>
  );
}
