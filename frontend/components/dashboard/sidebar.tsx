"use client";

import React from "react";

import { cn } from "@/lib/utils";
import type { Section } from "@/components/dashboard/header";
import { Logo } from "@/components/brand/logo";
import {
  LayoutDashboard,
  ScanSearch,
  History,
  Users,
  Settings,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";

interface SidebarProps {
  activeSection: Section;
  onSectionChange: (section: Section) => void;
  collapsed: boolean;
  onCollapsedChange: (collapsed: boolean) => void;
  isAdmin: boolean;
}

const navItems: { id: Section; label: string; icon: React.ElementType; adminOnly?: boolean }[] = [
  { id: "dashboard", label: "Overview", icon: LayoutDashboard },
  { id: "analyze", label: "Analyse Evidence", icon: ScanSearch },
  { id: "history", label: "Case History", icon: History },
  { id: "users", label: "Investigators", icon: Users, adminOnly: true },
  { id: "settings", label: "Settings", icon: Settings },
];

export const Sidebar = React.memo(function Sidebar({
  activeSection,
  onSectionChange,
  collapsed,
  onCollapsedChange,
  isAdmin,
}: SidebarProps) {
  return (
    <aside
      className={cn(
        "fixed left-0 top-0 z-40 h-screen bg-sidebar border-r border-sidebar-border transition-all duration-300 ease-out flex flex-col",
        collapsed ? "w-[72px]" : "w-[260px]"
      )}
    >
      {/* Brand */}
      <div className="h-16 flex items-center gap-3 px-4 border-b border-sidebar-border overflow-hidden">
        <Logo className="size-9 shrink-0" />
        <span
          className={cn(
            "font-mono text-sm font-bold tracking-widest whitespace-nowrap transition-all duration-300",
            collapsed ? "opacity-0 w-0" : "opacity-100"
          )}
        >
          SATARK
        </span>
      </div>

      {/* Navigation */}
      <nav className="flex-1 px-3 py-4 space-y-1 overflow-hidden">
        {navItems
          .filter((item) => !item.adminOnly || isAdmin)
          .map((item) => {
            const Icon = item.icon;
            const isActive = activeSection === item.id;

            return (
              <button
                key={item.id}
                onClick={() => onSectionChange(item.id)}
                className={cn(
                  "w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all duration-200 group relative",
                  isActive
                    ? "bg-sidebar-accent text-sidebar-foreground"
                    : "text-muted-foreground hover:text-sidebar-foreground hover:bg-sidebar-accent/50"
                )}
              >
                {/* Active indicator */}
                <span
                  className={cn(
                    "absolute left-0 top-1/2 -translate-y-1/2 w-1 h-6 rounded-r-full bg-accent transition-all duration-300",
                    isActive ? "opacity-100" : "opacity-0"
                  )}
                />
                <Icon
                  className={cn(
                    "w-5 h-5 shrink-0 transition-transform duration-200",
                    isActive ? "text-accent" : "group-hover:scale-110"
                  )}
                />
                <span
                  className={cn(
                    "whitespace-nowrap transition-all duration-300",
                    collapsed ? "opacity-0 w-0 overflow-hidden" : "opacity-100"
                  )}
                >
                  {item.label}
                </span>
              </button>
            );
          })}
      </nav>

      {/* Research notice + collapse */}
      <div className="p-3 border-t border-sidebar-border space-y-2">
        {!collapsed && (
          <p className="px-2 text-[10px] leading-snug font-mono uppercase tracking-wider text-muted-foreground/70">
            Research assessments. Human review required.
          </p>
        )}
        <button
          onClick={() => onCollapsedChange(!collapsed)}
          className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-lg text-sm text-muted-foreground hover:text-sidebar-foreground hover:bg-sidebar-accent/50 transition-all duration-200"
        >
          {collapsed ? (
            <ChevronRight className="w-5 h-5" />
          ) : (
            <>
              <ChevronLeft className="w-5 h-5" />
              <span>Collapse</span>
            </>
          )}
        </button>
      </div>
    </aside>
  );
});
