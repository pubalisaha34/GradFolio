"use client";

/**
 * The notifications page, shared by all four roles (each role has a tiny page file
 * under its own section that renders this). Lists the user's notifications, newest
 * first, with mark as read / unread, mark all as read and delete.
 */

import { useRouter } from "next/navigation";
import { useState } from "react";
import {
  Bell,
  Briefcase,
  CalendarClock,
  Check,
  CheckCheck,
  ClipboardList,
  Handshake,
  Megaphone,
  Send,
  Star,
  Trash2,
  UserPlus,
  type LucideIcon,
} from "lucide-react";

import { PageHeader } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { api } from "@/lib/api";
import { notificationsChanged, timeAgo, type AppNotification, type NotificationList } from "@/lib/notifications";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

const ICONS: Record<string, LucideIcon> = {
  application_submitted: ClipboardList,
  new_applicant: UserPlus,
  application_withdrawn: ClipboardList,
  application_status: ClipboardList,
  shortlisted: Star,
  interview_scheduled: CalendarClock,
  round_result: CalendarClock,
  offer_made: Handshake,
  job_match: Briefcase,
  job_posted: Briefcase,
  offer_recorded: Handshake,
  drive_created: Megaphone,
  placement_nudge: Send,
};

type Filter = "all" | "unread";

export function NotificationsPage() {
  const [filter, setFilter] = useState<Filter>("all");
  const list = useApi<NotificationList>(`/notifications?limit=200${filter === "unread" ? "&unread_only=true" : ""}`);
  const [error, setError] = useState<string | null>(null);
  const router = useRouter();

  async function run(action: () => Promise<unknown>) {
    setError(null);
    try {
      await action();
      notificationsChanged();
      await list.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong");
    }
  }

  const setRead = (n: AppNotification, read: boolean) =>
    run(() => api(`/notifications/${n.notification_id}/${read ? "read" : "unread"}`, { method: "POST" }));

  async function open(n: AppNotification) {
    if (!n.is_read) {
      await api(`/notifications/${n.notification_id}/read`, { method: "POST" }).catch(() => undefined);
      notificationsChanged();
    }
    if (n.link) router.push(n.link);
    else list.reload();
  }

  const unread = list.data?.unread_count ?? 0;

  return (
    <>
      <PageHeader
        title="Notifications"
        subtitle={unread > 0 ? `${unread} unread` : "You are all caught up."}
        actions={
          <Button
            variant="outline"
            disabled={unread === 0}
            onClick={() => run(() => api("/notifications/read-all", { method: "POST" }))}
          >
            <CheckCheck />
            Mark all as read
          </Button>
        }
      />
      <div className="flex max-w-4xl flex-col gap-4 p-8">
        <div className="flex gap-2">
          {(["all", "unread"] as Filter[]).map((f) => (
            <Button key={f} size="sm" variant={filter === f ? "default" : "outline"} onClick={() => setFilter(f)}>
              {f === "all" ? "All" : "Unread"}
            </Button>
          ))}
        </div>

        {error && <p className="text-sm text-destructive">{error}</p>}
        {list.error && <p className="text-sm text-destructive">{list.error}</p>}
        {list.loading && !list.data && <p className="text-muted-foreground">Loading…</p>}
        {list.data?.items.length === 0 && (
          <Card className="flex flex-col items-center gap-2 py-12 text-center text-muted-foreground">
            <Bell className="size-8" />
            <p>{filter === "unread" ? "No unread notifications." : "No notifications yet."}</p>
          </Card>
        )}

        {list.data && list.data.items.length > 0 && (
          <Card className="gap-0 divide-y py-0">
            {list.data.items.map((n) => {
              const Icon = ICONS[n.type] ?? Bell;
              return (
                <div
                  key={n.notification_id}
                  className={cn("flex items-start gap-4 px-5 py-4", !n.is_read && "bg-primary/5")}
                >
                  <div
                    className={cn(
                      "mt-0.5 flex size-9 shrink-0 items-center justify-center rounded-full",
                      n.is_read ? "bg-muted text-muted-foreground" : "bg-primary/10 text-primary",
                    )}
                  >
                    <Icon className="size-4" />
                  </div>
                  <button onClick={() => open(n)} className="min-w-0 flex-1 text-left">
                    <p className={cn("text-sm", !n.is_read && "font-semibold")}>
                      {n.title ?? "Notification"}
                      {!n.is_read && <span className="ml-2 inline-block size-2 rounded-full bg-primary align-middle" />}
                    </p>
                    <p className="mt-0.5 text-sm text-muted-foreground">{n.message}</p>
                    <p className="mt-1 text-xs text-muted-foreground">{timeAgo(n.created_at)}</p>
                  </button>
                  <div className="flex shrink-0 gap-1">
                    <Button
                      size="icon-sm"
                      variant="ghost"
                      title={n.is_read ? "Mark as unread" : "Mark as read"}
                      aria-label={n.is_read ? "Mark as unread" : "Mark as read"}
                      onClick={() => setRead(n, !n.is_read)}
                    >
                      {n.is_read ? <Bell /> : <Check />}
                    </Button>
                    <Button
                      size="icon-sm"
                      variant="ghost"
                      title="Delete"
                      aria-label="Delete"
                      onClick={() => run(() => api(`/notifications/${n.notification_id}`, { method: "DELETE" }))}
                    >
                      <Trash2 />
                    </Button>
                  </div>
                </div>
              );
            })}
          </Card>
        )}
      </div>
    </>
  );
}
