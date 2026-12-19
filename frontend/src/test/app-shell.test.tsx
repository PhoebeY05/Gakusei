import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
    createMemoryHistory,
    createRootRoute,
    createRoute,
    createRouter,
    Outlet,
    RouterProvider,
} from "@tanstack/react-router";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { AppShell } from "@/components/layout/app-shell";
import { ThemeProvider } from "@/lib/theme";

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

function renderShell() {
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
  const router = createRouter({
    routeTree: rootRoute.addChildren([indexRoute]),
    history: createMemoryHistory({ initialEntries: ["/"] }),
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
});
