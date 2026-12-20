import { Link, useRouterState } from "@tanstack/react-router";
import {
    CalendarClock,
    Compass,
    LayoutDashboard,
    ListChecks,
    Moon,
    PiggyBank,
    Plane,
    Receipt,
    Settings,
    Sun,
    TrendingUp
} from "lucide-react";
import type { ReactNode } from "react";

import { useActiveProfile, useReviewCount } from "@/api/hooks";
import { Button } from "@/components/ui/button";
import { ProfileSwitcher } from "@/features/profiles/profile-switcher";
import { useTheme } from "@/lib/theme";
import { cn } from "@/lib/utils";

type NavItem = {
  to: string;
  label: string;
  icon: ReactNode;
};

// Routes are placeholders in Task 1; later tasks flesh out each page.
const NAV: NavItem[] = [
  { to: "/", label: "Dashboard", icon: <LayoutDashboard /> },
  { to: "/transactions", label: "Transactions", icon: <Receipt /> },
  { to: "/review", label: "Review", icon: <ListChecks /> },
  { to: "/trips", label: "Trips", icon: <Plane /> },
  { to: "/trip-planner", label: "Trip planner", icon: <Compass /> },
  { to: "/recurring", label: "Recurring", icon: <CalendarClock /> },
  { to: "/runway", label: "Runway", icon: <TrendingUp /> },
  { to: "/goals", label: "Goals", icon: <PiggyBank /> },
  { to: "/settings", label: "Settings", icon: <Settings /> },
];

function ThemeToggle() {
  const { resolvedTheme, toggle } = useTheme();
  return (
    <Button
      variant="ghost"
      size="icon"
      onClick={toggle}
      aria-label={
        resolvedTheme === "dark" ? "Switch to light mode" : "Switch to dark mode"
      }
    >
      {resolvedTheme === "dark" ? <Sun /> : <Moon />}
    </Button>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = useRouterState({ select: (s) => s.location.pathname });
  const reviewCount = useReviewCount();
  const activeProfile = useActiveProfile();
  const pendingReview = reviewCount.data?.count ?? 0;

  return (
    <div className="flex h-full">
      <aside className="hidden w-60 shrink-0 flex-col border-r border-sidebar-hover/50 bg-sidebar p-4 text-sidebar-foreground md:flex">
        <div className="flex items-center gap-2 px-2 py-3">
          <div className="flex size-8 items-center justify-center rounded-md bg-sidebar-accent text-sidebar-accent-foreground">
            <PiggyBank className="size-5" />
          </div>
          <div className="leading-tight">
            <p className="text-sm font-semibold">Budget Tracker</p>
            <p className="text-xs text-sidebar-muted-foreground">
              {activeProfile.data?.name ?? "Trip profile"}
            </p>
          </div>
        </div>
        <nav className="mt-3 flex flex-1 flex-col gap-1">
          {NAV.map((item) => {
            const active =
              item.to === "/"
                ? pathname === "/"
                : pathname.startsWith(item.to);
            return (
              <Link
                key={item.to}
                to={item.to}
                className={cn(
                  "flex items-center gap-3 rounded-md px-3 py-2.5 text-sm font-medium transition-colors duration-[120ms] ease-standard focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sidebar-ring focus-visible:ring-offset-2 focus-visible:ring-offset-sidebar [&_svg]:size-4",
                  active
                    ? "bg-sidebar-accent font-semibold text-sidebar-accent-foreground"
                    : "text-sidebar-muted-foreground hover:bg-sidebar-hover hover:text-sidebar-foreground",
                )}
              >
                {item.icon}
                <span className="flex-1">{item.label}</span>
                {item.to === "/review" && pendingReview > 0 && (
                  <span className="rounded-full bg-sidebar-accent px-1.5 text-xs font-semibold text-sidebar-accent-foreground tabular-nums">
                    {pendingReview}
                  </span>
                )}
              </Link>
            );
          })}
        </nav>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex min-h-14 items-center justify-between gap-2 border-b border-border bg-card px-4 py-2 md:h-14 md:px-6 md:py-0 lg:px-8">
          <div className="flex min-w-0 items-center gap-2 md:hidden">
            <PiggyBank className="size-5 shrink-0 text-primary" />
            <span className="truncate text-sm font-semibold">Budget Tracker</span>
          </div>
          <div className="hidden md:block" />
          <div className="flex shrink-0 items-center gap-2">
            <div className="header-profile-switcher">
              <ProfileSwitcher />
            </div>
            <ThemeToggle />
          </div>
        </header>
        <main className="min-h-0 flex-1 overflow-auto bg-background p-4 md:p-6 lg:px-8 lg:py-7">
          <div key={pathname} className="route-content min-h-full">
            {children}
          </div>
        </main>
      </div>
    </div>
  );
}
