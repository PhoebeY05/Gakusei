import {
  createMemoryHistory,
  createRootRoute,
  createRoute,
  createRouter,
  Outlet,
  RouterProvider,
} from "@tanstack/react-router";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { AppShell } from "@/components/layout/app-shell";
import { ThemeProvider } from "@/lib/theme";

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
  return render(
    <ThemeProvider>
      <RouterProvider router={router} />
    </ThemeProvider>,
  );
}

describe("AppShell", () => {
  it("renders the brand and primary navigation", async () => {
    renderShell();
    expect(await screen.findAllByText("Budget Tracker")).not.toHaveLength(0);
    expect(screen.getByRole("link", { name: /transactions/i })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /trips/i })).toBeInTheDocument();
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
