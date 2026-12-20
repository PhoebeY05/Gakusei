import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "@/api/client";
import { TripDialog } from "@/features/trips/trip-dialog";
import { chooseOption } from "@/test/select";

vi.mock("@/api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/api/client")>();
  return {
    ...actual,
    api: { createTrip: vi.fn(), updateLocation: vi.fn() },
  };
});

const mockedApi = vi.mocked(api, true);

function renderDialog() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <TripDialog open onClose={vi.fn()} />
    </QueryClientProvider>,
  );
}

describe("TripDialog", () => {
  beforeEach(() => vi.clearAllMocks());

  it("defaults the timezone from the chosen country", async () => {
    const user = userEvent.setup();
    renderDialog();
    await chooseOption(
      user,
      screen.getByLabelText("Country"),
      "Portugal (PT)",
    );
    expect(screen.getByLabelText("Timezone")).toHaveTextContent("Europe/Lisbon");
  });

  it("keeps a manually chosen timezone when the country changes", async () => {
    const user = userEvent.setup();
    renderDialog();
    await chooseOption(user, screen.getByLabelText("Timezone"), "UTC");
    await chooseOption(
      user,
      screen.getByLabelText("Country"),
      "Spain (ES)",
    );
    expect(screen.getByLabelText("Timezone")).toHaveTextContent("UTC");
  });

  it("requires a name and start before submitting", async () => {
    const user = userEvent.setup();
    renderDialog();
    await user.click(screen.getByRole("button", { name: /add trip/i }));
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(mockedApi.createTrip).not.toHaveBeenCalled();
  });

  it("submits a trip with the chosen fields", async () => {
    mockedApi.createTrip.mockResolvedValue({ id: 1 } as never);
    const user = userEvent.setup();
    renderDialog();
    await user.type(screen.getByLabelText("Name"), "Paris weekend");
    await chooseOption(
      user,
      screen.getByLabelText("Country"),
      "France (FR)",
    );
    await user.type(
      screen.getByLabelText("Start"),
      "2027-02-14",
    );
    fireEvent.change(screen.getByLabelText("Start time"), { target: { value: "10:00" } });
    await user.type(screen.getByLabelText("End"), "2027-02-16");
    fireEvent.change(screen.getByLabelText("End time"), { target: { value: "20:00" } });
    await user.click(screen.getByRole("button", { name: /add trip/i }));

    await waitFor(() =>
      expect(mockedApi.createTrip).toHaveBeenCalledTimes(1),
    );
    const body = mockedApi.createTrip.mock.calls[0][0];
    expect(body).toMatchObject({ name: "Paris weekend", country: "FR" });
    expect(body.start_utc).toBe(new Date("2027-02-14T10:00").toISOString());
    expect(body.end_utc).toBe(new Date("2027-02-16T20:00").toISOString());
  });
});
