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
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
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

export function CategoryEditor() {
  const categories = useCategories();
  const rules = useCategoryRules();
  const createCategory = useCreateCategory();
  const updateCategory = useUpdateCategory();
  const deleteCategory = useDeleteCategory();
  const createRule = useCreateCategoryRule();
  const updateRule = useUpdateCategoryRule();
  const deleteRule = useDeleteCategoryRule();
  const [categoryDrafts, setCategoryDrafts] = useState<Record<number, CategoryDraft>>({});
  const [ruleDrafts, setRuleDrafts] = useState<Record<number, RuleDraft>>({});
  const [newName, setNewName] = useState("");
  const [newColor, setNewColor] = useState(CATEGORY_COLORS[0]);
  const [newPattern, setNewPattern] = useState("");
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
    return categoryDrafts[category.id] ?? {
      name: category.name,
      color_token: category.color_token,
    };
  }

  function ruleDraft(rule: CategoryRule): RuleDraft {
    return ruleDrafts[rule.id] ?? {
      pattern: rule.pattern,
      category_id: String(rule.category_id),
      match_type: rule.match_type,
      enabled: rule.enabled,
    };
  }

  async function addCategory(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    try {
      await createCategory.mutateAsync({
        name: newName,
        group: "spending",
        color_token: newColor,
        sort_order: (categoryRows.length + 1) * 10,
      });
      setNewName("");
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

  async function addRule(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const categoryId = Number(newRuleCategory);
    if (!Number.isInteger(categoryId)) {
      setError("Choose a category for this rule.");
      return;
    }
    setError(null);
    try {
      await createRule.mutateAsync({
        pattern: newPattern,
        category_id: categoryId,
        match_type: newRuleMatchType as "contains" | "exact" | "regex",
        priority: 200,
        enabled: true,
      });
      setNewPattern("");
    } catch (reason) {
      setError(errorMessage(reason, "Could not create rule"));
    }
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
    <Card>
      <CardHeader>
        <CardTitle>Categories & rules</CardTitle>
        <CardDescription>
          Categories and automatic merchant rules are shared by all profiles.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-8">
        {error && <p role="alert" className="text-sm text-danger-foreground">{error}</p>}
        {categories.isError && (
          <p role="alert" className="text-sm text-danger-foreground">
            {categories.error.message}
          </p>
        )}
        {rules.isError && (
          <p role="alert" className="text-sm text-danger-foreground">{rules.error.message}</p>
        )}
        <section aria-labelledby="category-list-heading" className="space-y-4">
          <h3 id="category-list-heading" className="font-medium">Categories</h3>
          {categories.isLoading ? (
            <div className="h-24 rounded-md bg-muted" />
          ) : (
            <div className="space-y-3">
              {categoryRows.map((category, index) => {
                const draft = categoryDraft(category);
                return (
                  <div
                    key={category.id}
                    className="grid gap-2 border-b border-border py-3 last:border-0 sm:grid-cols-[minmax(0,1fr)_9rem_auto]"
                  >
                    <div className="space-y-1">
                      <Label htmlFor={`category-name-${category.id}`}>
                        {category.name}
                      </Label>
                      <Input
                        id={`category-name-${category.id}`}
                        aria-label={`${category.name} name`}
                        value={draft.name}
                        onChange={(event) =>
                          setCategoryDrafts((current) => ({
                            ...current,
                            [category.id]: {
                              ...draft,
                              name: event.target.value,
                            },
                          }))
                        }
                      />
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor={`category-color-${category.id}`}>Color</Label>
                      <div className="flex items-center gap-2">
                        <span
                          aria-hidden="true"
                          className="size-4 shrink-0 rounded-full"
                          style={{ backgroundColor: `var(--${draft.color_token})` }}
                        />
                        <Select
                          id={`category-color-${category.id}`}
                          aria-label={`Color for ${category.name}`}
                          value={draft.color_token}
                          options={optionsWithCurrentColor(draft.color_token)}
                          onChange={(event) =>
                            setCategoryDrafts((current) => ({
                              ...current,
                              [category.id]: {
                                ...draft,
                                color_token: event.target.value,
                              },
                            }))
                          }
                        />
                      </div>
                    </div>
                    <div className="flex items-end gap-1">
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        aria-label={`Move ${category.name} up`}
                        disabled={index === 0 || updateCategory.isPending}
                        onClick={() => moveCategory(category, -1)}
                      >
                        Up
                      </Button>
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        aria-label={`Move ${category.name} down`}
                        disabled={index === categoryRows.length - 1 || updateCategory.isPending}
                        onClick={() => moveCategory(category, 1)}
                      >
                        Down
                      </Button>
                    </div>
                    <div className="flex flex-wrap items-center gap-2 sm:col-span-3">
                      <Button
                        type="button"
                        size="sm"
                        variant="subtle"
                        aria-label={`Save ${category.name}`}
                        disabled={updateCategory.isPending}
                        onClick={() => saveCategory(category)}
                      >
                        Save category
                      </Button>
                      {isProtected(category) ? (
                        <span className="text-xs text-muted-foreground">Protected</span>
                      ) : (
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          disabled={deleteCategory.isPending}
                          onClick={() => removeCategory(category)}
                        >
                          Delete category
                        </Button>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          <form onSubmit={addCategory} className="grid gap-3 border-t border-border pt-4 sm:grid-cols-[minmax(0,1fr)_12rem_auto] sm:items-end">
            <div className="space-y-1.5">
              <Label htmlFor="new-category-name">New category name</Label>
              <Input
                id="new-category-name"
                value={newName}
                required
                maxLength={80}
                onChange={(event) => setNewName(event.target.value)}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="new-category-color">Color</Label>
              <Select
                id="new-category-color"
                value={newColor}
                options={colorOptions}
                onChange={(event) => setNewColor(event.target.value)}
              />
            </div>
            <Button type="submit" disabled={createCategory.isPending}>
              Add category
            </Button>
          </form>
        </section>

        <section aria-labelledby="category-rules-heading" className="space-y-4">
          <div>
            <h3 id="category-rules-heading" className="font-medium">Merchant rules</h3>
            <p className="mt-1 text-sm text-muted-foreground">
              Rules are evaluated by priority and can match text or a regular expression.
            </p>
          </div>
          {rules.isLoading ? (
            <div className="h-24 rounded-md bg-muted" />
          ) : (
            <div className="space-y-3">
              {ruleRows.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No merchant rules yet. Add one below.
                </p>
              ) : (
                ruleRows.map((rule) => {
                  const draft = ruleDraft(rule);
                  return (
                    <RuleRow
                      key={rule.id}
                      rule={rule}
                      draft={draft}
                      categoryOptions={categoryOptions}
                      onChange={(updated) =>
                        setRuleDrafts((current) => ({
                          ...current,
                          [rule.id]: updated,
                        }))
                      }
                      onSave={() => saveRule(rule)}
                      onDelete={() => removeRule(rule)}
                      saving={updateRule.isPending}
                      deleting={deleteRule.isPending}
                    />
                  );
                })
              )}
            </div>
          )}

          <form onSubmit={addRule} className="grid gap-3 border-t border-border pt-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="new-rule-pattern">Merchant pattern</Label>
              <Input
                id="new-rule-pattern"
                value={newPattern}
                required
                maxLength={200}
                onChange={(event) => setNewPattern(event.target.value)}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="new-rule-match-type">New rule match type</Label>
              <Select
                id="new-rule-match-type"
                value={newRuleMatchType}
                options={matchTypeOptions}
                onChange={(event) => setNewRuleMatchType(event.target.value)}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="new-rule-category">New rule category</Label>
              <Select
                id="new-rule-category"
                value={newRuleCategory}
                options={categoryOptions}
                placeholder="Choose a category"
                onChange={(event) => setNewRuleCategory(event.target.value)}
              />
            </div>
            <div className="flex items-end">
              <Button type="submit" disabled={createRule.isPending}>
                Add rule
              </Button>
            </div>
          </form>
        </section>
      </CardContent>
    </Card>
  );
}

function optionsWithCurrentColor(value: string) {
  return colorOptions.some((option) => option.value === value)
    ? colorOptions
    : [...colorOptions, { value, label: value }];
}

function RuleRow({
  rule,
  draft,
  categoryOptions,
  onChange,
  onSave,
  onDelete,
  saving,
  deleting,
}: {
  rule: CategoryRule;
  draft: RuleDraft;
  categoryOptions: SelectOption[];
  onChange: (draft: RuleDraft) => void;
  onSave: () => void;
  onDelete: () => void;
  saving: boolean;
  deleting: boolean;
}) {
  return (
    <div className="grid gap-3 border-b border-border py-3 last:border-0 sm:grid-cols-2">
      <div className="space-y-1">
        <Label htmlFor={`rule-pattern-${rule.id}`}>Pattern</Label>
        <Input
          id={`rule-pattern-${rule.id}`}
          value={draft.pattern}
          onChange={(event) => onChange({ ...draft, pattern: event.target.value })}
        />
      </div>
      <div className="space-y-1">
        <Label htmlFor={`rule-type-${rule.id}`}>Match type</Label>
        <Select
          id={`rule-type-${rule.id}`}
          value={draft.match_type}
          options={matchTypeOptions}
          onChange={(event) => onChange({ ...draft, match_type: event.target.value })}
        />
      </div>
      <div className="space-y-1">
        <Label htmlFor={`rule-category-${rule.id}`}>Category</Label>
        <Select
          id={`rule-category-${rule.id}`}
          value={draft.category_id}
          options={categoryOptions}
          onChange={(event) => onChange({ ...draft, category_id: event.target.value })}
        />
      </div>
      <label className="flex items-center gap-2 self-end text-sm">
        <input
          type="checkbox"
          checked={draft.enabled}
          onChange={(event) => onChange({ ...draft, enabled: event.target.checked })}
        />
        Enabled
      </label>
      <div className="flex gap-2 sm:col-span-2">
        <Button type="button" size="sm" onClick={onSave} disabled={saving}>
          Save rule
        </Button>
        <Button
          type="button"
          size="sm"
          variant="outline"
          onClick={onDelete}
          disabled={deleting}
        >
          Delete rule
        </Button>
      </div>
    </div>
  );
}
