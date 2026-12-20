import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("@/features/profiles/profile-form", () => ({
  ProfileForm: () => null,
}));
vi.mock("@/features/categories/category-editor", () => ({
  CategoryEditor: () => null,
}));
vi.mock("@/features/report/report-export", () => ({
  ReportExport: () => null,
}));

import { SettingsPage } from "@/pages/settings-page";

describe("SettingsPage", () => {
  beforeEach(() => {
    window.history.replaceState(null, "", "/settings");
  });

  it("shows one settings panel and switches panels through hash links", async () => {
    const user = userEvent.setup();
    const { container } = render(<SettingsPage />);
    const profilePanel = container.querySelector("#profile-settings");
    const categoryPanel = container.querySelector("#category-settings");
    const reportPanel = container.querySelector("#report-settings");

    expect(profilePanel).not.toHaveAttribute("hidden");
    expect(categoryPanel).toHaveAttribute("hidden");
    expect(reportPanel).toHaveAttribute("hidden");

    await user.click(screen.getByRole("link", { name: "Categories & rules" }));

    await waitFor(() => {
      expect(window.location.hash).toBe("#category-settings");
      expect(categoryPanel).not.toHaveAttribute("hidden");
    });
    expect(profilePanel).toHaveAttribute("hidden");
    expect(reportPanel).toHaveAttribute("hidden");
    expect(
      screen.getByRole("link", { name: "Categories & rules" }),
    ).toHaveAttribute("aria-current", "page");
  });

  it("opens the section named by a direct hash link", () => {
    window.history.replaceState(null, "", "/settings#report-settings");
    const { container } = render(<SettingsPage />);

    expect(container.querySelector("#report-settings")).not.toHaveAttribute(
      "hidden",
    );
    expect(container.querySelector("#profile-settings")).toHaveAttribute(
      "hidden",
    );
    expect(
      screen.getByRole("link", { name: "Reports" }),
    ).toHaveAttribute("aria-current", "page");
  });
});
