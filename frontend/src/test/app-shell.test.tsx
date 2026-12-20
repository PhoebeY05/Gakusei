import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
    createMemoryHistory,
    createRootRoute,
    createRoute,
    createRouter,
    Outlet,
    RouterProvider,
} from "@tanstack/react-router";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { AppShell } from "@/components/layout/app-shell";
import { ThemeProvider } from "@/lib/theme";

vi.mock("@/features/transactions/quick-add-provider", () => ({
  useQuickAdd: () => ({ open: vi.fn(), floatingActionHidden: false }),
}));

// The sidebar badge polls the review count; stub it so the shell renders alone.
vi.mock("@/api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/api/client")>();
  return {
    ...actual,
    api: {
      ...actual.api,
      reviewCount: vi.fn().mockResolvedValue({ count: 0 }),
      listProfiles: vi.fn().mockResolvedValue([{ id: 1, name: "Dublin 2027" }]),
      getActiveProfile: vi.fn().mockResolvedValue({ id: 1, name: "Dublin 2027" }),
    },
  };
});

function renderShell(initialPath = "/") {
  const rootRoute = createRootRoute({
    component: () => (
      <AppShell>
        <Outlet />
      </AppShell>
    ),
  });
  const indexRoute = createRoute({
    getParentRoute: () => rootRoute,
    path: "/",
    component: () => <h1>Dashboard</h1>,
  });
  const transactionsRoute = createRoute({
    getParentRoute: () => rootRoute,
    path: "/transactions",
    component: () => <h1>Transactions</h1>,
  });
  const settingsRoute = createRoute({
    getParentRoute: () => rootRoute,
    path: "/settings",
    component: () => <h1>Settings</h1>,
  });
  const runwayRoute = createRoute({
    getParentRoute: () => rootRoute,
    path: "/runway",
    component: () => <h1>Runway</h1>,
  });
  const router = createRouter({
    routeTree: rootRoute.addChildren([
      indexRoute,
      transactionsRoute,
      settingsRoute,
      runwayRoute,
    ]),
    history: createMemoryHistory({ initialEntries: [initialPath] }),
  });
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <ThemeProvider>
        <RouterProvider router={router} />
      </ThemeProvider>
    </QueryClientProvider>,
  );
}

describe("AppShell", () => {
  it("renders the brand and primary navigation", async () => {
    renderShell();
    expect(await screen.findAllByText("Budget Tracker")).not.toHaveLength(0);
    expect(screen.getByRole("link", { name: /transactions/i })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /trips/i })).toBeInTheDocument();
    expect(
      screen.queryByRole("link", { name: /trip planner/i }),
    ).not.toBeInTheDocument();
    expect(await screen.findByText("Dublin 2027")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /imports/i })).not.toBeInTheDocument();
  });

  it("exposes a theme toggle", async () => {
    renderShell();
    expect(
      await screen.findByRole("button", {
        name: /switch to (light|dark) mode/i,
      }),
    ).toBeInTheDocument();
  });

  it("keeps the floating transaction action off Settings", async () => {
    renderShell("/settings");

    expect(await screen.findByRole("heading", { name: "Settings" })).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Add a transaction (Cmd+K)" }),
    ).not.toBeInTheDocument();
  });

  it("keeps the floating transaction action off Runway", async () => {
    renderShell("/runway");

    expect(await screen.findByRole("heading", { name: "Runway" })).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Add a transaction (Cmd+K)" }),
    ).not.toBeInTheDocument();
  });

  it("shows the floating transaction action on Transactions", async () => {
    renderShell("/transactions");

    expect(await screen.findByRole("heading", { name: "Transactions" })).toBeInTheDocument();
    expect(
      await screen.findByRole("button", { name: "Add a transaction (Cmd+K)" }),
    ).toBeInTheDocument();
  });

  it("hides the floating transaction action on the Dashboard", async () => {
    renderShell();

    expect(await screen.findByRole("heading", { name: "Dashboard" })).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Add a transaction (Cmd+K)" }),
    ).not.toBeInTheDocument();
  });

  it("opens and closes the mobile navigation sheet", async () => {
    const user = userEvent.setup();
    renderShell();

    await user.click(await screen.findByRole("button", { name: "Open navigation" }));

    const navigation = screen.getByRole("dialog", { name: "Navigate" });
    expect(
      within(navigation).getByRole("link", { name: /transactions/i }),
    ).toBeInTheDocument();
    await user.click(within(navigation).getByRole("button", { name: "Close" }));
    expect(screen.queryByRole("dialog", { name: "Navigate" })).not.toBeInTheDocument();
  });
});
