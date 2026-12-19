# Design system: Exchange Budget Tracker

The visual language is a calm, dense, keyboard-friendly finance tool. References:
Copilot Money and Monarch (card dashboards), Lunch Money (dense, legible
transaction tables), YNAB (budget mental model), Linear (speed, keyboard focus).
Not playful, not flashy. Money is serious; the UI gets out of the way.

## Foundations

### Colour
Defined as CSS custom properties in `frontend/src/styles/index.css`, in the oklch
space, with full light and dark sets. Never hard-code hex or named colours in
components; always use the token (Tailwind utility backed by the variable).

- Surfaces: `background`, `card`, `muted`.
- Text: `foreground`, `muted-foreground`.
- Lines: `border`, `input`, `ring`.
- Brand: `primary` (a measured blue, used sparingly for the primary action and
  active nav only).
- Status: `success` (green), `warning` (amber), `danger` (red). Status colour is
  never the only signal — pair it with text or an icon.
- Category colours: `cat-accommodation`, `cat-academic`, `cat-food`,
  `cat-transport`, `cat-social`, `cat-emergency`, plus `cat-income`,
  `cat-transfer`, `cat-uncategorised`. One stable hue per category, reused
  identically across charts, badges and legends so a colour always means the
  same category.

Do not introduce new accent colours. If a new category is added, extend the
token set rather than picking an ad-hoc colour in a component.

### Typography
- System UI sans stack (fast, native, no web-font flash).
- Scale: page title `text-2xl font-semibold`, section/card title
  `font-semibold`, body `text-sm`, secondary/meta `text-xs text-muted-foreground`.
- Money figures use tabular numbers (`tabular-nums`) so columns align.
- One sentence of helper text maximum; prefer showing structure to explaining it.

### Spacing & layout
- 4px base grid (Tailwind spacing scale). Card padding `p-5`. Page gutters
  `p-4 md:p-6`.
- Max content width `max-w-5xl` for reading-heavy pages; dashboards may go wider.
- Radius token `--radius` (0.625rem); use `rounded-md`/`rounded-lg`, not raw px.
- Responsive from the start (the app becomes a phone PWA later): layouts stack to
  a single column below `md`; the sidebar collapses; tap targets ≥ 40px.

### Motion
- Restraint is the rule. Transitions are short (≤ 200ms) and limited to colour,
  opacity and small transforms.
- React Bits animations are allowed in exactly two places: count-up on headline
  figures (dashboard totals, runway number) and page/route transitions.
  Everything else is static. No pulsing dots, no decorative looping motion, no
  animated gradients.
- Always honour `prefers-reduced-motion` (handled globally in `index.css`).

## Interaction rules

### Dropdown-first input (hard rule)
Any field whose valid values are a known, finite set MUST use a constrained
control (select / combobox / segmented control / date picker), never a free-text
box. This prevents invalid input at the source. Applies to, at least:

- Currency → ISO 4217 list.
- Country and city → bundled dataset (searchable combobox).
- Account → the user's accounts.
- Category → the category list.
- Timezone → IANA zone list.
- Month, day-of-month, day-of-week, year → pickers or selects.
- Recurrence frequency, transaction kind, rule match-type → selects.
- Dates and date-times → date/time pickers, not typed strings.

Free text is reserved for genuinely open fields only: merchant name, notes,
category name when creating a new category, and search boxes. Numeric amounts use
a numeric input with validation (currency-aware, minor-unit precision), not a
plain text box.

Every form must also provide: visible labels, inline validation messages tied to
the field (`aria-describedby`), a clear primary action, and keyboard submit.

### Keyboard & accessibility
- The review inbox and quick-add are keyboard-first; document shortcuts in a `?`
  help overlay.
- All interactive elements are reachable and operable by keyboard with a visible
  focus ring (`ring` token).
- Meet WCAG AA contrast in both themes. Don't rely on colour alone.
- Every icon-only button has an `aria-label`.

### States
Every data view defines empty, loading (skeleton) and error states. No dead
blank screens; no raw error dumps.

## Component conventions
- Base primitives live in `frontend/src/components/ui` (shadcn-style, local).
- Compose pages from primitives; don't restyle primitives inline with one-off
  colours.
- Charts use Recharts with the category colour tokens and tabular-num axis
  labels; every chart element links through to the filtered transactions it
  represents.

## Enforcement
The Impeccable detector runs on changed UI files via a Kiro `PostFileSave` hook,
and a full element-level pass (`detect` against the running dev server, plus
`audit`/`polish`) runs at the UI checkpoints in Tasks 6, 12 and 15. Findings are
fixed or waived with an inline `impeccable-disable` comment that states why.
