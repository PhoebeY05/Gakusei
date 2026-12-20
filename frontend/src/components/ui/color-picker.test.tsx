import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { expect, it } from "vitest";
import { ColorPicker } from "./color-picker";

function Picker() {
  const [value, setValue] = useState("#5271d5");
  return <ColorPicker id="color" value={value} onChange={setValue} />;
}

it("syncs presets, custom selection and hex entry", async () => {
  const user = userEvent.setup();
  render(<Picker />);
  await user.click(screen.getByRole("button", { name: "Custom color" }));
  await user.click(screen.getByRole("button", { name: "Pink" }));
  expect(screen.getByLabelText("Hex color")).toHaveValue("C65D94");
  expect(screen.getByLabelText("Custom color")).toHaveTextContent("#c65d94");
  fireEvent.change(screen.getByLabelText("Hex color"), { target: { value: "#abcdef" } });
  expect(screen.getByLabelText("Custom color")).toHaveTextContent("#abcdef");
  expect(screen.getByRole("button", { name: "Pink" })).toHaveAttribute("aria-pressed", "false");
  await user.click(screen.getByRole("button", { name: "Done" }));
  expect(screen.queryByRole("region", { name: "Custom color picker" })).not.toBeInTheDocument();
});

it("keeps the last valid color while incomplete hex entry is corrected", async () => {
  render(<Picker />);
  await userEvent.click(screen.getByRole("button", { name: "Custom color" }));
  fireEvent.change(screen.getByLabelText("Hex color"), { target: { value: "zz" } });
  expect(screen.getByLabelText("Hex color")).toBeInvalid();
  expect(screen.getByLabelText("Custom color")).toHaveTextContent("#5271d5");
  await userEvent.click(screen.getByRole("button", { name: "Blue" }));
  expect(screen.getByLabelText("Hex color")).toBeValid();
});
