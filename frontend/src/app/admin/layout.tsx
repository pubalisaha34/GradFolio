"use client";

import { AppShell } from "@/components/app-shell";

/** Every page under /admin is for the "admin" role only. */
export default function Layout({ children }: { children: React.ReactNode }) {
  return <AppShell role="admin">{children}</AppShell>;
}
