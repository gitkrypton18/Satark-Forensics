"use client";

import { CitizenShell } from "@/components/citizen/shell";
import { ReportForm } from "@/components/citizen/report-form";
import { TrackReport } from "@/components/citizen/track-report";
import { Advisories } from "@/components/citizen/advisories";

export default function ReportPage() {
  return (
    <CitizenShell active="report">
      {(lang) => (
        <>
          <Advisories lang={lang} />
          <ReportForm lang={lang} />
          <TrackReport lang={lang} />
        </>
      )}
    </CitizenShell>
  );
}
