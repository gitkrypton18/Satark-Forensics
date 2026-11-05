"use client"

import { useState, useEffect } from "react"
import { usePathname, useRouter } from "next/navigation"
import { useAuth } from "@/lib/auth"
import { fetchDemoMode } from "@/lib/api"
import { Sidebar } from "@/components/dashboard/sidebar"
import { Header, type Section } from "@/components/dashboard/header"
import { CopilotWidget } from "@/components/dashboard/copilot-widget"

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const { ready, user } = useAuth()
  const router = useRouter()
  const pathname = usePathname()
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false)
  // The drawer closes whenever the route changes; keyed on the pathname it was opened for.
  const [openFor, setOpenFor] = useState<string | null>(null)
  const mobileOpen = openFor === pathname

  const activeSection = (pathname.split("/")[1] || "dashboard") as Section

  const [demo, setDemo] = useState(false)

  useEffect(() => {
    if (ready && !user) router.replace("/login")
  }, [ready, user, router])

  useEffect(() => {
    fetchDemoMode().then(setDemo)
  }, [])

  useEffect(() => {
    if (!mobileOpen) return
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && setOpenFor(null)
    window.addEventListener("keydown", onKey)
    return () => window.removeEventListener("keydown", onKey)
  }, [mobileOpen])

  if (!ready || !user) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-background" role="status" aria-live="polite">
        <div className="flex flex-col items-center gap-3">
          <div className="w-8 h-8 rounded-full border-2 border-primary/30 border-t-primary animate-spin" />
          <p className="text-sm text-muted-foreground font-mono animate-pulse">AUTHENTICATING...</p>
        </div>
      </div>
    )
  }

  return (
    <div className="flex min-h-screen bg-background">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-[60] focus:rounded-lg focus:bg-primary focus:px-4 focus:py-2 focus:text-primary-foreground"
      >
        Skip to content
      </a>
      <Sidebar
        activeSection={activeSection}
        onSectionChange={(section) => router.push(`/${section}`)}
        collapsed={sidebarCollapsed}
        onCollapsedChange={setSidebarCollapsed}
        mobileOpen={mobileOpen}
        onMobileClose={() => setOpenFor(null)}
        isAdmin={user.role === "admin"}
      />
      <div
        className={`flex-1 min-w-0 flex flex-col h-screen overflow-hidden transition-[margin] duration-300 ease-out ${
          sidebarCollapsed ? "lg:ml-[72px]" : "lg:ml-[260px]"
        }`}
      >
        <Header activeSection={activeSection} onMenu={() => setOpenFor(pathname)} />
        {demo && (
          <div role="note" className="border-b border-amber-500/30 bg-amber-500/10 px-4 py-1.5 text-center text-xs text-amber-200">
            Demonstration data. Every record, number and link here was invented for this demonstration; none belongs to a real person.
          </div>
        )}
        <main id="main-content" tabIndex={-1} className="flex-1 p-4 sm:p-6 overflow-auto relative outline-none">
          {children}
        </main>
        <CopilotWidget />
      </div>
    </div>
  )
}
