import { Link, useRouterState } from "@tanstack/react-router";
import {
    CalendarClock,
    LayoutDashboard,
    ListChecks,
    Menu,
    Moon,
    PiggyBank,
    Plane,
    Plus,
    Receipt,
    Settings,
    Sun,
    TrendingUp
} from "lucide-react";
import { useState, type ReactNode } from "react";

import { useActiveProfile, useReviewCount } from "@/api/hooks";
import { Button } from "@/components/ui/button";
import { Sheet } from "@/components/ui/sheet";
import { ProfileSwitcher } from "@/features/profiles/profile-switcher";
import { useQuickAdd } from "@/features/transactions/quick-add-provider";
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

function NavigationLinks({
  pathname,
  pendingReview,
  mobile = false,
  onNavigate,
}: {
  pathname: string;
  pendingReview: number;
  mobile?: boolean;
  onNavigate?: () => void;
}) {
  const activePath = pathname === "/trip-planner" ? "/trips" : pathname;
  return (
    <>
      {NAV.map((item) => {
        const active =
          item.to === "/"
            ? activePath === "/"
            : activePath.startsWith(item.to);
        return (
          <Link
            key={item.to}
            to={item.to}
            aria-current={active ? "page" : undefined}
            onClick={onNavigate}
            className={cn(
              "flex items-center gap-3 rounded-md text-sm font-medium transition-colors duration-[120ms] ease-standard focus-visible:outline-none focus-visible:ring-2 [&_svg]:size-4",
              mobile
                ? "min-h-12 px-3 py-3 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-card"
                : "px-3 py-2.5 focus-visible:ring-sidebar-ring focus-visible:ring-offset-2 focus-visible:ring-offset-sidebar",
              active
                ? mobile
                  ? "bg-accent font-semibold text-accent-foreground"
                  : "bg-sidebar-accent font-semibold text-sidebar-accent-foreground"
                : mobile
                  ? "text-muted-foreground hover:bg-muted hover:text-foreground"
                  : "text-sidebar-muted-foreground hover:bg-sidebar-hover hover:text-sidebar-foreground",
            )}
          >
            {item.icon}
            <span className="flex-1">{item.label}</span>
            {item.to === "/review" && pendingReview > 0 && (
              <span
                className={cn(
                  "rounded-full px-1.5 text-xs font-semibold tabular-nums",
                  mobile
                    ? "bg-accent text-accent-foreground"
                    : "bg-sidebar-accent text-sidebar-accent-foreground",
                )}
              >
                {pendingReview}
              </span>
            )}
          </Link>
        );
      })}
    </>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = useRouterState({ select: (s) => s.location.pathname });
  const reviewCount = useReviewCount();
  const activeProfile = useActiveProfile();
  const quickAdd = useQuickAdd();
  const pendingReview = reviewCount.data?.count ?? 0;
  const hideQuickAdd =
    pathname === "/settings" ||
    pathname === "/runway" ||
    quickAdd.floatingActionHidden;
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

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
          <NavigationLinks pathname={pathname} pendingReview={pendingReview} />
        </nav>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex min-h-14 items-center justify-between gap-2 border-b border-border bg-card px-4 py-2 md:h-14 md:px-6 md:py-0 lg:px-8">
          <div className="flex min-w-0 items-center gap-2 md:hidden">
            <Button
              variant="ghost"
              size="icon"
              aria-label="Open navigation"
              aria-expanded={mobileNavOpen}
              onClick={() => setMobileNavOpen(true)}
            >
              <Menu />
            </Button>
            <PiggyBank className="size-5 shrink-0 text-primary" />
            <span className="hidden truncate text-sm font-semibold min-[380px]:inline">
              Budget Tracker
            </span>
          </div>
          <div className="hidden md:block" />
          <div className="flex shrink-0 items-center gap-2">
            <div className="header-profile-switcher">
              <ProfileSwitcher />
            </div>
            <ThemeToggle />
          </div>
        </header>
        <Sheet
          open={mobileNavOpen}
          onClose={() => setMobileNavOpen(false)}
          title="Navigate"
          description={activeProfile.data?.name ?? "Trip profile"}
        >
          <nav aria-label="Primary navigation" className="flex flex-col gap-1">
            <NavigationLinks
              pathname={pathname}
              pendingReview={pendingReview}
              mobile
              onNavigate={() => setMobileNavOpen(false)}
            />
          </nav>
        </Sheet>
        <main className="min-h-0 flex-1 overflow-auto bg-background p-4 md:p-6 lg:px-8 lg:py-7">
          <div key={pathname} className="route-content min-h-full">
            {children}
          </div>
        </main>
      </div>
      {!hideQuickAdd && (
        <Button
          onClick={quickAdd.open}
          size="icon"
          className="fixed bottom-6 right-6 z-40 size-12 rounded-full shadow-popover"
          aria-label="Add a transaction (Cmd+K)"
        >
          <Plus className="size-5" />
        </Button>
      )}
    </div>
  );
}
