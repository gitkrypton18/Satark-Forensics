"use client";

import { CitizenShell } from "@/components/citizen/shell";
import { StaffKit } from "@/components/citizen/staff-kit";

export default function StaffChecklistPage() {
  return <CitizenShell active="learn">{(lang) => <StaffKit lang={lang} />}</CitizenShell>;
}
