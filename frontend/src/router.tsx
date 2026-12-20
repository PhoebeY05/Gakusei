import {
    createRootRoute,
    createRoute,
    createRouter,
    Outlet,
} from "@tanstack/react-router";

import type { ReactNode } from "react";

import { TransactionNavigation } from "@/components/layout/transaction-navigation";
import { AppShell } from "@/components/layout/app-shell";
import { PlaceholderPage } from "@/components/placeholder-page";
import { DashboardPage } from "@/pages/dashboard-page";
import { BudgetsPage } from "@/pages/budgets-page";
import { GoalsPage } from "@/pages/goals-page";
import { RecurringPage } from "@/pages/recurring-page";
import { ReviewPage } from "@/pages/review-page";
import { RunwayPage } from "@/pages/runway-page";
import { SettingsPage } from "@/pages/settings-page";
import { TransactionsPage } from "@/pages/transactions-page";
import { TripsPage } from "@/pages/trips-page";

// Real page components replace placeholders as tasks land.
const REAL_PAGES: Record<string, () => ReactNode> = {
  "/": () => <DashboardPage />,
  "/transactions": () => <TransactionsPage />,
  "/review": () => <ReviewPage />,
  "/trips": () => <TripsPage />,
  "/trip-planner": () => <TripsPage initialView="planner" />,
  "/recurring": () => <RecurringPage />,
  "/runway": () => <RunwayPage />,
  "/budgets": () => <BudgetsPage />,
  "/goals": () => <GoalsPage />,
  "/settings": () => <SettingsPage />,
};

const rootRoute = createRootRoute({
  component: () => (
    <AppShell>
      <Outlet />
    </AppShell>
  ),
});

type PageDef = {
  path: string;
  title: string;
  description: string;
  plannedFor: string;
};

// Placeholder route definitions. Real components are swapped in per task.
const PAGES: PageDef[] = [
  { path: "/budgets", title: "Budgets", description: "Plan next month’s category budgets.", plannedFor: "" },
  {
    path: "/",
    title: "Dashboard",
    description: "Your spending, budgets and runway at a glance.",
    plannedFor: "Task 12",
  },
  {
    path: "/transactions",
    title: "Transactions",
    description: "Every expense, income and transfer across all accounts.",
    plannedFor: "Task 2",
  },
  {
    path: "/review",
    title: "Review",
    description: "Confirm the transactions the importer was unsure about.",
    plannedFor: "Task 6",
  },
  {
    path: "/trips",
    title: "Trips",
    description: "Weekend and short trips that override your Dublin base.",
    plannedFor: "Task 4",
  },
  {
    path: "/trip-planner",
    title: "Plan a trip",
    description: "Plan a trip from the Trips page.",
    plannedFor: "Task 14",
  },
  {
    path: "/recurring",
    title: "Recurring",
    description: "Rent and other repeating costs, matched to real payments.",
    plannedFor: "Task 11",
  },
  {
    path: "/runway",
    title: "Runway",
    description: "Will your money last until May, and how much to transfer.",
    plannedFor: "Task 13",
  },
  {
    path: "/goals",
    title: "Goals",
    description: "Your emergency fund and other savings goals.",
    plannedFor: "Task 12",
  },
  {
    path: "/settings",
    title: "Settings",
    description: "Accounts, watched folder, categories and preferences.",
    plannedFor: "Task 7",
  },
];

const routes = PAGES.map((page) => {
  const real = REAL_PAGES[page.path];
  return createRoute({
    getParentRoute: () => rootRoute,
    path: page.path,
    component: real
      ? () => <> {["/transactions", "/review", "/recurring"].includes(page.path) && <TransactionNavigation />} {real()}</>
      : () => (
          <PlaceholderPage
            title={page.title}
            description={page.description}
            plannedFor={page.plannedFor}
          />
        ),
  });
});

const routeTree = rootRoute.addChildren(routes);

export const router = createRouter({ routeTree });

declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router;
  }
}
