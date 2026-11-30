import { Link, useRouterState } from "@tanstack/react-router";
import type { ReactNode } from "react";
import {
  BookOpen, LayoutDashboard, Search, BookMarked, User, Boxes, ArrowLeftRight, Undo2,
  Inbox, Users, ShieldCheck, Building2, Library, Globe2, LogOut, MapPin, Bell,
} from "lucide-react";

export function Logo({ light = false }: { light?: boolean }) {
  return (
    <div className="flex items-center gap-2.5">
      <div className="flex h-9 w-9 items-center justify-center rounded-md bg-gold text-primary">
        <BookOpen className="h-5 w-5" />
      </div>
      <div className="leading-tight">
        <div className={`font-display text-base font-semibold ${light ? "text-sidebar-foreground" : "text-foreground"}`}>Aalto Commons</div>
        <div className={`text-[11px] uppercase tracking-wider ${light ? "text-sidebar-muted" : "text-muted-foreground"}`}>University Library Network</div>
      </div>
    </div>
  );
}

type NavItem = { label: string; icon: typeof BookOpen; to?: string };
const navs: Record<string, NavItem[]> = {
  student: [
    { label: "Dashboard", icon: LayoutDashboard, to: "/student" },
    { label: "Search Books", icon: Search, to: "/availability" },
    { label: "My Loans", icon: BookMarked, to: "/student/loans" },
    { label: "Profile", icon: User, to: "/student/profile" },
  ],
  librarian: [
    { label: "Dashboard", icon: LayoutDashboard, to: "/librarian" },
    { label: "Local Inventory", icon: Boxes, to: "/librarian/inventory" },
    { label: "Loans", icon: ArrowLeftRight, to: "/librarian/loans" },
    { label: "Returns", icon: Undo2, to: "/librarian/returns" },
    { label: "Book Requests", icon: Inbox, to: "/librarian/requests" },
    { label: "Global Availability", icon: Globe2, to: "/availability" },
  ],
  admin: [
    { label: "Dashboard", icon: LayoutDashboard, to: "/admin" },
    { label: "Users", icon: Users, to: "/admin/users" },
    { label: "Roles & Permissions", icon: ShieldCheck, to: "/admin/roles" },
    { label: "Campuses", icon: Building2, to: "/admin/campuses" },
    { label: "Global Book Catalog", icon: Library },
  ],
};

export function AppShell({
  role, user, campus, campusLabel = "Home campus", title, subtitle, actions, children,
}: {
  role: "student" | "librarian" | "admin"; user: { name: string; role: string };
  campus?: string; campusLabel?: string; title: string; subtitle?: string; actions?: ReactNode; children: ReactNode;
}) {
  const path = useRouterState({ select: (s) => s.location.pathname });
  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 flex h-screen w-64 shrink-0 flex-col bg-sidebar px-4 py-5">
        <Logo light />
        <div className="mt-8 text-[11px] font-medium uppercase tracking-wider text-sidebar-muted">{user.role}</div>
        <nav className="mt-2 flex flex-col gap-0.5">
          {(navs[role] ?? []).map((n) => {
            const active = n.to === path;
            const cls = `flex items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors ${active ? "bg-sidebar-accent text-sidebar-foreground font-medium" : "text-sidebar-muted hover:bg-sidebar-accent/60 hover:text-sidebar-foreground"}`;
            return n.to ? (
              <Link key={n.label} to={n.to} className={cls}><n.icon className="h-4 w-4" />{n.label}</Link>
            ) : (
              <button key={n.label} className={cls}><n.icon className="h-4 w-4" />{n.label}</button>
            );
          })}
        </nav>
        <div className="mt-auto border-t border-sidebar-border pt-4">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-full bg-sidebar-accent text-xs font-semibold text-sidebar-foreground">
              {user.name.split(" ").map((p) => p[0]).join("")}
            </div>
            <div className="min-w-0 flex-1">
              <div className="truncate text-sm text-sidebar-foreground">{user.name}</div>
              <div className="text-xs text-sidebar-muted">{user.role}</div>
            </div>
            <Link to="/" aria-label="Sign out" className="text-sidebar-muted hover:text-sidebar-foreground"><LogOut className="h-4 w-4" /></Link>
          </div>
        </div>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-16 items-center justify-between border-b bg-card px-8">
          <div className="flex items-center gap-2 text-sm text-muted-foreground">
            <RoleSwitch />
          </div>
          <div className="flex items-center gap-4">
            {campus && (
              <div className="flex items-center gap-2 rounded-full border bg-info-soft px-3 py-1.5 text-sm">
                <MapPin className="h-3.5 w-3.5 text-primary" />
                <span className="text-muted-foreground">{campusLabel}:</span>
                <span className="font-medium text-primary">{campus}</span>
              </div>
            )}
            <button aria-label="Notifications" className="relative text-muted-foreground hover:text-foreground">
              <Bell className="h-5 w-5" />
              <span className="absolute -right-0.5 -top-0.5 h-2 w-2 rounded-full bg-destructive" />
            </button>
          </div>
        </header>
        <main className="flex-1 px-8 py-7">
          <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
            <div>
              <h1 className="font-display text-2xl font-semibold">{title}</h1>
              {subtitle && <p className="mt-1 text-sm text-muted-foreground">{subtitle}</p>}
            </div>
            {actions && <div className="flex gap-2">{actions}</div>}
          </div>
          {children}
        </main>
      </div>
    </div>
  );
}

