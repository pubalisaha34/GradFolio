"use client";

/**
 * The frame around every logged-in page: the navy sidebar on the left and the
 * page content on the right (see the dashboard mockup). On phones and tablets
 * the sidebar becomes a slide-in menu opened from a top bar.
 *
 * It also guards the page: visitors who are not logged in are sent to /login,
 * and users of another role are sent to their own dashboard.
 */

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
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
  Menu,
  PieChart,
  Target,
  type LucideIcon,
  Megaphone,
  User as UserIcon,
  Users,
  Route,
  X,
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

/** The few pages each role uses most, shown as a tab bar at the bottom of the screen on phones and tablets. */
const TAB_ITEMS: Record<Role, NavItem[]> = {
  student: [
    { label: "Home", href: "/student", icon: LayoutDashboard },
    { label: "Jobs", href: "/student/jobs", icon: Briefcase },
    { label: "Resume", href: "/student/resume", icon: FileText },
    { label: "Applied", href: "/student/applications", icon: ClipboardList },
  ],
  recruiter: [
    { label: "Overview", href: "/recruiter", icon: LayoutDashboard },
    { label: "Jobs", href: "/recruiter/jobs", icon: Briefcase },
    { label: "Applicants", href: "/recruiter/applicants", icon: Users },
    { label: "Interviews", href: "/recruiter/interviews", icon: CalendarClock },
  ],
  placement_cell: [
    { label: "Home", href: "/placement-cell", icon: LayoutDashboard },
    { label: "Students", href: "/placement-cell/students", icon: GraduationCap },
    { label: "Drives", href: "/placement-cell/drives", icon: Megaphone },
    { label: "Analytics", href: "/placement-cell/analytics", icon: PieChart },
  ],
  admin: [
    { label: "Users", href: "/admin", icon: Users },
    { label: "Departments", href: "/admin/departments", icon: Landmark },
    { label: "Alerts", href: "/admin/notifications", icon: Bell },
  ],
};

/** A tab is active on its own page and on pages below it (/recruiter/jobs/new counts as Jobs). */
function isTabActive(href: string, pathname: string, role: Role): boolean {
  if (pathname === href) return true;
  return href !== DASHBOARD_PATH[role] && pathname.startsWith(`${href}/`);
}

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

/**
 * The sidebar and page, for a logged-in user of the right role.
 *
 * From the lg breakpoint (1024px) up the sidebar is always shown on the left.
 * On phones and tablets it is hidden behind a menu button in a slim top bar
 * and slides in from the left as a drawer.
 */
