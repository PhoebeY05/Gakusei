import { Modal } from "@/components/ui/modal";
import { ColorPicker } from "@/components/ui/color-picker";
import { categoryColor } from "@/lib/category-color";
import "./category-editor.css";
import { ChevronDown, ChevronUp, Pencil, Trash2, LockKeyhole, Plus } from "lucide-react";
import { useState, type FormEvent } from "react";

import type { Category, CategoryRule } from "@/api/client";
import {
  useCategories,
  useCategoryRules,
  useCreateCategory,
  useCreateCategoryRule,
  useDeleteCategory,
  useDeleteCategoryRule,
  useUpdateCategory,
  useUpdateCategoryRule,
} from "@/api/hooks";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, type SelectOption } from "@/components/ui/select";

const CATEGORY_COLORS = [
  "cat-accommodation",
  "cat-academic",
  "cat-food",
  "cat-transport",
  "cat-social",
  "cat-emergency",
  "cat-income",
  "cat-transfer",
  "cat-uncategorised",
];
const colorOptions: SelectOption[] = CATEGORY_COLORS.map((value) => ({
  value,
  label: value.replace("cat-", "").replaceAll("-", " "),
}));
const matchTypeOptions: SelectOption[] = [
  { value: "contains", label: "Contains" },
  { value: "exact", label: "Exact match" },
  { value: "regex", label: "Regular expression" },
];
const multilineInputClass =
  "ui-control min-h-24 w-full resize-y rounded-md border border-input bg-card px-3 py-2 text-base text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background md:text-sm";

type CategoryDraft = { name: string; color_token: string };
type RuleDraft = {
  pattern: string;
  category_id: string;
  match_type: string;
  enabled: boolean;
};

function isProtected(category: Category) {
  return category.is_system || category.slug === "emergency";
}

function errorMessage(reason: unknown, fallback: string) {
  return reason instanceof Error ? reason.message : fallback;
}

function inputLines(value: string) {
  return value
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean);
}

