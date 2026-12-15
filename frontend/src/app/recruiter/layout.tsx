"use client";

import { AppShell } from "@/components/app-shell";

/** Every page under /recruiter is for the "recruiter" role only. */
export default function Layout({ children }: { children: React.ReactNode }) {
  return <AppShell role="recruiter">{children}</AppShell>;
}