function Shell({ role, children }: { role: Role; children: React.ReactNode }) {
  const pathname = usePathname();
  // Only polled once the user is known to be logged in with the right role.
  const unread = useUnreadCount();
  // The drawer remembers the page it was opened on, so it closes by itself after navigating.
  const [menuOpenOn, setMenuOpenOn] = useState<string | null>(null);
  const menuOpen = menuOpenOn === pathname;
  const setMenuOpen = (open: boolean) => setMenuOpenOn(open ? pathname : null);

  // While the drawer is open: Escape closes it and the page behind does not scroll.
  useEffect(() => {
    if (!menuOpen) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setMenuOpenOn(null);
    };
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    window.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = previousOverflow;
      window.removeEventListener("keydown", onKey);
    };
  }, [menuOpen]);

  return (
    <div className="flex min-h-screen flex-col lg:flex-row">
      {/* Top bar on phones and tablets */}
      <header className="sticky top-0 z-30 flex h-14 items-center gap-2.5 bg-sidebar px-4 text-sidebar-foreground lg:hidden">
        <Logo small />
        <NotificationBell role={role} count={unread} />
      </header>

      {/* Tab bar on phones and tablets: the main pages plus "More", which opens the full menu */}
      <nav
        aria-label="Main"
        className="fixed inset-x-0 bottom-0 z-30 border-t bg-card pb-[env(safe-area-inset-bottom)] shadow-[0_-2px_8px_rgba(27,37,65,0.06)] lg:hidden"
      >
        <div className="mx-auto flex max-w-xl">
          {TAB_ITEMS[role].map((item) => {
            const active = isTabActive(item.href, pathname, role);
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "flex h-16 flex-1 flex-col items-center justify-center gap-1 text-[11px] font-medium text-muted-foreground transition-colors",
                  active && "text-primary",
                )}
              >
                <span className={cn("flex h-7 w-12 items-center justify-center rounded-full", active && "bg-primary/10")}>
                  <Icon className="size-5" />
                </span>
                {item.label}
              </Link>
            );
          })}
          <button
            onClick={() => setMenuOpen(true)}
            aria-label="More pages"
            aria-expanded={menuOpen}
            aria-controls="app-menu"
            className={cn(
              "flex h-16 flex-1 flex-col items-center justify-center gap-1 text-[11px] font-medium text-muted-foreground",
              !TAB_ITEMS[role].some((item) => isTabActive(item.href, pathname, role)) && "text-primary",
            )}
          >
            <span className="relative flex h-7 w-12 items-center justify-center rounded-full">
              <Menu className="size-5" />
            </span>
            More
          </button>
        </div>
      </nav>

      {/* Sidebar: always visible on large screens */}
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col bg-sidebar px-4 py-6 text-sidebar-foreground lg:flex">
        <SidebarContent role={role} unread={unread} />
      </aside>

      {/* The same sidebar as a drawer on phones and tablets */}
      {menuOpen && (
        <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true" aria-label="Menu">
          <div className="absolute inset-0 bg-black/50" onClick={() => setMenuOpen(false)} />
          <aside
            id="app-menu"
            className="absolute inset-y-0 left-0 flex w-72 max-w-[85vw] flex-col overflow-y-auto bg-sidebar px-4 py-5 text-sidebar-foreground shadow-xl animate-in slide-in-from-left duration-200"
          >
            <SidebarContent role={role} unread={unread} onClose={() => setMenuOpen(false)} />
          </aside>
        </div>
      )}

      {/* pb-24: room for the tab bar on phones and tablets */}
      <main data-app-main className="min-w-0 flex-1 pb-24 lg:pb-0">
        {children}
      </main>
    </div>
  );
}

function Logo({ small = false }: { small?: boolean }) {
  return (
    <>
      <div
        className={cn(
          "flex items-center justify-center rounded-lg bg-brand font-bold text-sidebar",
          small ? "size-8 text-base" : "size-10 text-lg",
        )}
      >
        G
      </div>
      <span className={cn("flex-1 font-semibold text-white", small ? "text-lg" : "text-xl")}>GradFolio</span>
    </>
  );
}

/** Logo, navigation links and the signed-in user, shared by the sidebar and the drawer. */
function SidebarContent({ role, unread, onClose }: { role: Role; unread: number; onClose?: () => void }) {
  const { user, logout } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const name = user!.display_name;

  return (
    <>
      <div className="flex items-center gap-3 px-2">
        <Logo />
        {onClose ? (
          <button
            onClick={onClose}
            className="rounded-lg p-2 text-sidebar-muted transition-colors hover:bg-sidebar-active hover:text-white"
            aria-label="Close menu"
          >
            <X className="size-5" />
          </button>
        ) : (
          <NotificationBell role={role} count={unread} />
        )}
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

      <div className="mt-auto flex items-center gap-3 rounded-lg bg-sidebar-active px-3 py-3 max-lg:mt-8">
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
    </>
  );
}

/** The white header bar at the top of a page: a title, an optional subtitle and optional buttons on the right. */
export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: string; actions?: React.ReactNode }) {
  return (
    <header className="flex flex-wrap items-center gap-4 border-b bg-card px-4 py-5 sm:px-8 sm:py-6">
      <div className="min-w-0 flex-[1_1_16rem]">
        <h1 className="text-xl font-bold sm:text-2xl">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-muted-foreground">{subtitle}</p>}
      </div>
      {/* On phones the buttons get their own row under the title; from sm up they sit beside it as before. */}
      {actions && <div className="flex w-full flex-wrap items-center gap-2 sm:contents">{actions}</div>}
    </header>
  );
}