export function CategoryEditor() {
  const categories = useCategories();
  const rules = useCategoryRules();
  const createCategory = useCreateCategory();
  const updateCategory = useUpdateCategory();
  const deleteCategory = useDeleteCategory();
  const createRule = useCreateCategoryRule();
  const updateRule = useUpdateCategoryRule();
  const deleteRule = useDeleteCategoryRule();
  const [categoryDrafts, setCategoryDrafts] = useState<
    Record<number, CategoryDraft>
  >({});
  const [ruleDrafts, setRuleDrafts] = useState<Record<number, RuleDraft>>({});
  const [editingCategoryId, setEditingCategoryId] = useState<number | null>(
    null,
  );
  const [editingRuleId, setEditingRuleId] = useState<number | null>(null);
  const [createOpen, setCreateOpen] = useState(false);
  const [newCategoryNames, setNewCategoryNames] = useState("");
  const [newColor, setNewColor] = useState("#5271d5");
  const [newPatterns, setNewPatterns] = useState("");
  const [newRuleCategory, setNewRuleCategory] = useState("");
  const [newRuleMatchType, setNewRuleMatchType] = useState("contains");
  const [error, setError] = useState<string | null>(null);

  const categoryRows = categories.data ?? [];
  const ruleRows = rules.data ?? [];
  const categoryOptions = categoryRows.map((category) => ({
    value: String(category.id),
    label: category.name,
  }));

  function categoryDraft(category: Category): CategoryDraft {
    return (
      categoryDrafts[category.id] ?? {
        name: category.name,
        color_token: category.color_token,
      }
    );
  }

  function ruleDraft(rule: CategoryRule): RuleDraft {
    return (
      ruleDrafts[rule.id] ?? {
        pattern: rule.pattern,
        category_id: String(rule.category_id),
        match_type: rule.match_type,
        enabled: rule.enabled,
      }
    );
  }

  function clearCategoryDraft(id: number) {
    setCategoryDrafts((current) => {
      const next = { ...current };
      delete next[id];
      return next;
    });
  }

  function clearRuleDraft(id: number) {
    setRuleDrafts((current) => {
      const next = { ...current };
      delete next[id];
      return next;
    });
  }

  async function addCategories(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const name = newCategoryNames.trim();
    if (!name) return setError("Enter a category name.");
    setError(null);
    try {
      await createCategory.mutateAsync({
        name, group: "spending", color_token: newColor,
        sort_order: (categoryRows.length + 1) * 10,
      });
      setNewCategoryNames("");
      setCreateOpen(false);
    } catch (reason) {
      setError(errorMessage(reason, "Could not create category"));
    }
  }

  async function saveCategory(category: Category) {
    setError(null);
    try {
      await updateCategory.mutateAsync({
        id: category.id,
        body: categoryDraft(category),
      });
      clearCategoryDraft(category.id);
      setEditingCategoryId(null);
    } catch (reason) {
      setError(errorMessage(reason, "Could not save category"));
    }
  }

  async function moveCategory(category: Category, direction: -1 | 1) {
    const index = categoryRows.findIndex((row) => row.id === category.id);
    const targetIndex = index + direction;
    if (targetIndex < 0 || targetIndex >= categoryRows.length) return;
    const reordered = [...categoryRows];
    [reordered[index], reordered[targetIndex]] = [
      reordered[targetIndex],
      reordered[index],
    ];
    setError(null);
    try {
      await Promise.all(
        reordered.map((row, rowIndex) =>
          updateCategory.mutateAsync({
            id: row.id,
            body: { sort_order: (rowIndex + 1) * 10 },
          }),
        ),
      );
    } catch (reason) {
      setError(errorMessage(reason, "Could not reorder categories"));
    }
  }

  async function removeCategory(category: Category) {
    setError(null);
    try {
      await deleteCategory.mutateAsync(category.id);
    } catch (reason) {
      setError(errorMessage(reason, "Could not delete category"));
    }
  }

  async function addRules(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const patterns = inputLines(newPatterns);
    if (patterns.length === 0) {
      setError("Enter at least one merchant pattern.");
      return;
    }
    if (patterns.some((pattern) => pattern.length > 200)) {
      setError("Merchant patterns must be 200 characters or fewer.");
      return;
    }
    const categoryId = Number(newRuleCategory);
    if (!Number.isInteger(categoryId)) {
      setError("Choose a category for these rules.");
      return;
    }

    setError(null);
    for (let index = 0; index < patterns.length; index += 1) {
      try {
        await createRule.mutateAsync({
          pattern: patterns[index],
          category_id: categoryId,
          match_type: newRuleMatchType as "contains" | "exact" | "regex",
          priority: 200,
          enabled: true,
        });
      } catch (reason) {
        setNewPatterns(patterns.slice(index).join("\n"));
        const message = errorMessage(
          reason,
          `Could not create rule for "${patterns[index]}"`,
        );
        setError(
          index > 0
            ? `Added ${index} of ${patterns.length} rules. Remaining patterns stay in the field. ${message}`
            : message,
        );
        return;
      }
    }
    setNewPatterns("");
  }

  async function saveRule(rule: CategoryRule) {
    const draft = ruleDraft(rule);
    const categoryId = Number(draft.category_id);
    if (!Number.isInteger(categoryId)) {
      setError("Choose a category for this rule.");
      return;
    }
    setError(null);
    try {
      await updateRule.mutateAsync({
        id: rule.id,
        body: {
          pattern: draft.pattern,
          category_id: categoryId,
          match_type: draft.match_type as "contains" | "exact" | "regex",
          enabled: draft.enabled,
        },
      });
      clearRuleDraft(rule.id);
      setEditingRuleId(null);
    } catch (reason) {
      setError(errorMessage(reason, "Could not save rule"));
    }
  }

  async function removeRule(rule: CategoryRule) {
    setError(null);
    try {
      await deleteRule.mutateAsync(rule.id);
    } catch (reason) {
      setError(errorMessage(reason, "Could not delete rule"));
    }
  }

  return (
    <section aria-label="Categories & rules" className="category-editor min-w-0 space-y-6">
      <p className="text-sm text-muted-foreground">
        Shared across all trip profiles.
      </p>

      {error && !createOpen && (
        <p
          role="alert"
          className="rounded-md bg-danger-surface px-3 py-2 text-sm text-danger-foreground"
        >
          {error}
        </p>
      )}
      {categories.isError && (
        <p role="alert" className="text-sm text-danger-foreground">
          {categories.error.message}
        </p>
      )}
      {rules.isError && (
        <p role="alert" className="text-sm text-danger-foreground">
          {rules.error.message}
        </p>
      )}

      <div className="space-y-3">
        <details className="group rounded-lg border border-border bg-card px-4 sm:px-5">
          <summary className="flex min-h-14 cursor-pointer list-none items-center justify-between gap-4 py-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background [&::-webkit-details-marker]:hidden">
            <span className="font-medium">Categories</span>
            <span className="ml-auto text-sm text-muted-foreground">
              {categories.isLoading
                ? "Loading"
                : `${categoryRows.length} ${categoryRows.length === 1 ? "category" : "categories"}`}
            </span>
            <ChevronDown
              aria-hidden="true"
              className="size-4 shrink-0 text-muted-foreground transition-transform duration-150 ease-standard group-open:rotate-180"
            />
          </summary>
          <div className="space-y-5 pb-4 pt-3">
            {categories.isLoading ? (
              <p className="text-sm text-muted-foreground">
                Loading categories…
              </p>
            ) : categoryRows.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                No categories yet.
              </p>
            ) : (
              <div className="space-y-1">
                {categoryRows.map((category, index) => (
                  <CategoryRow
                    key={category.id}
                    category={category}
                    draft={categoryDraft(category)}
                    editing={editingCategoryId === category.id}
                    editDisabled={
                      editingCategoryId !== null &&
                      editingCategoryId !== category.id
                    }
                    saving={updateCategory.isPending}
                    deleting={deleteCategory.isPending}
                    moving={updateCategory.isPending}
                    first={index === 0}
                    last={index === categoryRows.length - 1}
                    onEdit={() => {
                      setError(null);
                      setEditingCategoryId(category.id);
                    }}
                    onCancel={() => {
                      clearCategoryDraft(category.id);
                      setEditingCategoryId(null);
                    }}
                    onChange={(draft) =>
                      setCategoryDrafts((current) => ({
                        ...current,
                        [category.id]: draft,
                      }))
                    }
                    onSave={() => saveCategory(category)}
                    onDelete={() => removeCategory(category)}
                    onMove={(direction) =>
                      moveCategory(category, direction)
                    }
                  />
                ))}
              </div>
            )}

            <Button type="button" variant="outline" onClick={() => { setError(null); setCreateOpen(true); }}>
              <Plus className="size-4" aria-hidden="true" /> Add category
            </Button>
            <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="New category" description="Give your spending a name and a color.">
            <form onSubmit={addCategories} className="space-y-5">
              <div className="space-y-5">
                <div className="space-y-2">
                  <Label htmlFor="new-category-name">Category name</Label>
                  <div className="relative">
                    <span aria-hidden="true" className="pointer-events-none absolute left-4 top-1/2 size-3 -translate-y-1/2 rounded-full" style={{ backgroundColor: newColor }} />
                    <Input autoFocus id="new-category-name" className="h-12 rounded-xl pl-10" value={newCategoryNames} maxLength={80}
                      onChange={(event) => setNewCategoryNames(event.target.value)} placeholder="e.g. Books" required />
                  </div>
                </div>
                <div className="space-y-3">
                  <p className="text-sm font-medium">Category color</p>
                  <ColorPicker id="new-category-color" value={newColor} onChange={setNewColor} />
                </div>
                {error && <p role="alert" className="text-sm text-danger-foreground">{error}</p>}
                <Button className="h-12 w-full rounded-xl" type="submit" disabled={createCategory.isPending}>
                  {createCategory.isPending ? "Adding…" : "Add category"}
                  <Plus className="size-4" aria-hidden="true" />
                </Button>
              </div>
            </form>
            </Modal>
          </div>
        </details>

        <details className="group rounded-lg border border-border bg-card px-4 sm:px-5">
          <summary className="flex min-h-14 cursor-pointer list-none items-center justify-between gap-4 py-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background [&::-webkit-details-marker]:hidden">
            <span className="font-medium">Merchant rules</span>
            <span className="ml-auto text-sm text-muted-foreground">
              {rules.isLoading
                ? "Loading"
                : `${ruleRows.length} ${ruleRows.length === 1 ? "rule" : "rules"}`}
            </span>
            <ChevronDown
              aria-hidden="true"
              className="size-4 shrink-0 text-muted-foreground transition-transform duration-150 ease-standard group-open:rotate-180"
            />
          </summary>
          <div className="space-y-5 pb-4 pt-3">
            <p className="text-sm text-muted-foreground">
              Rules are evaluated by priority. Add several patterns at once
              when they share a match type and category.
            </p>
            {rules.isLoading ? (
              <p className="text-sm text-muted-foreground">
                Loading merchant rules…
              </p>
            ) : ruleRows.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                No merchant rules yet.
              </p>
            ) : (
              <div className="space-y-1">
                {ruleRows.map((rule) => (
                  <RuleRow
                    key={rule.id}
                    rule={rule}
                    draft={ruleDraft(rule)}
                    categoryOptions={categoryOptions}
                    editing={editingRuleId === rule.id}
                    editDisabled={
                      editingRuleId !== null && editingRuleId !== rule.id
                    }
                    saving={updateRule.isPending}
                    deleting={deleteRule.isPending}
                    onEdit={() => {
                      setError(null);
                      setEditingRuleId(rule.id);
                    }}
                    onCancel={() => {
                      clearRuleDraft(rule.id);
                      setEditingRuleId(null);
                    }}
                    onChange={(draft) =>
                      setRuleDrafts((current) => ({
                        ...current,
                        [rule.id]: draft,
                      }))
                    }
                    onSave={() => saveRule(rule)}
                    onDelete={() => removeRule(rule)}
                  />
                ))}
              </div>
            )}

            <form
              onSubmit={addRules}
              className="rule-create-form grid gap-4 sm:grid-cols-2 sm:items-start"
            >
              <div className="min-w-0 space-y-1.5">
                <Label htmlFor="new-rule-patterns">Merchant patterns</Label>
                <textarea
                  id="new-rule-patterns"
                  aria-describedby="new-rule-help"
                  className={multilineInputClass}
                  value={newPatterns}
                  maxLength={8000}
                  onChange={(event) => setNewPatterns(event.target.value)}
                  placeholder={"e.g.\nTesco\nCorner Shop"}
                  required
                />
                <p id="new-rule-help" className="text-xs text-muted-foreground">
                  One pattern per line; all use the selected match type and category.
                </p>
              </div>
              <div className="min-w-0 space-y-1.5">
                <Label htmlFor="new-rule-match-type">Match type</Label>
                <Select
                  id="new-rule-match-type"
                  value={newRuleMatchType}
                  options={matchTypeOptions}
                  onChange={(event) =>
                    setNewRuleMatchType(event.target.value)
                  }
                />
              </div>
              <div className="min-w-0 space-y-1.5">
                <Label htmlFor="new-rule-category">Category</Label>
                <Select
                  id="new-rule-category"
                  value={newRuleCategory}
                  options={categoryOptions}
                  placeholder="Choose a category"
                  onChange={(event) =>
                    setNewRuleCategory(event.target.value)
                  }
                />
              </div>
              <Button className="sm:col-span-2 sm:justify-self-start" type="submit" disabled={createRule.isPending}>
                Add rules
              </Button>
            </form>
          </div>
        </details>
      </div>
    </section>
  );
}

