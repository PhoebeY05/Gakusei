import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { chooseOption } from "@/test/select";

const mocks = vi.hoisted(() => ({
  activate: vi.fn(),
  profiles: vi.fn(),
  activeProfile: vi.fn(),
}));

vi.mock("@/api/hooks", () => ({
  useActivateProfile: () => ({ mutate: mocks.activate, isPending: false }),
  useActiveProfile: mocks.activeProfile,
  useProfiles: mocks.profiles,
}));

import { ProfileSwitcher } from "@/features/profiles/profile-switcher";

describe("ProfileSwitcher", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.profiles.mockReturnValue({
      data: [
        { id: 1, name: "Dublin 2027" },
        { id: 2, name: "Lisbon 2028" },
      ],
      isError: false,
    });
    mocks.activeProfile.mockReturnValue({
      data: { id: 1, name: "Dublin 2027" },
      isError: false,
    });
  });

  it("activates the selected profile", async () => {
    const user = userEvent.setup();
    render(<ProfileSwitcher />);
    await chooseOption(
      user,
      screen.getByLabelText("Active trip profile"),
      "Lisbon 2028",
    );
    expect(mocks.activate).toHaveBeenCalledWith(2);
  });
});
