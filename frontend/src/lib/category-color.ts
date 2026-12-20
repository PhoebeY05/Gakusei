/** Support user-selected hex colors alongside existing theme-aware category tokens. */
export function categoryColor(value: string): string {
  return /^#[0-9a-f]{6}$/i.test(value) ? value : `var(--${value})`;
}
