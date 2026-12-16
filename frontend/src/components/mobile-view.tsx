"use client";

/**
 * Pieces that make long pages tap-based on phones and tablets (below 1024px),
 * while desktops keep the original layout:
 *
 * - MobileTabs: a row of segmented tabs that shows one section of a page at a time.
 * - MobileSection: wraps one section. Below 1024px only the active section is shown;
 *   from 1024px up it uses `display: contents`, so the page lays out exactly as before.
 * - BackToList: the "Back" link at the top of a details screen.
 */

import { ChevronLeft } from "lucide-react";

import { cn } from "@/lib/utils";

export interface MobileTab {
  key: string;
  label: string;
}

export function MobileTabs({
  tabs,
  active,
  onChange,
  className,
}: {
  tabs: MobileTab[];
  active: string;
  onChange: (key: string) => void;
  className?: string;
}) {
  return (
    <div
      role="tablist"
      className={cn(
        "sticky top-14 z-20 -mx-4 -mt-4 flex gap-1.5 overflow-x-auto border-b bg-background/95 px-4 py-2.5 backdrop-blur sm:-mx-8 sm:-mt-8 sm:px-8 lg:hidden",
        "[scrollbar-width:none] [&::-webkit-scrollbar]:hidden",
        className,
      )}
    >
      {tabs.map((tab) => (
        <button
          key={tab.key}
          role="tab"
          aria-selected={tab.key === active}
          onClick={() => {
            onChange(tab.key);
            window.scrollTo({ top: 0 });
          }}
          className={cn(
            "shrink-0 rounded-full px-3.5 py-1.5 text-sm font-medium whitespace-nowrap text-muted-foreground transition-colors",
            tab.key === active ? "bg-primary text-primary-foreground" : "bg-card ring-1 ring-border hover:text-foreground",
          )}
        >
          {tab.label}
        </button>
      ))}
    </div>
  );
}

export function MobileSection({
  id,
  active,
  className,
  children,
}: {
  id: string;
  active: string;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <div role="tabpanel" className={cn("flex flex-col gap-4 sm:gap-6 lg:contents", id !== active && "max-lg:hidden", className)}>
      {children}
    </div>
  );
}

export function BackToList({ label, onClick }: { label: string; onClick: () => void }) {
  return (
    <button
      onClick={() => {
        onClick();
        window.scrollTo({ top: 0 });
      }}
      className="-ml-1 flex w-fit items-center gap-1 rounded-lg py-1 pr-2 text-sm font-medium text-primary lg:hidden"
    >
      <ChevronLeft className="size-4" />
      {label}
    </button>
  );
}
