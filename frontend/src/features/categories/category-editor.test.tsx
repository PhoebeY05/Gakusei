import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  categories: vi.fn(),
  rules: vi.fn(),
  createCategory: vi.fn(),
  updateCategory: vi.fn(),
  deleteCategory: vi.fn(),
  createRule: vi.fn(),
  updateRule: vi.fn(),
  deleteRule: vi.fn(),
}));

vi.mock("@/api/hooks", () => ({
  useCategories: mocks.categories,
  useCategoryRules: mocks.rules,
  useCreateCategory: () => ({ mutateAsync: mocks.createCategory, isPending: false }),
  useUpdateCategory: () => ({ mutateAsync: mocks.updateCategory, isPending: false }),
  useDeleteCategory: () => ({ mutateAsync: mocks.deleteCategory, isPending: false }),
  useCreateCategoryRule: () => ({ mutateAsync: mocks.createRule, isPending: false }),
  useUpdateCategoryRule: () => ({ mutateAsync: mocks.updateRule, isPending: false }),
  useDeleteCategoryRule: () => ({ mutateAsync: mocks.deleteRule, isPending: false }),
}));

import { CategoryEditor } from "@/features/categories/category-editor";
import { chooseOption } from "@/test/select";

const CATEGORIES = [
  {
    id: 1,
    name: "Food",
    slug: "food",
    group: "spending",
    color_token: "cat-food",
    sort_order: 10,
    is_system: false,
    is_archived: false,
  },
  {
    id: 2,
    name: "Transport",
    slug: "transport",
    group: "spending",
    color_token: "cat-transport",
    sort_order: 20,
    is_system: false,
    is_archived: false,
  },
  {
    id: 3,
    name: "Income",
    slug: "income",
    group: "income",
    color_token: "cat-income",
    sort_order: 70,
    is_system: true,
    is_archived: false,
  },
  {
    id: 4,
    name: "Emergency fund",
    slug: "emergency",
    group: "savings",
    color_token: "cat-emergency",
    sort_order: 60,
    is_system: false,
    is_archived: false,
  },
];
const RULES = [
  {
    id: 10,
    pattern: "tesco",
    match_type: "contains",
    category_id: 1,
    priority: 100,
    is_user: false,
    enabled: true,
  },
];

describe("CategoryEditor", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.categories.mockReturnValue({ data: CATEGORIES, isLoading: false });
    mocks.rules.mockReturnValue({ data: RULES, isLoading: false });
    for (const mutation of [
      mocks.createCategory,
      mocks.updateCategory,
      mocks.deleteCategory,
      mocks.createRule,
      mocks.updateRule,
      mocks.deleteRule,
    ]) {
      mutation.mockResolvedValue({});
    }
  });

  it("adds and edits categories, reorders them, and manages rules", async () => {
    const user = userEvent.setup();
    render(<CategoryEditor />);

    expect(screen.getByLabelText("New category names")).not.toBeVisible();
    await user.click(screen.getByText("Categories"));
    await user.click(screen.getByRole("button", { name: "Edit Food" }));
    expect(screen.queryByRole("textbox", { name: "Transport name" })).not.toBeInTheDocument();
    await user.clear(screen.getByRole("textbox", { name: "Food name" }));
    await user.type(screen.getByRole("textbox", { name: "Food name" }), "Groceries");
    await chooseOption(
      user,
      screen.getByLabelText("Color for Food"),
      "social",
    );
    await user.click(screen.getByRole("button", { name: "Save Food" }));
    await waitFor(() =>
      expect(mocks.updateCategory).toHaveBeenCalledWith({
        id: 1,
        body: { name: "Groceries", color_token: "cat-social" },
      }),
    );

    await user.click(screen.getByRole("button", { name: "Move Transport up" }));
    await waitFor(() =>
      expect(mocks.updateCategory).toHaveBeenCalledWith({
        id: 2,
        body: { sort_order: 10 },
      }),
    );

    await user.type(
      screen.getByLabelText("New category names"),
      "Books\nHealth",
    );
    await user.click(screen.getByRole("button", { name: "Add categories" }));
    await waitFor(() => expect(mocks.createCategory).toHaveBeenCalledTimes(2));
    expect(mocks.createCategory).toHaveBeenNthCalledWith(
      1,
      expect.objectContaining({ name: "Books", group: "spending" }),
    );
    expect(mocks.createCategory).toHaveBeenNthCalledWith(
      2,
      expect.objectContaining({ name: "Health", group: "spending" }),
    );

    await user.click(screen.getByText("Merchant rules"));
    await user.type(
      screen.getByLabelText("Merchant patterns"),
      "corner shop\nbookstore",
    );
    await chooseOption(
      user,
      screen.getByLabelText("Match type"),
      "Exact match",
    );
    await chooseOption(
      user,
      screen.getByLabelText("Category"),
      "Transport",
    );
    await user.click(screen.getByRole("button", { name: "Add rules" }));
    await waitFor(() => expect(mocks.createRule).toHaveBeenCalledTimes(2));
    expect(mocks.createRule).toHaveBeenNthCalledWith(
      1,
      expect.objectContaining({
        pattern: "corner shop",
        match_type: "exact",
        category_id: 2,
      }),
    );
    expect(mocks.createRule).toHaveBeenNthCalledWith(
      2,
      expect.objectContaining({
        pattern: "bookstore",
        match_type: "exact",
        category_id: 2,
      }),
    );

    await user.click(screen.getByRole("button", { name: "Edit rule tesco" }));
    fireEvent.change(screen.getByLabelText("Pattern"), {
      target: { value: "tesco express" },
    });
    await user.click(screen.getByRole("button", { name: "Save rule" }));
    await waitFor(() =>
      expect(mocks.updateRule).toHaveBeenCalledWith(
        expect.objectContaining({
          id: 10,
          body: expect.objectContaining({ pattern: "tesco express" }),
        }),
      ),
    );
    await user.click(screen.getByRole("button", { name: "Delete rule" }));
    await waitFor(() => expect(mocks.deleteRule).toHaveBeenCalledWith(10));
  });

  it("keeps only unprocessed category names when batch creation fails", async () => {
    mocks.createCategory
      .mockResolvedValueOnce({})
      .mockRejectedValueOnce(new Error("Category already exists"));
    const user = userEvent.setup();
    render(<CategoryEditor />);

    await user.click(screen.getByText("Categories"));
    await user.type(
      screen.getByLabelText("New category names"),
      "Books\nHealth\nTravel",
    );
    await user.click(screen.getByRole("button", { name: "Add categories" }));

    await waitFor(() => expect(mocks.createCategory).toHaveBeenCalledTimes(2));
    expect(mocks.createCategory).toHaveBeenNthCalledWith(
      1,
      expect.objectContaining({ name: "Books" }),
    );
    expect(mocks.createCategory).toHaveBeenNthCalledWith(
      2,
      expect.objectContaining({ name: "Health" }),
    );
    expect(screen.getByLabelText("New category names")).toHaveValue(
      "Health\nTravel",
    );
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Added 1 of 3 categories",
    );
  });

  it("does not offer deletion for system or Emergency categories", async () => {
    mocks.categories.mockReturnValue({
      data: CATEGORIES.filter((category) => category.id > 2),
      isLoading: false,
    });
    const user = userEvent.setup();
    render(<CategoryEditor />);
    await user.click(screen.getByText("Categories"));

    expect(screen.getAllByText("Protected")).toHaveLength(2);
    expect(
      screen.queryByRole("button", { name: "Delete category" }),
    ).not.toBeInTheDocument();
  });
});
