"use client";

/** The bell at the top of the sidebar, with the number of unread notifications. */

import Link from "next/link";
import { Bell } from "lucide-react";

import type { Role } from "@/lib/api";
import { notificationsPath } from "@/lib/notifications";
import { cn } from "@/lib/utils";

export function UnreadBadge({ count, className }: { count: number; className?: string }) {
  if (count <= 0) return null;
  return (
    <span
      className={cn(
        "flex h-5 min-w-5 items-center justify-center rounded-full bg-brand px-1.5 text-[11px] font-bold text-sidebar",
        className,
      )}
    >
      {count > 99 ? "99+" : count}
    </span>
  );
}

export function NotificationBell({ role, count }: { role: Role; count: number }) {
  const label = count > 0 ? `Notifications: ${count} unread` : "Notifications";
  return (
    <Link
      href={notificationsPath(role)}
      aria-label={label}
      title={label}
      className="relative rounded-lg p-2 text-sidebar-muted transition-colors hover:bg-sidebar-active hover:text-white"
    >
      <Bell className="size-5" />
      <UnreadBadge count={count} className="absolute -top-0.5 -right-0.5" />
    </Link>
  );
}
