import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

type User = ReturnType<typeof userEvent.setup>;

export async function chooseOption(
  user: User,
  trigger: HTMLElement,
  optionName: string,
) {
  await user.click(trigger);
  await user.click(await screen.findByRole("option", { name: optionName }));
}
