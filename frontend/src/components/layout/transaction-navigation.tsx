import { Link, useRouterState } from "@tanstack/react-router";

import { useReviewCount } from "@/api/hooks";
import { cn } from "@/lib/utils";

export function TransactionNavigation() {
  const pathname = useRouterState({ select: (state) => state.location.pathname });
  const count = useReviewCount().data?.count ?? 0;
  return (
    <nav aria-label="Transaction sections" className="page-container page-container--wide mb-6 flex flex-wrap gap-1 border-b border-border pb-2">
      {[
        { to: "/transactions", label: "All transactions" },
        { to: "/review", label: "Review" },
        { to: "/recurring", label: "Recurring" },
      ].map(({ to, label }) => (
        <Link
          key={to}
          to={to}
          aria-current={pathname === to ? "page" : undefined}
          className={cn(
            "rounded-md px-3 py-2 text-sm font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
            pathname === to ? "bg-accent text-accent-foreground" : "text-muted-foreground hover:bg-muted hover:text-foreground",
          )}
        >
          {label}{to === "/review" && count > 0 && <span className="ml-2 rounded-full bg-muted px-1.5 text-xs tabular-nums">{count}</span>}
        </Link>
      ))}
    </nav>
  );
}