function RoleSwitch() {
  const items = [
    { to: "/student", l: "Student" }, { to: "/librarian", l: "Librarian" },
    { to: "/admin", l: "Administrator" }, { to: "/availability", l: "Global Availability" },
  ] as const;
  return (
    <div className="flex items-center gap-1">
      <span className="mr-2 text-xs uppercase tracking-wider">Demo views</span>
      {items.map((i) => (
        <Link key={i.to} to={i.to} className="rounded px-2 py-1 text-xs hover:bg-muted" activeProps={{ className: "bg-accent text-accent-foreground font-medium" }}>{i.l}</Link>
      ))}
    </div>
  );
}

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <section className={`rounded-lg border bg-card ${className}`}>{children}</section>;
}

export function CardHeader({ title, desc, right }: { title: string; desc?: string; right?: ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-4 border-b px-5 py-4">
      <div>
        <h2 className="text-sm font-semibold">{title}</h2>
        {desc && <p className="mt-0.5 text-xs text-muted-foreground">{desc}</p>}
      </div>
      {right}
    </div>
  );
}

export function Stat({ label, value, hint, icon: Icon, tone = "default" }: { label: string; value: string; hint?: string; icon: typeof BookOpen; tone?: "default" | "success" | "warning" | "danger" }) {
  const toneCls = { default: "bg-info-soft text-primary", success: "bg-success-soft text-success", warning: "bg-warning-soft text-warning", danger: "bg-danger-soft text-destructive" }[tone];
  return (
    <Card className="p-5">
      <div className="flex items-center justify-between">
        <span className="text-sm text-muted-foreground">{label}</span>
        <span className={`flex h-8 w-8 items-center justify-center rounded-md ${toneCls}`}><Icon className="h-4 w-4" /></span>
      </div>
      <div className="mt-3 text-2xl font-semibold">{value}</div>
      {hint && <div className="mt-1 text-xs text-muted-foreground">{hint}</div>}
    </Card>
  );
}

const badgeTones = {
  success: "bg-success-soft text-success", warning: "bg-warning-soft text-warning",
  danger: "bg-danger-soft text-destructive", info: "bg-info-soft text-primary", muted: "bg-muted text-muted-foreground",
};
export function Badge({ tone = "muted", children }: { tone?: keyof typeof badgeTones; children: ReactNode }) {
  return <span className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ${badgeTones[tone]}`}>{children}</span>;
}

export function Btn({ variant = "primary", children, className = "", ...p }: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "outline" | "ghost" }) {
  const v = { primary: "bg-primary text-primary-foreground hover:bg-primary/90", outline: "border bg-card hover:bg-muted", ghost: "text-primary hover:bg-accent" }[variant];
  return <button {...p} className={`inline-flex items-center justify-center gap-2 rounded-md px-3.5 py-2 text-sm font-medium transition-colors ${v} ${className}`}>{children}</button>;
}

export function Table({ head, children }: { head: string[]; children: ReactNode }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b bg-muted/60 text-left text-xs uppercase tracking-wide text-muted-foreground">
            {head.map((h) => <th key={h} className="px-5 py-2.5 font-medium">{h}</th>)}
          </tr>
        </thead>
        <tbody className="divide-y">{children}</tbody>
      </table>
    </div>
  );
}
export const td = "px-5 py-3 align-middle";

export function SearchInput({ placeholder, value, onChange }: { placeholder: string; value?: string; onChange?: (v: string) => void }) {
  return (
    <div className="relative flex-1">
      <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
      <input value={value} onChange={(e) => onChange?.(e.target.value)} placeholder={placeholder}
        className="w-full rounded-md border bg-card py-2.5 pl-9 pr-3 text-sm outline-none focus:border-ring focus:ring-2 focus:ring-ring/20" />
    </div>
  );
}
