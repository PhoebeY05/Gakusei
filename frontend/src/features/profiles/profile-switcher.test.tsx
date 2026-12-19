import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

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

  it("activates the selected profile", () => {
    render(<ProfileSwitcher />);
    fireEvent.change(screen.getByLabelText("Active trip profile"), {
      target: { value: "2" },
    });
    expect(mocks.activate).toHaveBeenCalledWith(2);
  });
});
