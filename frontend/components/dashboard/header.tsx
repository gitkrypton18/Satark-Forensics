"use client";

import React, { useState } from "react";
import Link from "next/link";
import { Logo } from "@/components/brand/logo";
import { cn } from "@/lib/utils";
import { LogOut, Menu, Settings } from "lucide-react";
import { useAuth } from "@/lib/auth";

import { AccountDialog } from "@/components/dashboard/account-dialog";

export type Section = "dashboard" | "insights" | "analyze" | "history" | "cases" | "ingest-dataset" | "graph" | "reports" | "advisories" | "users" | "audit" | "settings";

interface HeaderProps {
  activeSection: Section;
  /** Opens the navigation drawer on small screens. */
  onMenu: () => void;
}

const sectionTitles: Record<Section, string> = {
  dashboard: "Command Centre",
  insights: "Intelligence Reports",
  analyze: "Check a Message",
  history: "Incident Explorer",
  cases: "Cases",
  graph: "Link Graph",
  "ingest-dataset": "Bulk Check",
  reports: "Citizen Reports",
  advisories: "Public Alerts",
  users: "Office Staff",
  audit: "Audit Log",
  settings: "Settings",
};

const iconButton =
  "w-9 h-9 flex items-center justify-center rounded-lg text-muted-foreground hover:text-foreground hover:bg-secondary transition-all duration-200";

export const Header = React.memo(function Header({ activeSection, onMenu }: HeaderProps) {
  const { user, logout } = useAuth();
  const [settingsOpen, setSettingsOpen] = useState(false);
  const initials = (user?.username ?? "?")
    .split(/[._-]/)
    .map((p) => p[0]?.toUpperCase() ?? "")
    .slice(0, 2)
    .join("");

  return (
    <header className="h-16 border-b border-border bg-background/80 backdrop-blur-sm sticky top-0 z-30 flex items-center justify-between gap-3 px-4 lg:px-6">
      <div className="flex min-w-0 items-center gap-3 lg:gap-6">
        <button onClick={onMenu} aria-label="Open navigation menu" className={cn(iconButton, "lg:hidden")}>
          <Menu className="w-5 h-5" aria-hidden="true" />
        </button>
        <Link
          href="/"
          aria-label="Satark Forensics home"
          className="group flex shrink-0 items-center gap-2.5 transition-transform duration-200 hover:scale-105"
        >
          <Logo className="h-8" />
        </Link>
        <h1 className="truncate text-lg lg:text-xl font-semibold text-foreground">
          {sectionTitles[activeSection] ?? "Satark"}
        </h1>
      </div>

      <div className="flex shrink-0 items-center gap-2 sm:gap-3 pl-3 border-l border-border">
        <div className="hidden sm:flex flex-col items-end leading-tight">
          <span className="text-sm font-medium text-foreground">{user?.username}</span>
          <span
            className={cn(
              "text-[10px] uppercase tracking-widest font-mono",
              user?.role === "admin" ? "text-primary" : "text-muted-foreground"
            )}
          >
            {user?.role}
          </span>
        </div>
        <div aria-hidden="true" className="w-9 h-9 rounded-lg overflow-hidden bg-secondary">
          <div className="w-full h-full bg-gradient-to-br from-primary/80 to-cyan-500 flex items-center justify-center text-xs font-semibold text-black">
            {initials}
          </div>
        </div>
        <button onClick={() => setSettingsOpen(true)} aria-label="Account settings" title="Account settings" className={iconButton}>
          <Settings className="w-5 h-5" aria-hidden="true" />
        </button>
        <button
          onClick={logout}
          aria-label="Sign out"
          title="Sign out"
          className={cn(iconButton, "hover:text-red-400")}
        >
          <LogOut className="w-5 h-5" aria-hidden="true" />
        </button>
      </div>
      <AccountDialog open={settingsOpen} onOpenChange={setSettingsOpen} />
    </header>
  );
});
