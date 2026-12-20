import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeAll, expect, it, vi } from "vitest";
import { Modal } from "./modal";
import { Select } from "./select";
import { DatePicker } from "./date-picker";

beforeAll(() => {
  HTMLDialogElement.prototype.showModal = function () { this.setAttribute("open", ""); };
  HTMLDialogElement.prototype.close = function () { this.removeAttribute("open"); };
});
it("keeps dropdown options inside the native modal and allows selection", async () => {
  const user = userEvent.setup();
  const change = vi.fn();
  render(<Modal open title="Edit transaction" onClose={vi.fn()}><Select aria-label="Country" value="IE" onChange={change} options={[{value: "IE", label: "Ireland"}, {value: "SG", label: "Singapore"}]} /></Modal>);
  await user.click(screen.getByRole("combobox", { name: "Country" }));
  const option = await screen.findByRole("option", { name: "Singapore" });
  expect(option.closest("dialog")).not.toBeNull();
  await user.click(option);
  expect(change).toHaveBeenCalledWith({ target: { value: "SG" } });
});
it("keeps the calendar inside the native modal", async () => {
  const user = userEvent.setup();
  render(<Modal open title="Edit transaction" onClose={vi.fn()}><DatePicker aria-label="Date" value="2026-12-07" onValueChange={vi.fn()} /></Modal>);
  await user.click(screen.getByRole("button", { name: /calendar/i }));
  expect((await screen.findByRole("grid")).closest("dialog")).not.toBeNull();
});