function optionsWithCurrentColor(value: string) {
  return colorOptions.some((option) => option.value === value)
    ? colorOptions
    : [...colorOptions, { value, label: value }];
}

function CategoryRow({
  category,
  draft,
  editing,
  editDisabled,
  saving,
  deleting,
  moving,
  first,
  last,
  onEdit,
  onCancel,
  onChange,
  onSave,
  onDelete,
  onMove,
}: {
  category: Category;
  draft: CategoryDraft;
  editing: boolean;
  editDisabled: boolean;
  saving: boolean;
  deleting: boolean;
  moving: boolean;
  first: boolean;
  last: boolean;
  onEdit: () => void;
  onCancel: () => void;
  onChange: (draft: CategoryDraft) => void;
  onSave: () => void;
  onDelete: () => void;
  onMove: (direction: -1 | 1) => void;
}) {
  if (editing) {
    return (
      <div className="grid gap-3 rounded-md bg-muted/30 p-4 lg:grid-cols-[minmax(0,1fr)_auto]">
        <div className="grid gap-3 lg:grid-cols-[minmax(0,1fr)_12rem]">
          <div className="min-w-0 space-y-1.5">
            <Label htmlFor={`category-name-${category.id}`}>Name</Label>
            <Input
              id={`category-name-${category.id}`}
              aria-label={`${category.name} name`}
              value={draft.name}
              maxLength={80}
              onChange={(event) =>
                onChange({ ...draft, name: event.target.value })
              }
            />
          </div>
          <div className="min-w-0 space-y-1.5">
            <Label htmlFor={`category-color-${category.id}`}>Color</Label>
            <div className="flex items-center gap-2">
              <span
                aria-hidden="true"
                className="size-4 shrink-0 rounded-full"
                style={{ backgroundColor: categoryColor(draft.color_token) }}
              />
              <Select
                id={`category-color-${category.id}`}
                aria-label={`Color for ${category.name}`}
                value={draft.color_token}
                options={optionsWithCurrentColor(draft.color_token)}
                onChange={(event) =>
                  onChange({ ...draft, color_token: event.target.value })
                }
              />
            </div>
          </div>
        </div>
        <div className="flex items-end gap-2 sm:justify-end">
          <Button
            type="button"
            size="sm"
            aria-label={`Save ${category.name}`}
            disabled={saving}
            onClick={onSave}
          >
            Save
          </Button>
          <Button
            type="button"
            size="sm"
            variant="outline"
            disabled={saving}
            onClick={onCancel}
          >
            Cancel
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="category-editor-row flex min-w-0 flex-col gap-3 rounded-md px-2 py-3 transition-colors hover:bg-muted/30 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex min-w-0 items-center gap-3">
        <span
          aria-hidden="true"
          className="size-3.5 shrink-0 rounded-full"
          style={{ backgroundColor: categoryColor(category.color_token) }}
        />
        <span className="min-w-0 [overflow-wrap:anywhere] font-medium">{category.name}</span>
      </div>
      <div className="category-actions flex shrink-0 flex-wrap items-center gap-1">
        <Button
          type="button"
          variant="ghost"
          size="icon"
          aria-label={`Move ${category.name} up`}
          disabled={first || moving}
          onClick={() => onMove(-1)}
        >
          <ChevronUp aria-hidden="true" />
        </Button>
        <Button
          type="button"
          variant="ghost"
          size="icon"
          aria-label={`Move ${category.name} down`}
          disabled={last || moving}
          onClick={() => onMove(1)}
        >
          <ChevronDown aria-hidden="true" />
        </Button>
        <Button
          type="button"
          size="sm"
          variant="outline"
          aria-label={`Edit ${category.name}`}
          disabled={editDisabled}
          onClick={onEdit}
        >
          <Pencil className="sm:hidden" aria-hidden="true" />
          <span className="hidden sm:inline">Edit</span>
        </Button>
        {isProtected(category) ? (
          <span className="protected-category px-2 text-xs text-muted-foreground" title="Protected category"><LockKeyhole className="size-4 sm:hidden" aria-label="Protected category" /><span className="hidden sm:inline">Protected</span></span>
        ) : (
          <Button
            type="button"
            size="sm"
            variant="outline"
            disabled={deleting}
            onClick={onDelete}
            aria-label="Delete category"
          >
            <Trash2 className="sm:hidden" aria-hidden="true" />
            <span className="hidden sm:inline">Delete category</span>
          </Button>
        )}
      </div>
    </div>
  );
}

function RuleRow({
  rule,
  draft,
  categoryOptions,
  editing,
  editDisabled,
  saving,
  deleting,
  onEdit,
  onCancel,
  onChange,
  onSave,
  onDelete,
}: {
  rule: CategoryRule;
  draft: RuleDraft;
  categoryOptions: SelectOption[];
  editing: boolean;
  editDisabled: boolean;
  saving: boolean;
  deleting: boolean;
  onEdit: () => void;
  onCancel: () => void;
  onChange: (draft: RuleDraft) => void;
  onSave: () => void;
  onDelete: () => void;
}) {
  if (editing) {
    return (
      <div className="grid gap-3 rounded-md bg-muted/30 p-4 sm:grid-cols-2">
        <div className="min-w-0 space-y-1.5">
          <Label htmlFor={`rule-pattern-${rule.id}`}>Pattern</Label>
          <Input
            id={`rule-pattern-${rule.id}`}
            value={draft.pattern}
            maxLength={200}
            onChange={(event) =>
              onChange({ ...draft, pattern: event.target.value })
            }
          />
        </div>
        <div className="min-w-0 space-y-1.5">
          <Label htmlFor={`rule-type-${rule.id}`}>Match type</Label>
          <Select
            id={`rule-type-${rule.id}`}
            value={draft.match_type}
            options={matchTypeOptions}
            onChange={(event) =>
              onChange({ ...draft, match_type: event.target.value })
            }
          />
        </div>
        <div className="min-w-0 space-y-1.5">
          <Label htmlFor={`rule-category-${rule.id}`}>Category</Label>
          <Select
            id={`rule-category-${rule.id}`}
            value={draft.category_id}
            options={categoryOptions}
            onChange={(event) =>
              onChange({ ...draft, category_id: event.target.value })
            }
          />
        </div>
        <div className="rule-edit-actions flex flex-wrap items-end justify-between gap-3">
          <label className="flex min-h-10 items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={draft.enabled}
              onChange={(event) =>
                onChange({ ...draft, enabled: event.target.checked })
              }
            />
            Enabled
          </label>
          <div className="flex gap-2">
            <Button type="button" size="sm" onClick={onSave} disabled={saving}>
              Save rule
            </Button>
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={onCancel}
              disabled={saving}
            >
              Cancel
            </Button>
          </div>
        </div>
      </div>
    );
  }

  const matchType =
    matchTypeOptions.find((option) => option.value === rule.match_type)?.label ??
    rule.match_type;
  const categoryName =
    categoryOptions.find(
      (option) => option.value === String(rule.category_id),
    )?.label ?? "Unknown category";

  return (
    <div className="category-editor-row flex min-w-0 flex-col gap-3 rounded-md px-2 py-3 transition-colors hover:bg-muted/30 sm:flex-row sm:items-center sm:justify-between">
      <div className="min-w-0 space-y-1">
        <p className="break-all font-medium">{rule.pattern}</p>
        <p className="flex flex-wrap gap-x-2 text-sm text-muted-foreground">
          <span>{matchType}</span>
          <span aria-hidden="true">·</span>
          <span className="min-w-0 [overflow-wrap:anywhere]">{categoryName}</span>
          <span aria-hidden="true">·</span>
          <span>{rule.enabled ? "Enabled" : "Paused"}</span>
        </p>
      </div>
      <div className="rule-actions flex shrink-0 items-center gap-2">
        <Button
          type="button"
          size="sm"
          variant="outline"
          aria-label={`Edit rule ${rule.pattern}`}
          disabled={editDisabled}
          onClick={onEdit}
        >
          <Pencil className="sm:hidden" aria-hidden="true" />
          <span className="hidden sm:inline">Edit</span>
        </Button>
        <Button
          type="button"
          size="sm"
          variant="outline"
          aria-label="Delete rule"
          onClick={onDelete}
          disabled={deleting}
        >
          <Trash2 className="sm:hidden" aria-hidden="true" />
          <span className="hidden sm:inline">Delete rule</span>
        </Button>
      </div>
    </div>
  );
}
