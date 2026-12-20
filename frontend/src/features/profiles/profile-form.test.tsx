import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  createProfile: vi.fn(),
  updateProfile: vi.fn(),
  activeProfile: vi.fn(),
}));

vi.mock("@/api/hooks", () => ({
  useActiveProfile: mocks.activeProfile,
  useCreateProfile: () => ({ mutateAsync: mocks.createProfile, isPending: false }),
  useUpdateProfile: () => ({ mutateAsync: mocks.updateProfile, isPending: false }),
}));

import { ProfileForm } from "@/features/profiles/profile-form";
import { chooseOption } from "@/test/select";

const ACTIVE_PROFILE = {
  id: 1,
  name: "Dublin 2027",
  inbox_dir: "/statements",
  home_country: "IE",
  home_timezone: "Europe/Dublin",
  primary_currency: "EUR",
  secondary_currency: "SGD",
  is_active: true,
};

describe("ProfileForm", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.activeProfile.mockReturnValue({
      data: ACTIVE_PROFILE,
      isLoading: false,
      isError: false,
    });
    mocks.createProfile.mockResolvedValue({ id: 2 });
    mocks.updateProfile.mockResolvedValue(ACTIVE_PROFILE);
  });

  it("saves editable settings on the active profile", async () => {
    const user = userEvent.setup();
    render(<ProfileForm />);

    await chooseOption(
      user,
      screen.getByLabelText("Home country"),
      "Portugal (PT)",
    );
    await user.click(screen.getByRole("button", { name: "Save profile settings" }));

    await waitFor(() => expect(mocks.updateProfile).toHaveBeenCalledTimes(1));
    expect(mocks.updateProfile).toHaveBeenCalledWith({
      id: 1,
      body: expect.objectContaining({ home_country: "PT" }),
    });
  });

  it("creates a profile with dropdown-first settings", async () => {
    const user = userEvent.setup();
    render(<ProfileForm />);

    await user.click(screen.getByRole("button", { name: "Create profile" }));
    fireEvent.change(screen.getAllByLabelText("Profile name")[1], {
      target: { value: "Lisbon 2028" },
    });
    await chooseOption(
      user,
      screen.getAllByLabelText("Home country")[1],
      "Portugal (PT)",
    );
    await user.click(screen.getByRole("button", { name: "Add profile" }));

    await waitFor(() => expect(mocks.createProfile).toHaveBeenCalledTimes(1));
    expect(mocks.createProfile).toHaveBeenCalledWith(
      expect.objectContaining({
        name: "Lisbon 2028",
        home_country: "PT",
        inbox_dir: "/statements",
      }),
    );
  });

  it("saves trip dates and rejects an incomplete range", async () => {
    const user = userEvent.setup();
    render(<ProfileForm />);
    fireEvent.change(screen.getByLabelText("Start date"), { target: { value: "2027-01-12" } });
    await user.click(screen.getByRole("button", { name: "Save profile settings" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Choose both a start and end date");
    expect(mocks.updateProfile).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText("End date"), { target: { value: "2027-05-31" } });
    await user.click(screen.getByRole("button", { name: "Save profile settings" }));
    await waitFor(() => expect(mocks.updateProfile).toHaveBeenCalledWith({
      id: 1,
      body: expect.objectContaining({ start_date: "2027-01-12", end_date: "2027-05-31" }),
    }));
  });

  it("starts a new profile with blank dates instead of copying the active trip's range", async () => {
    mocks.activeProfile.mockReturnValue({ data: { ...ACTIVE_PROFILE, start_date: "2027-01-12", end_date: "2027-05-31" } });
    const user = userEvent.setup();
    render(<ProfileForm />);
    await user.click(screen.getByRole("button", { name: "Create profile" }));
    expect(screen.getAllByLabelText("Start date")[0]).toHaveValue("2027-01-12");
    expect(screen.getAllByLabelText("Start date")[1]).toHaveValue("");
    expect(screen.getAllByLabelText("End date")[1]).toHaveValue("");
  });
});
