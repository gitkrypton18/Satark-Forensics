"use client";

import { CheckView } from "@/components/citizen/check-view";
import { CitizenShell } from "@/components/citizen/shell";

export default function CheckPage() {
  return <CitizenShell active="check">{(lang) => <CheckView lang={lang} />}</CitizenShell>;
}
