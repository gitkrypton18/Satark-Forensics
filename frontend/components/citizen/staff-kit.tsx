"use client";

import { Printer } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ui, uiList, type Lang } from "@/lib/citizen-content";

/** One printable page of rules for offices and staff. */
export function StaffKit({ lang }: { lang: Lang }) {
  return (
    <Card className="print:border-0 print:shadow-none">
      <CardHeader className="flex-row items-start justify-between gap-3 space-y-0">
        <CardTitle className="text-base">{ui("kitTitle", lang)}</CardTitle>
        <Button size="sm" variant="outline" className="print:hidden" onClick={() => window.print()}>
          <Printer className="mr-2 size-4" aria-hidden="true" />{ui("kitPrint", lang)}
        </Button>
      </CardHeader>
      <CardContent className="space-y-3 text-sm">
        <p className="text-muted-foreground print:hidden">{ui("kitIntro", lang)}</p>
        <ol className="list-decimal space-y-2 pl-5">{uiList("kitRules", lang).map((rule) => <li key={rule}>{rule}</li>)}</ol>
      </CardContent>
    </Card>
  );
}
