"use client";

import React from "react";

import { cn } from "@/lib/utils";
import type { Section } from "@/components/dashboard/header";
import { Lockup, Logo } from "@/components/brand/logo";
import {
  LayoutDashboard,
  BarChart3,
  FileSearch,
  FolderKanban,
  ScanSearch,
  Inbox,
  Megaphone,
  GitFork,
  FileSpreadsheet,
  Users,
  ScrollText,
  Settings,
  ChevronLeft,
  ChevronRight,
  X,
} from "lucide-react";

interface SidebarProps {
  activeSection: Section;
  onSectionChange: (section: Section) => void;
  /** Desktop only: the narrow icon rail. */
  collapsed: boolean;
  onCollapsedChange: (collapsed: boolean) => void;
  /** Small screens: the navigation is a drawer that slides over the page. */
  mobileOpen: boolean;
  onMobileClose: () => void;
  isAdmin: boolean;
}

const navItems: { id: Section; label: string; icon: React.ElementType; adminOnly?: boolean }[] = [
  { id: "dashboard", label: "Command Centre", icon: LayoutDashboard },
  { id: "insights", label: "Intelligence", icon: BarChart3 },
  { id: "history", label: "Incident Explorer", icon: FileSearch },
  { id: "cases", label: "Cases", icon: FolderKanban },
  { id: "reports", label: "Citizen Reports", icon: Inbox, adminOnly: true },
  { id: "advisories", label: "Public Alerts", icon: Megaphone, adminOnly: true },
  { id: "analyze", label: "Check a Message", icon: ScanSearch },
  { id: "ingest-dataset", label: "Bulk Check", icon: FileSpreadsheet },
  { id: "graph", label: "Link Graph", icon: GitFork },
  { id: "users", label: "Office Staff", icon: Users, adminOnly: true },
  { id: "audit", label: "Audit Log", icon: ScrollText, adminOnly: true },
  { id: "settings", label: "Settings", icon: Settings },
];

export const Sidebar = React.memo(function Sidebar({
  activeSection,
  onSectionChange,
  collapsed,
  onCollapsedChange,
  mobileOpen,
  onMobileClose,
  isAdmin,
}: SidebarProps) {
  // The collapsed rail only applies on desktop; the drawer is always full width.
  const rail = collapsed;
  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/60 backdrop-blur-sm lg:hidden"
          onClick={onMobileClose}
          aria-hidden="true"
        />
      )}
      <aside
        id="site-navigation"
        aria-label="Primary"
        className={cn(
          "fixed left-0 top-0 z-50 lg:z-40 h-screen bg-sidebar border-r border-sidebar-border flex flex-col",
          "w-[260px] transition-[transform,width] duration-300 ease-out",
          mobileOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0",
          rail && "lg:w-[72px]"
        )}
      >
        {/* Brand */}
        <div className="h-16 flex items-center justify-between gap-2 px-4 border-b border-sidebar-border overflow-hidden">
          {rail ? (
            <>
              <Logo className="h-8 hidden lg:block" />
              <Lockup className="h-8 lg:hidden" />
            </>
          ) : (
            <Lockup className="h-8" />
          )}
          <button
            onClick={onMobileClose}
            aria-label="Close navigation menu"
            className="lg:hidden w-8 h-8 flex items-center justify-center rounded-lg text-muted-foreground hover:text-foreground hover:bg-sidebar-accent/50"
          >
            <X className="w-5 h-5" aria-hidden="true" />
          </button>
        </div>

        {/* Navigation */}
        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto overflow-x-hidden">
          {navItems
            .filter((item) => !item.adminOnly || isAdmin)
            .map((item) => {
              const Icon = item.icon;
              const isActive = activeSection === item.id;

              return (
                <button
                  key={item.id}
                  onClick={() => {
                    onSectionChange(item.id);
                    onMobileClose();
                  }}
                  aria-current={isActive ? "page" : undefined}
                  aria-label={item.label}
                  title={rail ? item.label : undefined}
                  className={cn(
                    "w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all duration-200 group relative",
                    isActive
                      ? "bg-sidebar-accent text-sidebar-foreground"
                      : "text-muted-foreground hover:text-sidebar-foreground hover:bg-sidebar-accent/50"
                  )}
                >
                  {/* Active indicator */}
                  <span
                    aria-hidden="true"
                    className={cn(
                      "absolute left-0 top-1/2 -translate-y-1/2 w-1 h-6 rounded-r-full bg-accent transition-all duration-300",
                      isActive ? "opacity-100" : "opacity-0"
                    )}
                  />
                  <Icon
                    aria-hidden="true"
                    className={cn(
                      "w-5 h-5 shrink-0 transition-transform duration-200",
                      isActive ? "text-accent" : "group-hover:scale-110"
                    )}
                  />
                  <span
                    className={cn(
                      "whitespace-nowrap transition-all duration-300",
                      rail ? "lg:opacity-0 lg:w-0 lg:overflow-hidden" : "opacity-100"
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
          {!rail && (
            <p className="px-2 text-[10px] leading-snug font-mono uppercase tracking-wider text-muted-foreground/70">
              Research assessments. Human review required.
            </p>
          )}
          <button
            onClick={() => onCollapsedChange(!collapsed)}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="hidden lg:flex w-full items-center justify-center gap-2 px-3 py-2 rounded-lg text-sm text-muted-foreground hover:text-sidebar-foreground hover:bg-sidebar-accent/50 transition-all duration-200"
          >
            {collapsed ? (
              <ChevronRight className="w-5 h-5" aria-hidden="true" />
            ) : (
              <>
                <ChevronLeft className="w-5 h-5" aria-hidden="true" />
                <span>Collapse</span>
              </>
            )}
          </button>
        </div>
      </aside>
    </>
  );
});
