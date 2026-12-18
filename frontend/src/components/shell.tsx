"use client"

import { useEffect, useState } from "react"
import Link from "next/link"
import { usePathname } from "next/navigation"
import {
  Activity, CalendarDays, ChartNoAxesCombined, CircleHelp, FlaskConical,
  LayoutDashboard, Menu, MessagesSquare, PanelLeft, Search,
  UserRoundCheck, UsersRound, type LucideIcon,
} from "lucide-react"
import { routes, routeFor } from "@/lib/routes"
import { cn } from "@/lib/utils"
import { Wordmark } from "./wordmark"
import { Connection, Logout } from "./workspace"
import { Status } from "./states"
import { Button } from "./ui/button"
import { Input } from "./ui/input"
import { Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from "./ui/dialog"

const icons: Record<typeof routes[number]["path"], LucideIcon> = {
  "/": LayoutDashboard, "/leads": UsersRound, "/conversations": MessagesSquare,
  "/bookings": CalendarDays, "/human-review": UserRoundCheck,
  "/simulator": FlaskConical, "/monitoring": Activity, "/evaluation": ChartNoAxesCombined,
}

function Navigation({ compact, close, find }: { compact: boolean; close?: () => void; find: () => void }) {
  const path = usePathname()
  return <>
    <nav aria-label="Primary" className="flex-1 overflow-y-auto p-3">
      <Button variant="outline" aria-label="Find a page" title="Find a page (Ctrl+K)"
        className={cn("w-full border-border bg-background/75 font-normal text-muted-foreground", compact ? "px-0!" : "justify-start")}
        onClick={find}>
        <Search />{!compact && <>Find a page <kbd className="ml-auto">Ctrl K</kbd></>}
      </Button>
      {["Workspace", "Tools"].map(group => <div key={group} className="mt-6 space-y-1">
        <h2 className={cn("mb-2 px-2 text-xs font-medium text-muted-foreground", compact && "sr-only")}>{group}</h2>
        {routes.filter(r => r.group === group).map(route => {
          const Icon = icons[route.path]
          const active = route.path === path
          return <Link href={route.path} key={route.path} aria-label={route.title}
            aria-current={active ? "page" : undefined} title={compact ? route.title : undefined} onClick={close}
            className={cn("flex h-9 items-center gap-2.5 rounded-md text-[14px] hover:bg-accent",
              compact ? "justify-center" : "px-2.5", active ? "bg-accent font-medium" : "text-zinc-300")}>
            <Icon className={cn("size-[17px]", active && "text-ring")} />
            {!compact && route.title}
          </Link>
        })}
      </div>)}
    </nav>
    <div className="flex h-14 items-center justify-center gap-2 border-t text-xs text-muted-foreground">
      <Connection compact={compact} />
    </div>
  </>
}

function PageFinder({ open, change }: { open: boolean; change: (value: boolean) => void }) {
  const [query, setQuery] = useState("")
  const matches = routes.filter(r => r.title.toLowerCase().includes(query.trim().toLowerCase()))
  return <Dialog open={open} onOpenChange={change}>
    <DialogContent className="max-h-[85dvh] gap-3 overflow-auto">
      <DialogTitle>Find a page</DialogTitle>
      <DialogDescription className="sr-only">Search workspace navigation by title.</DialogDescription>
      <Input aria-label="Page name" placeholder="Search pages…" value={query} onChange={e => setQuery(e.target.value)} />
      <div>{matches.map(r => {
        const Icon = icons[r.path]
        return <Link key={r.path} href={r.path} onClick={() => change(false)}
          className="flex items-center gap-3 rounded-md p-2 hover:bg-accent">
          <Icon className="size-4 text-muted-foreground" />{r.title}
        </Link>
      })}
      {!matches.length && <p role="status" className="py-3 text-muted-foreground">No matching pages</p>}</div>
    </DialogContent>
  </Dialog>
}

function Breadcrumbs() {
  const route = routeFor(usePathname())
  return <nav aria-label="Breadcrumb" className="flex items-center gap-2.5 truncate">
    <span className="hidden text-muted-foreground sm:inline">{route?.group ?? "Workspace"}</span>
    <span aria-hidden className="hidden text-zinc-600 sm:inline">/</span>
    <span aria-current="page" className="truncate">{route?.title ?? "Page unavailable"}</span>
  </nav>
}

function TopNavigation({ menu }: { menu: () => void }) {
  return <header className="flex h-14 items-center gap-2 border-b bg-card px-3 sm:px-5">
    <Button variant="ghost" size="icon-sm" aria-label="Open navigation" className="md:hidden" onClick={menu}><Menu /></Button>
    <Breadcrumbs />
    <div className="ml-auto flex shrink-0 items-center gap-2 sm:gap-4">
      <Status tone="neutral">Simulation</Status>
      <Dialog>
        <DialogTrigger asChild>
          <Button aria-label="About this workspace" title="About this workspace" variant="ghost" size="icon-sm"><CircleHelp /></Button>
        </DialogTrigger>
        <DialogContent>
          <DialogTitle>LeadFlow AI</DialogTitle>
          <DialogDescription>Views show stored records in UTC. Use Refresh for a new snapshot. All deliveries and bookings are simulated. New enquiries and replies may use Gemini quota.</DialogDescription>
          <p className="text-sm">Press Ctrl K or ⌘ K to find a page.</p>
        </DialogContent>
      </Dialog>
      <Logout />
    </div>
  </header>
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const [compact, collapse] = useState(false)
  const [mobile, showMenu] = useState(false)
  const [finder, search] = useState(false)
  function find() { showMenu(false); search(true) }
  useEffect(() => {
    function shortcut(event: KeyboardEvent) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault()
        if (!document.querySelector('[role="dialog"]')) find()
      }
    }
    window.addEventListener("keydown", shortcut)
    return () => window.removeEventListener("keydown", shortcut)
  }, [])
  return <div className="flex min-h-dvh">
    <a href="#content" className="sr-only focus:not-sr-only focus:fixed focus:z-50 focus:bg-card focus:p-4">Skip navigation</a>
    <aside className={cn("sticky top-0 hidden h-dvh shrink-0 flex-col border-r bg-sidebar md:flex", compact ? "w-16" : "w-60")}>
      <div className={cn("flex h-14 items-center border-b", compact ? "justify-center" : "justify-between px-4")}>
        {!compact && <Wordmark />}
        <Button variant="ghost" size="icon-sm" aria-expanded={!compact} className="text-muted-foreground"
          aria-label={compact ? "Expand sidebar" : "Collapse sidebar"} onClick={() => collapse(!compact)}><PanelLeft /></Button>
      </div>
      <Navigation compact={compact} find={find} />
    </aside>
    <Dialog open={mobile} onOpenChange={showMenu}>
      <DialogContent className="inset-y-0 left-0 flex h-dvh w-72 translate-x-0 translate-y-0 flex-col gap-0 rounded-none bg-sidebar p-0">
        <DialogTitle className="sr-only">Workspace menu</DialogTitle>
        <DialogDescription className="sr-only">Navigate to a LeadFlow AI page.</DialogDescription>
        <div className="flex h-14 items-center border-b px-4"><Wordmark /></div>
        <Navigation compact={false} find={find} close={() => showMenu(false)} />
      </DialogContent>
    </Dialog>
    {finder && <PageFinder open={finder} change={search} />}
    <div className="min-w-0 flex-1">
      <TopNavigation menu={() => showMenu(true)} />
      <main id="content" className="mx-auto max-w-[1700px] p-4 lg:p-6">{children}</main>
    </div>
  </div>
}
