"use client";

/**
 * In-app notifications (mirror backend/app/schemas/notification.py and
 * backend/app/api/routes/notifications.py).
 *
 * The bell in the sidebar polls the unread count. Pages that change notifications
 * call `notificationsChanged()` so the bell updates at once instead of at the next poll.
 */

import { useCallback, useEffect, useState } from "react";

import { api, type Role } from "@/lib/api";
import { DASHBOARD_PATH } from "@/lib/auth";

export interface AppNotification {
  notification_id: number;
  /** Which event it was, e.g. "shortlisted", "job_match", "drive_created". */
  type: string;
  title: string | null;
  message: string;
  /** The page in this web app that the notification is about, if any. */
  link: string | null;
  is_read: boolean;
  created_at: string;
}

export interface NotificationList {
  items: AppNotification[];
  unread_count: number;
  total: number;
}

/** How often the bell asks the server for new notifications. */
const POLL_MS = 30_000;
const CHANGED_EVENT = "gradfolio:notifications-changed";

export function notificationsPath(role: Role): string {
  return `${DASHBOARD_PATH[role]}/notifications`;
}

/** Tell every bell on the page to refresh its count now. */
export function notificationsChanged() {
  window.dispatchEvent(new Event(CHANGED_EVENT));
}

/** The number of unread notifications, kept up to date while the page is open. */
export function useUnreadCount(): number {
  const [count, setCount] = useState(0);

  const refresh = useCallback(async () => {
    try {
      const body = await api<{ unread_count: number }>("/notifications/unread-count");
      setCount(body.unread_count);
    } catch {
      // The bell is not important enough to show an error; the next poll tries again.
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- loading the count on mount is the point of this hook
    refresh();
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible") refresh();
    }, POLL_MS);
    window.addEventListener(CHANGED_EVENT, refresh);
    window.addEventListener("focus", refresh);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener(CHANGED_EVENT, refresh);
      window.removeEventListener("focus", refresh);
    };
  }, [refresh]);

  return count;
}

/** "just now", "5 min ago", "3 h ago", "2 days ago", then the date. */
export function timeAgo(iso: string): string {
  const seconds = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (seconds < 60) return "just now";
  if (seconds < 3600) return `${Math.floor(seconds / 60)} min ago`;
  if (seconds < 86_400) return `${Math.floor(seconds / 3600)} h ago`;
  if (seconds < 7 * 86_400) {
    const days = Math.floor(seconds / 86_400);
    return `${days} day${days === 1 ? "" : "s"} ago`;
  }
  return new Date(iso).toLocaleDateString();
}
