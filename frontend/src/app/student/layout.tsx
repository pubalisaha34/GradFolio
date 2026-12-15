"use client";

import { AppShell } from "@/components/app-shell";

/** Every page under /student is for the "student" role only. */
export default function Layout({ children }: { children: React.ReactNode }) {
  return <AppShell role="student">{children}</AppShell>;
}
