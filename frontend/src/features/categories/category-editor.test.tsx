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

    await user.clear(screen.getByRole("textbox", { name: "Food name" }));
    await user.type(screen.getByRole("textbox", { name: "Food name" }), "Groceries");
    await user.selectOptions(screen.getByLabelText("Color for Food"), "cat-social");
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

    await user.type(screen.getByLabelText("New category name"), "Books");
    await user.click(screen.getByRole("button", { name: "Add category" }));
    await waitFor(() =>
      expect(mocks.createCategory).toHaveBeenCalledWith(
        expect.objectContaining({ name: "Books", group: "spending" }),
      ),
    );

    await user.type(screen.getByLabelText("Merchant pattern"), "corner shop");
    await user.selectOptions(screen.getByLabelText("New rule match type"), "exact");
    await user.selectOptions(screen.getByLabelText("New rule category"), "2");
    await user.click(screen.getByRole("button", { name: "Add rule" }));
    await waitFor(() =>
      expect(mocks.createRule).toHaveBeenCalledWith(
        expect.objectContaining({
          pattern: "corner shop",
          match_type: "exact",
          category_id: 2,
        }),
      ),
    );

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

  it("does not offer deletion for system or Emergency categories", () => {
    mocks.categories.mockReturnValue({
      data: CATEGORIES.filter((category) => category.id > 2),
      isLoading: false,
    });
    render(<CategoryEditor />);

    expect(screen.getAllByText("Protected")).toHaveLength(2);
    expect(
      screen.queryByRole("button", { name: "Delete category" }),
    ).not.toBeInTheDocument();
  });
});
