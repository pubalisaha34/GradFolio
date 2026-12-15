"use client";

import { AppShell } from "@/components/app-shell";

/** Every page under /placement-cell is for the "placement_cell" role only. */
export default function Layout({ children }: { children: React.ReactNode }) {
  return <AppShell role="placement_cell">{children}</AppShell>;
}
