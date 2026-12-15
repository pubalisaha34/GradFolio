"use client";

/**
 * The frame around every logged-in page: the navy sidebar on the left and the
 * page content on the right (see the dashboard mockup).
 *
 * It also guards the page: visitors who are not logged in are sent to /login,
 * and users of another role are sent to their own dashboard.
 */

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import {
  Bell,
  Briefcase,
  Building2,
  ClipboardList,
  FileText,
  LayoutDashboard,
  LogOut,
  Target,
  type LucideIcon,
  User as UserIcon,
  Users,
} from "lucide-react";

import type { Role } from "@/lib/api";
import { DASHBOARD_PATH, ROLE_LABEL, useAuth } from "@/lib/auth";
import { cn } from "@/lib/utils";

interface NavItem {
  label: string;
  href: string;
  icon: LucideIcon;
  /** Pages that are planned but not built yet are shown greyed out. */
  comingSoon?: boolean;
}

const NAV_ITEMS: Record<Role, NavItem[]> = {
  student: [
    { label: "Dashboard", href: "/student", icon: LayoutDashboard },
    { label: "My profile", href: "/student/profile", icon: UserIcon },
    { label: "Resume analysis", href: "/student/resume", icon: FileText },
    { label: "Domain readiness", href: "/student/readiness", icon: Target },
    { label: "Jobs and matches", href: "#", icon: Briefcase, comingSoon: true },
    { label: "Applications", href: "#", icon: ClipboardList, comingSoon: true },
    { label: "Notifications", href: "#", icon: Bell, comingSoon: true },
  ],
  recruiter: [
    { label: "Dashboard", href: "/recruiter", icon: LayoutDashboard },
    { label: "Jobs", href: "#", icon: Briefcase, comingSoon: true },
    { label: "Applicants", href: "#", icon: Users, comingSoon: true },
  ],
  placement_cell: [
    { label: "Dashboard", href: "/placement-cell", icon: LayoutDashboard },
    { label: "Drives", href: "#", icon: Building2, comingSoon: true },
    { label: "Reports", href: "#", icon: ClipboardList, comingSoon: true },
  ],
  admin: [{ label: "Users", href: "/admin", icon: Users }],
};

function initials(text: string): string {
  return text
    .split(/[\s@._-]+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]!.toUpperCase())
    .join("");
}

export function AppShell({
  role,
  children,
}: {
  /** The role allowed to see this section of the app. */
  role: Role;
  children: React.ReactNode;
}) {
  const { user, loading, logout } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  // Route guard: runs whenever the login state changes.
  useEffect(() => {
    if (loading) return;
    if (!user) router.replace("/login");
    else if (user.role !== role) router.replace(DASHBOARD_PATH[user.role]);
  }, [loading, user, role, router]);

  if (loading || !user || user.role !== role) {
    return <div className="flex min-h-screen items-center justify-center text-muted-foreground">Loading…</div>;
  }

  const name = user.display_name;

  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 flex h-screen w-64 shrink-0 flex-col bg-sidebar px-4 py-6 text-sidebar-foreground">
        <div className="flex items-center gap-3 px-2">
          <div className="flex size-10 items-center justify-center rounded-lg bg-brand text-lg font-bold text-sidebar">
            G
          </div>
          <span className="text-xl font-semibold text-white">GradFolio</span>
        </div>

        <p className="mt-8 px-2 text-xs font-semibold tracking-wider text-sidebar-muted uppercase">
          {ROLE_LABEL[role]}
        </p>
        <nav className="mt-3 flex flex-col gap-1">
          {NAV_ITEMS[role].map((item) => {
            const active = pathname === item.href;
            const Icon = item.icon;
            if (item.comingSoon) {
              return (
                <span
                  key={item.label}
                  title="Coming in a later version"
                  className="flex cursor-not-allowed items-center gap-3 rounded-lg px-3 py-2.5 text-sm text-sidebar-muted/70"
                >
                  <Icon className="size-4" />
                  {item.label}
                </span>
              );
            }
            return (
              <Link
                key={item.label}
                href={item.href}
                className={cn(
                  "flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm transition-colors hover:bg-sidebar-active",
                  active && "border-l-4 border-brand bg-sidebar-active font-semibold text-white",
                )}
              >
                <Icon className="size-4" />
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div className="mt-auto flex items-center gap-3 rounded-lg bg-sidebar-active px-3 py-3">
          <div className="flex size-9 items-center justify-center rounded-full bg-brand text-sm font-bold text-sidebar">
            {initials(name)}
          </div>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold text-white">{name}</p>
            <p className="text-xs text-sidebar-muted">{ROLE_LABEL[role]}</p>
          </div>
          <button
            onClick={() => {
              logout();
              router.replace("/login");
            }}
            className="rounded p-1 text-sidebar-muted hover:text-white"
            aria-label="Log out"
            title="Log out"
          >
            <LogOut className="size-4" />
          </button>
        </div>
      </aside>

      <main className="min-w-0 flex-1">{children}</main>
    </div>
  );
}

/** The white header bar at the top of a page: a title and an optional subtitle. */
export function PageHeader({ title, subtitle }: { title: string; subtitle?: string }) {
  return (
    <header className="border-b bg-card px-8 py-6">
      <h1 className="text-2xl font-bold">{title}</h1>
      {subtitle && <p className="mt-1 text-sm text-muted-foreground">{subtitle}</p>}
    </header>
  );
}
