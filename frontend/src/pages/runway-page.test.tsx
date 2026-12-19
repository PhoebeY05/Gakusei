import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  mutate: vi.fn(),
  useLocations: vi.fn(),
  useRunway: vi.fn(),
}));

vi.mock("@/api/hooks", () => ({
  useLocations: mocks.useLocations,
  useRunway: mocks.useRunway,
}));

import { RunwayPage } from "@/pages/runway-page";

describe("RunwayPage target date", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.useRunway.mockReturnValue({ mutate: mocks.mutate, isPending: false });
    mocks.useLocations.mockReturnValue({
      data: [
        {
          id: 1,
          is_base: true,
          end_utc: "2027-06-01T00:00:00Z",
        },
        {
          id: 2,
          is_base: false,
          end_utc: "2027-06-18T22:00:00Z",
        },
      ],
    });
  });

  it("defaults to the latest non-base trip end and uses a selected date", () => {
    render(<RunwayPage />);
    const targetDate = screen.getByLabelText("Target date");

    expect(targetDate).toHaveValue("2027-06-18");
    expect(mocks.mutate).toHaveBeenCalledWith(
      expect.objectContaining({ end_date: "2027-06-18" }),
    );

    fireEvent.change(targetDate, { target: { value: "2027-07-01" } });
    expect(mocks.mutate).toHaveBeenCalledWith(
      expect.objectContaining({ end_date: "2027-07-01" }),
    );
  });
});
