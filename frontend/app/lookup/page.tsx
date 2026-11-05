"use client";

import { CitizenShell } from "@/components/citizen/shell";
import { LookupView } from "@/components/citizen/lookup-view";

export default function LookupPage() {
  return <CitizenShell active="lookup">{(lang) => <LookupView lang={lang} />}</CitizenShell>;
}
