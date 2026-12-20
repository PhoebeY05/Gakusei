import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";

import { DatePicker } from "./date-picker";
import { Sheet } from "./sheet";

function Field({ required = false }: { required?: boolean }) {
  const [value, setValue] = useState("2028-02-28");
  return <><label htmlFor="test-date">Start date</label><DatePicker id="test-date" required={required} value={value} onValueChange={setValue} min="2028-02-20" max="2028-03-05" /></>;
}

describe("DatePicker", () => {
  it("selects leap day, respects bounds, restores focus, and accepts typed dates", async () => {
    const user = userEvent.setup();
    render(<Field />);
    await user.click(screen.getByRole("button", { name: "Open calendar" }));
    const calendar = screen.getByRole("dialog", { name: "Choose date" });
    expect(within(calendar).getByRole("button", { name: /February 19th, 2028/ })).toBeDisabled();
    await user.click(within(calendar).getByRole("button", { name: /February 29th, 2028/ }));
    expect(screen.getByLabelText("Start date")).toHaveValue("2028-02-29");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.getByLabelText("Start date")).toHaveFocus();
    fireEvent.change(screen.getByLabelText("Start date"), { target: { value: "2028-03-01" } });
    expect(screen.getByLabelText("Start date")).toHaveValue("2028-03-01");
  });

  it("opens with the keyboard and Escape closes only the calendar inside a sheet", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    render(<Sheet open onClose={onClose} title="Create profile"><Field /></Sheet>);
    screen.getByLabelText("Start date").focus();
    await user.keyboard("{Alt>}{ArrowDown}{/Alt}");
    expect(screen.getByRole("dialog", { name: "Choose date" })).toBeInTheDocument();
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog", { name: "Choose date" })).not.toBeInTheDocument();
    expect(onClose).not.toHaveBeenCalled();
    expect(screen.getByLabelText("Start date")).toHaveFocus();
  });

  it("keeps a required date selected and does not offer Clear", async () => {
    const user = userEvent.setup();
    render(<Field required />);
    await user.click(screen.getByRole("button", { name: "Open calendar" }));
    expect(screen.queryByRole("button", { name: "Clear" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /February 28th, 2028/ }));
    expect(screen.getByLabelText("Start date")).toHaveValue("2028-02-28");
  });
});
