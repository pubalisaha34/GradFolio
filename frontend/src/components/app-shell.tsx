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
  BarChart3,
  Bell,
  Briefcase,
  Building2,
  CalendarClock,
  ClipboardList,
  FileText,
  GraduationCap,
  Handshake,
  LayoutDashboard,
  Landmark,
  LogOut,
  PieChart,
  Target,
  type LucideIcon,
  Megaphone,
  User as UserIcon,
  Users,
  Route,
} from "lucide-react";

import type { Role } from "@/lib/api";
import { DASHBOARD_PATH, ROLE_LABEL, useAuth } from "@/lib/auth";
import { NotificationBell, UnreadBadge } from "@/components/notifications/notification-bell";
import { notificationsPath, useUnreadCount } from "@/lib/notifications";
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
    { label: "Jobs and matches", href: "/student/jobs", icon: Briefcase },
    { label: "Skill roadmap", href: "/student/roadmap", icon: Route },
    { label: "Applications", href: "/student/applications", icon: ClipboardList },
    { label: "Notifications", href: "/student/notifications", icon: Bell },
  ],
  recruiter: [
    { label: "Overview", href: "/recruiter", icon: LayoutDashboard },
    { label: "Company profile", href: "/recruiter/company", icon: Building2 },
    { label: "Jobs", href: "/recruiter/jobs", icon: Briefcase },
    { label: "Applicants", href: "/recruiter/applicants", icon: Users },
    { label: "Interviews", href: "/recruiter/interviews", icon: CalendarClock },
    { label: "Offers", href: "/recruiter/offers", icon: Handshake },
    { label: "Notifications", href: "/recruiter/notifications", icon: Bell },
  ],
  placement_cell: [
    { label: "Dashboard", href: "/placement-cell", icon: LayoutDashboard },
    { label: "Students", href: "/placement-cell/students", icon: GraduationCap },
    { label: "Companies", href: "/placement-cell/companies", icon: Building2 },
    { label: "Placement drives", href: "/placement-cell/drives", icon: Megaphone },
    { label: "Applications", href: "/placement-cell/applications", icon: ClipboardList },
    { label: "Analytics", href: "/placement-cell/analytics", icon: PieChart },
    { label: "Reports", href: "/placement-cell/reports", icon: BarChart3 },
    { label: "Notifications", href: "/placement-cell/notifications", icon: Bell },
  ],
  admin: [
    { label: "Users", href: "/admin", icon: Users },
    { label: "Departments", href: "/admin/departments", icon: Landmark },
    { label: "Notifications", href: "/admin/notifications", icon: Bell },
  ],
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
  const { user, loading } = useAuth();

  if (loading || !user || user.role !== role) {
    return <RouteGuard role={role} />;
  }
  return <Shell role={role}>{children}</Shell>;
}

/** Sends visitors who may not see this section elsewhere, and shows "Loading…" meanwhile. */
function RouteGuard({ role }: { role: Role }) {
  const { user, loading } = useAuth();
  const router = useRouter();

  // Route guard: runs whenever the login state changes.
  useEffect(() => {
    if (loading) return;
    if (!user) router.replace("/login");
    else if (user.role !== role) router.replace(DASHBOARD_PATH[user.role]);
  }, [loading, user, role, router]);

  return <div className="flex min-h-screen items-center justify-center text-muted-foreground">Loading…</div>;
}

/** The sidebar and page, for a logged-in user of the right role. */
function Shell({ role, children }: { role: Role; children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  // Only polled once the user is known to be logged in with the right role.
  const unread = useUnreadCount();

  const name = user!.display_name;

  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 flex h-screen w-64 shrink-0 flex-col bg-sidebar px-4 py-6 text-sidebar-foreground">
        <div className="flex items-center gap-3 px-2">
          <div className="flex size-10 items-center justify-center rounded-lg bg-brand text-lg font-bold text-sidebar">
            G
          </div>
          <span className="flex-1 text-xl font-semibold text-white">GradFolio</span>
          <NotificationBell role={role} count={unread} />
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
                <span className="flex-1">{item.label}</span>
                {item.href === notificationsPath(role) && <UnreadBadge count={unread} />}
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

/** The white header bar at the top of a page: a title, an optional subtitle and optional buttons on the right. */
export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: string; actions?: React.ReactNode }) {
  return (
    <header className="flex flex-wrap items-center gap-4 border-b bg-card px-8 py-6">
      <div className="min-w-0 flex-1">
        <h1 className="text-2xl font-bold">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-muted-foreground">{subtitle}</p>}
      </div>
      {actions}
    </header>
  );
}
