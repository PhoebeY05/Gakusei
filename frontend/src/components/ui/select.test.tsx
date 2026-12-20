import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { Select } from "@/components/ui/select";

describe("Select", () => {
  it("shows the selected option and reports the chosen value", async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();

    render(
      <Select
        aria-label="Month"
        options={[
          { value: "", label: "This month" },
          { value: "2027-01", label: "January 2027" },
        ]}
        value=""
        onChange={onChange}
      />,
    );

    const trigger = screen.getByRole("combobox", { name: "Month" });
    expect(trigger).toHaveTextContent("This month");
    await user.click(trigger);
    await user.click(await screen.findByRole("option", { name: "January 2027" }));

    expect(onChange).toHaveBeenCalledWith({
      target: { value: "2027-01" },
    });
  });

  it("preserves empty-string options as selectable values", async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();

    render(
      <Select
        aria-label="Category"
        options={[
          { value: "", label: "Uncategorised" },
          { value: "1", label: "Food" },
        ]}
        value="1"
        onChange={onChange}
      />,
    );

    await user.click(screen.getByRole("combobox", { name: "Category" }));
    await user.click(await screen.findByRole("option", { name: "Uncategorised" }));

    expect(onChange).toHaveBeenCalledWith({ target: { value: "" } });
  });

  it("supports keyboard selection", async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();

    render(
      <Select
        aria-label="Currency"
        options={[
          { value: "EUR", label: "EUR" },
          { value: "SGD", label: "SGD" },
        ]}
        value="EUR"
        onChange={onChange}
      />,
    );

    screen.getByRole("combobox", { name: "Currency" }).focus();
    await user.keyboard("{ARROWDOWN}{END}{ENTER}");

    expect(onChange).toHaveBeenCalledWith({ target: { value: "SGD" } });
  });
});
