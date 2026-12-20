# Design identity: Field Ledger

> **Task 16 · Blue hour palette selected · 20 December 2026**
> The user selected this palette. Existing workflows may be reorganised visually,
> but financial behavior, data, and APIs remain unchanged.

## The design in one minute

**A personal travel ledger with the precision of a good finance app.** A midnight
blue navigation frame anchors a soft ivory workspace. Cobalt marks action and
selection without colouring every surface; pale periwinkle carries the accent into
dark mode. Small, confident serif page titles give the app character; clear
sans-serif numbers and compact rows do the everyday work. The overall feeling is
composed, personal, and capable.

Picture the dashboard: a midnight-blue sidebar, soft white reading surfaces,
“Dashboard” in a sturdy serif, the current month close at hand, and one clear
spending total with its second currency immediately beneath. Cobalt actions and
category bars sit within a deliberate grid. Transactions keeps the same frame but
tightens the spacing into a precise ledger with aligned amounts and fine rules.

Three features make the identity recognisable:

1. **Midnight frame, soft-ivory workspace.** The blue sidebar anchors the app;
   neutral surfaces stay quiet enough for charts and status messages to be legible.
2. **A human heading, a precise ledger.** Source Serif 4 marks page beginnings.
   Source Sans 3 handles every figure, control, chart, and working row.
3. **Two currencies, one reading unit.** Amounts form consistent paired blocks,
   with an unmistakable primary value and a readable conversion directly adjacent.

“Field Ledger” is an internal direction name. The product remains **Budget Tracker**;
this proposal does not rename the app or introduce a new logo.

**The taste trade-off:** this is quieter and more editorial than Revolut, with more
personality in its headings and shell than Actual Budget. The serif appears only
in page titles. Blue hour is the selected palette; the serif pairing, dark sidebar
in light mode, and working density remain the main visual choices to review.

## Product and scope

**Mode: Operate.** Frequent tasks are logging cash, reviewing uncertain transactions,
and checking spending; trip planning is occasional. Design for a student using a
laptop at a desk and a narrow screen while travelling. Daylight calls for a clear
light theme; evening use calls for a fully composed dark theme. Preserve the
existing theme preference and toggle behaviour.

Dublin, EUR spending, and SGD funding are the current use case. The plan's
configurable countries, currencies, and trip period remain the product intent.
Do not bake Dublin, May, EUR, or SGD into decorative assets or design tokens.
Existing hardcoded product behaviour is a separate issue.

Task 16 is presentational: preserve routes, data, calculations, filters, field
semantics, shortcuts, chart drill-throughs, and mutation behaviour. Competitor
research does not authorise new features such as safe-to-spend calculations,
bank connections, budgeting methods, onboarding, or additional reports.

## Reference study and decisions

Reviewed on 19 December 2026. Public screenshots were visually inspected for
Revolut, Zenmoney, Copilot, Lunch Money, Actual Budget, and YNAB, plus the Wise
image in Supahero. These are published examples, not hands-on audits of logged-in
apps. Gallery entries and motion documentation were read; interactive motion
demos were not played because browser access was unavailable.

### Budgeting products

| Reference and evidence | What is useful | Decision for this app |
| --- | --- | --- |
| [Revolut budgeting](https://www.revolut.com/best-budget-planner/), category-list image; [analytics help](https://help.revolut.com/help/accounts/budget-and-analytics/how-can-i-see-my-spending-and-income-analytics/) | Left-aligned category names, right-aligned amounts, quieter counts/percentages, and a total before analytical detail. | Give money a stable right edge. Keep secondary values subordinate. Use small category markers in dense tables; retain existing analysis controls. |
| [Zenmoney](https://zenmoney.app/), Analytics and Plans screenshots | A statement of change accompanies a simple chart. Solid recorded lines and dotted future portions distinguish actual spending from estimates. | Keep forecast labels beside estimates. Use separate line styles wherever both series already exist. Do not adopt its “Safe to Spend” metric without supporting product logic. |
| [Actual Budget](https://actualbudget.org/), transaction screenshot | Dark navigation, a broad working table, stable numeric columns, and minimal decoration around repeated rows. | Use a coloured shell and one flat ledger surface. Preserve compact inline editing; avoid a separate rounded card for each transaction. |
| [Lunch Money](https://lunchmoney.app/), overview screenshot | Category rows combine bars, values, and percentages. Fine rules organise substantial information. | Align chart labels with companion values and use a consistent numeric rhythm. Do not adopt small, low-emphasis labels as an accessibility model. |
| [Copilot Money](https://www.copilot.money/), dashboard/review image | Clear grouping of review work and explicit over/left budget language. | Group review reasons with their actions. Pair status colour with words. Keep our density; omit emoji-led categories and oversized budget rings. |
| [YNAB goal tracking](https://www.ynab.com/features/goal-tracking), target-detail screenshot | Progress has a concrete amount, written state, and explanation beside the selected goal. | Retain amounts and state labels beside progress. Borrow clarity, not envelope-budgeting mechanics, assignment flows, or a new detail-panel interaction. |
| [Monarch](https://www.monarch.com/), public feature overview | Transactions, recurring costs, reports, and goals are distinct financial jobs. | Keep each page's purpose clear within one component language. This is a product-organisation reference; no logged-in visual audit was performed. |

The synthesis is **Revolut's scanability, Zenmoney's treatment of forecasts, and
Actual/Lunch Money's working density**, with our own typography and colour story.

### Task 16 craft references

| Reference | Takeaway and boundary |
| --- | --- |
| [Supahero: Wise](https://supahero.io/hero/wise) | Its decisive type hierarchy and recognisable accent inform the spending summary's hierarchy. Its huge headline, globe imagery, and marketing whitespace do not belong in the working dashboard. |
| [Design Spells: Flighty's passport](https://designspells.com/spells/skeuomorphic-passport-with-flippable-pages-in-flighty) | Personality can be tied to travel. Translate that into the ledger's type and date/amount grouping. Passport textures, stamps, and page flips would slow repeated money tasks. |
| [ThreeUI](https://threeui.com/browse?sort=recent) | Reviewed the catalogue, including Soft Surface button and cinematic dashboard descriptions. Take care over control edges and depth using CSS borders and shallow shadows. Shader, WebGL, and cinematic effects do not earn their runtime cost here. |
| [21st.dev components](https://21st.dev/community/components), [dashboards](https://21st.dev/community/components/s/dashboard) | Use as a reference for component families and complete states. Restyle existing local primitives; do not paste a community theme wholesale. Account-gated examples were not inspected. |
| [Anime.js documentation](https://animejs.com/documentation) | A technique reference for timing and scoped animation. The proposed motion is simple enough for the existing approach and CSS; no anime.js dependency is proposed. |
| [Transitions.dev](https://transitions.dev/), [motion-system documentation](https://transitions.dev/detail.html?doc=introduction) | Adopt a shared duration/distance/easing vocabulary. Its subtle number-change and panel-reveal descriptions inform the motion table. Exclude digit drums, blur, spring bounce, confetti, and error shakes. |

## Colour system

**Soft ivory, midnight blue, and a scarce cobalt accent.** The blue sidebar anchors
the light theme without tinting every workspace surface. Cobalt identifies actions,
selection, and the base chart series; pale periwinkle serves the dark theme.
Category hues encode data, not additional brand accents. An ordinary expense is
not red simply because money went out.

Hex values below are proposed sRGB source colours for review. At implementation,
define equivalent OKLCH values centrally in `frontend/src/styles/index.css`, retaining
existing semantic names. Components use tokens, never local hex values or arbitrary
opacity blends for status text. All values remain subject to rendered validation.

### Surfaces, text, and actions

| Token | Light | Dark | Role |
| --- | --- | --- | --- |
| `background` | `#F4F4F1` | `#151A26` | Soft ivory canvas |
| `card` / `popover` | `#FDFDFB` | `#1F2635` | Working surfaces |
| `foreground` / `card-foreground` / `popover-foreground` | `#222834` | `#F0F3FA` | Primary text and ordinary amounts |
| `muted` | `#E8EAF0` | `#283247` | Headers, supporting surfaces, skeletons |
| `muted-foreground` | `#515B6D` | `#B9C4D8` | Secondary currency, dates, helper text |
| `border` | `#D1D6E0` | `#3B465D` | Decorative separators and card outlines |
| `input` | `#73809A` | `#8D9AB3` | Identifiable control boundaries |
| `primary` | `#365CC8` | `#9EB4FF` | Primary actions and links |
| `primary-foreground` | `#FFFFFF` | `#17213C` | Text on primary buttons |
| `primary-hover` | `#2F50B1` | `#B8C7FF` | Primary hover |
| `primary-pressed` | `#274396` | `#849BEE` | Primary press |
| `accent` | `#E2E9F8` | `#313E5D` | Selected rows and controls |
| `accent-foreground` | `#1F3B87` | `#DCE5FF` | Selected-surface text |
| `ring` | `#365CC8` | `#9EB4FF` | Workspace keyboard focus |
| `disabled-background` | `#E8EAF0` | `#283247` | Disabled fill |
| `disabled-foreground` | `#515B6D` | `#B9C4D8` | Disabled label; retain legibility |

### Navigation frame

| Token | Light | Dark |
| --- | --- | --- |
| `sidebar` | `#20283B` | `#0E1320` |
| `sidebar-foreground` | `#F1F4FB` | `#F0F3FA` |
| `sidebar-muted-foreground` | `#B6C0D4` | `#AEB9D0` |
| `sidebar-hover` | `#2C3750` | `#20283B` |
| `sidebar-accent` | `#DCE5F7` | `#35456A` |
| `sidebar-accent-foreground` | `#20283B` | `#E5ECFF` |
| `sidebar-ring` | `#9EB4FF` | `#9EB4FF` |

Selected navigation has a contrasting blue surface and stronger weight. Selection and
keyboard focus remain distinct. Review counts use a compact readable badge; their
presence does not turn an entire route into an alert. Theme-toggle icons use the
foreground appropriate to the actual surface behind them.

### Status pairs

| Role | Light text/icon | Light fill | Dark text/icon | Dark fill |
| --- | --- | --- | --- | --- |
| `success` / `success-surface` | `#256A43` | `#E6F2E9` | `#99D8AC` | `#1C3C2C` |
| `warning` / `warning-surface` | `#825300` | `#FFF1D4` | `#F1CD83` | `#40341E` |
| `danger` / `danger-surface` | `#A62E3C` | `#FBE8EB` | `#FFACB7` | `#442A30` |

Use text/icon colours on their paired surfaces with a written label and appropriate
icon. Neutral information uses muted surfaces and foreground text. Forecast warnings
are amber; confirmed errors or overspending can be red. Preserve existing thresholds.

### Categories and chart series

| Token | Light | Dark | Association |
| --- | --- | --- | --- |
| `cat-accommodation` | `#596CB3` | `#A5B3EB` | Indigo |
| `cat-academic` | `#247E99` | `#82C6DC` | Blue |
| `cat-food` | `#4E7D49` | `#A6CD97` | Leaf |
| `cat-transport` | `#9C6A19` | `#DFC17D` | Ochre |
| `cat-social` | `#9D527D` | `#DFA4C6` | Mulberry |
| `cat-emergency` | `#AB6049` | `#E3AA94` | Clay; savings only |
| `cat-income` | `#25775E` | `#91CEB6` | Green |
| `cat-transfer` | `#607577` | `#A8BCBE` | Blue-grey |
| `cat-uncategorised` | `#76716A` | `#C7C0B7` | Stone |
| `chart-base` | `#365CC8` | `#9EB4FF` | Base-country series |
| `chart-trip` | `#8051A8` | `#C7A0E9` | Trip series |
| `chart-actual` | `#222834` | `#F0F3FA` | Recorded data, solid |
| `chart-forecast` | `#365CC8` | `#9EB4FF` | Estimate, dashed |

Keep category hues stable across themes, charts, badges, and legends. Use foreground
labels beside colour markers; category fills are not automatically approved as
small-text colours. Country charts need stable palette assignments independent of
sort order. New categories use the shared mapping. Labels and, where useful,
distinct markers/patterns support colour-vision differences.

Emergency savings stay outside spending totals. Base/trip series have dedicated
tokens so “trip” does not accidentally mean the Social category.

## Typography

Pair **Source Serif 4** page titles with **Source Sans 3** throughout the working UI.
The serif's sturdy forms give a personal ledger quality without delicate hairlines;
the sans supports long merchant names, controls, and figures. These families were
designed to complement each other; Source Sans was designed for UI use.
[Source Serif](https://github.com/adobe-fonts/source-serif),
[Source Sans](https://github.com/adobe-fonts/source-sans).

| Token | Family | Size / line-height | Weight | Use |
| --- | --- | --- | --- | --- |
| `type-page-title` | Source Serif 4 | 30 / 36px; 26 / 32px below md | 600 | One page title |
| `type-metric` | Source Sans 3 | 40 / 44px; 32 / 36px below md | 600 | Main dashboard/runway figure |
| `type-submetric` | Source Sans 3 | 24 / 32px | 600 | Secondary totals, planner range |
| `type-section` | Source Sans 3 | 16 / 24px | 600 | Section/card headings |
| `type-body` | Source Sans 3 | 15 / 22px | 400 | Descriptions and prose |
| `type-control` | Source Sans 3 | 14 / 20px | 600 | Buttons, navigation, labels |
| `type-table` | Source Sans 3 | 14 / 20px | 400; 600 for primary detail | Working rows |
| `type-meta` | Source Sans 3 | 13 / 18px | 400 | Secondary currency and metadata |
| `type-caption` | Source Sans 3 | 12 / 16px | 400 | Chart ticks and shortcut hints only |

Implement sizes in rem with a 16px root; px above makes review easier. Use sentence
case, heading tracking of -0.015em, and normal tracking in controls. Avoid all-caps
table headings and widely spaced micro-labels. Do not shrink essential money into
caption text. Mobile inputs use at least 16px text.

Money uses lining, tabular numerals and right alignment. Keep currency codes/symbols
attached to amounts and preserve existing sign/precision rules. Never abbreviate
editable or auditable amounts into “1.2k”. Large values expand/wrap their block
instead of being clipped.

Transaction rows retain the original amount's existing prominence, with available
reporting conversions directly beneath. Summary figures retain their reporting
order. Label ambiguous currencies. Pending conversion stays visible; missing values
must never look like zero.

Font tokens: `font-heading = "Source Serif 4", Georgia, serif`;
`font-ui = "Source Sans 3", ui-sans-serif, system-ui, sans-serif`.
Bundle licensed WOFF2 assets locally, retaining OFL notices. No runtime font CDN.
Aim for at most 200 KB combined compressed font transfer, measured before acceptance.
Use font-display swap and verify fallback layout. Fonts are the main new asset cost.

## Spacing, surfaces, and density

Use a 4px grid. Give decisions space on the dashboard and keep comparable ledger
entries close together. Density follows the task within one visual system.

| Token/group | Value | Application |
| --- | --- | --- |
| `space-1/2/3/4/5/6/8/10/12` | 4 / 8 / 12 / 16 / 20 / 24 / 32 / 40 / 48px | Shared scale |
| `layout-sidebar` | 240px | Existing desktop shell width |
| `layout-header` | 56px | Quiet utility header |
| `layout-content` | 1200px maximum | Dashboard, tables, and settings |
| `layout-reading` | 960px maximum | Focused form-led pages |
| `layout-gutter` | 16px small; 24px md; 32px lg | Page padding |
| `layout-section-gap` | 24px small; 32px desktop | Major groups |
| `layout-card-gap` | 16px | Dashboard grid |
| `card-padding` | 20px desktop; 16px small | Standard card interior |
| `table-cell-padding` | 12px horizontal; 8px vertical | Dense working rows |
| `table-row-min` | 56px | Two-line amount allowance |
| `control-height` | 40px desktop; 44px touch | Standard controls |
| `radius-sm/md/lg/xl` | 4 / 8 / 12 / 16px | Badges / controls / cards / sheets |
| `radius` | 12px | Existing base card-radius token |
| `border-width` | 1px | Fine boundaries |

The canvas separates groups, cards contain whole tasks, and muted surfaces organise
headers or supporting detail. Prefer spacing and rules inside one container to
nested cards. Tables are continuous surfaces. Pills are for status/counts.

Elevation tokens:

- `shadow-flat`: none.
- `shadow-card`: 0 1px 2px rgb(16 29 32 / 5%).
- `shadow-popover`: 0 8px 24px rgb(16 29 32 / 14%).
- `shadow-sheet`: 0 16px 48px rgb(16 29 32 / 20%).
- Dark cards are flat; dark popovers/sheets use the same geometry with 30%/40%
  black respectively, plus a visible border.

No shadows on rows or inactive controls. No paper texture, grain, glass blur, glow,
or decorative gradients. The material impression comes from type, colour, edges,
and spacing. Large money figures use ordinary foreground text.

## Page treatments

### Dashboard: one clear hierarchy

At 1440px, preserve the 240px sidebar and 56px utility header. Align the serif page
title left and the existing month selector right. Any existing forecast warning
follows. Use an asymmetric two-column composition: spending total and category
budgets lead the broad column; base/trip split, emergency goal, and countries form
a narrower supporting rail. Give spending the strongest type emphasis and a pale
accent surface with foreground text; supporting cards use standard surfaces.

The weekly trend and merchant summary follow in the same broad/supporting ratio.
No introductory banner or decorative hero should push actual money below the
first viewport.

Desktop composition using existing content:

```text
midnight sidebar | Dashboard                            [Month]
               | [Forecast warning, when present]
               | [Spending total                    ] [Base/trips | Emergency goal]
               | [Category spending and budgets      ] [Countries]
               | [Last 12 weeks                      ] [Merchants]
```

The quick-add launcher retains its location and shortcut with primary-action
styling. Keep it clear of amounts, chart labels, and form actions.

### Transactions and review: precision under repetition

Transactions uses one framed surface, a muted header, horizontal rules, and aligned
amount blocks. Filters and result count stay immediately above. Selected rows use
accent; hover uses muted; focus belongs to the actual control. Inline editors must
not make the row jump. Keep actions discoverable without hover. Long merchants can
wrap; amounts, currencies, and review reasons must not be truncated.

The account filter remains a dropdown; transaction types become an immediately
visible, horizontally scrollable button group with a readable result count. Amount
editing stays inline and is visibly signposted.

Review keeps its card/list workflow rather than opening a separate detail panel.
On wide screens, cards use two columns; selecting a card by its merchant/amount
header aligns it with the existing j/k and arrow-key shortcuts. Use a thin accent
edge and selection surface on the active item, distinct from keyboard focus.
Merchant and amount lead; date/location, labelled amber reasons, and correction
controls follow. Preserve shortcut semantics and keyboard order.

### Other surfaces

| Surface | Treatment |
| --- | --- |
| Trips | Keep the home base as a distinct anchor, then show trips on a compact timeline. Add a clear Plan a trip action that switches to the existing destination budget planner in place. Keep recommendation ranges and source notes nearby; retain trip editing and avoid invented maps or destination photography. |
| Recurring | Present templates as one schedule ledger, aligning payee, amount, and next occurrence. Existing paid/pending/missed states use labelled status badges; retain each occurrence action. |
| Runway | Place grouped inputs beside the forecast on wide screens. Visualise projected balance against a clearly marked safety-buffer threshold, with compact source values nearby. Label estimates. |
| Goals | Keep saved amount, target, and progress together; place contribution and target controls alongside. Emergency savings remain distinct from expense budgets. |
| Imports | A practical input/drop area with an identifiable boundary. Align filenames, counts, and statuses. Distinguish failed imports from review-needed results. |
| Settings/report export | Use compact hash-linked tabs to show one panel at a time while keeping panels mounted, preserving in-progress edits and direct links. Group profile fields into a small number of calm cards and size controls to their content. Category/rule disclosures use compact cards, stay collapsed by default, and reveal one editor at a time; multi-line entry creates several items with shared settings. Keep the report preview as a simple summary card. Hide the floating quick-add button on Settings and Runway where it can cover fields or the forecast; keep its keyboard shortcut. The generated PDF is outside this proposal. |
| Quick-add/dialogs | Amount is prominent within the existing field order. Keep compact, color-led category tiles visible with a clear selected state; keep the choice keyboard-accessible. Preserve visible labels, defaults, submit semantics, and keyboard flow. |

## Controls, icons, and states

Restyle shared primitives in `frontend/src/components/ui`. Buttons, inputs, selects,
cards, sheets, badges, and amount blocks share the same vocabulary across pages.

- **Buttons:** solid primary; bordered secondary; text/hover surface for quiet
  actions. Keep destructive colour local. No moving labels or card lift.
- **Inputs/selects:** solid surface, input border, 8px radius, standard height.
  Select menus use an anchored, collision-aware popover with a clear checked
  selection and keyboard focus state. Errors combine a danger boundary with text.
  Focus remains visible during error.
- **Dates:** use the shared `DatePicker` (DayPicker + Radix Popover) for date-only
  fields. Keep typed entry and native validation alongside an anchored calendar,
  month/year navigation, Today, and optional Clear. Use date-only values without
  UTC conversion. Calendar colours follow the active theme; Escape restores field
  focus without closing a parent sheet. Date pairs stack on narrow screens.
- **Profile months:** derive dashboard choices from the active profile's inclusive
  start/end dates. Default to the current month within the range, otherwise its
  nearest month. Undated profiles show the current month and a link to set dates.
- **Settings hierarchy:** tabs identify each panel; omit duplicate panel headings
  and the subtitle listing those same tabs. Preserve useful helper text and field
  group headings.
- **Focus:** 2px ring plus 2px surface-coloured separation, unclipped. Use the
  periwinkle sidebar ring on midnight blue. Focus remains distinct on selected controls.
- **Icons:** retain Lucide, 1.75–2px stroke; 16px in rows, 20px in controls,
  24px maximum for small empty-state accents. Keep the current product mark.
  No emoji, downloaded bank logos, or illustration library is required.
- **Loading:** static skeletons reserve final layout. Pending buttons retain width
  and a busy label. No repeated shimmer or pulse.
- **Empty:** explain the specific absence and point to an existing action.
  Distinguish first-use emptiness from no filter matches. No fake chart data.
- **Error:** concise message, relevant existing recovery action, local status
  styling. Retain useful data where existing behaviour supports it.
- **Success:** brief factual confirmations. No celebratory interruption for spending.

Specify default, hover, focus, pressed, selected, disabled, loading, and error states
where relevant, in both themes. This does not authorise new persistence behaviour.
Every icon-only action needs an accessible label.

## Dropdown-first input: preserved hard rule

Fields with a known finite valid set use a select, searchable combobox, segmented
control, or date/time picker.

| Field | Source/control |
| --- | --- |
| Currency | ISO currency list |
| Country/city | Searchable bundled location dataset |
| Account/category | User's existing accounts/categories; transaction Quick-add uses visible category tiles, other category fields remain selects |
| Timezone | IANA timezone list |
| Month, day, weekday, year, date, date-time | Constrained pickers/selects |
| Recurrence, transaction kind, rule match type | Select or existing segmented control |

Free text is for open content: merchant, notes, new category names, and search.
Amounts use validated numeric entry with currency-aware minor-unit precision.
Combobox searches must still select valid options. All fields need visible labels,
associated errors (aria-describedby), keyboard access, and existing submit behaviour.
Dropdowns must escape scroll containers without clipping their focus indicator.

## Charts and financial honesty

Keep Recharts, existing chart types, and existing drill-throughs. Use stable category
colours with foreground/muted-foreground labels, light gridlines, 2px data lines,
and restrained 4px bar rounding. Distinguish forecasts with explicit labels and
dashed lines wherever the existing data supports both series.

Axis units, timeframe, and currency stay apparent. Bar axes start at zero; refunds,
negative values, and zero crossings remain honest. Do not fabricate series to fill
a chart. Values should be available through the existing legend or companion list,
not solely hover. Preserve keyboard-equivalent chart navigation. Selected series
need a non-colour cue. Validate essential marks, small segments, and colour-vision
differences in rendered charts before accepting implementation.

## Motion: a small shared vocabulary

This proposal updates the old count-ups/routes-only rule to match Task 16's
explicit allowance for chart reveals and subtle hover/press feedback. Motion
never delays input, confirmation, navigation, or the final financial value.

| Token/use | Duration | Behaviour |
| --- | --- | --- |
| `motion-feedback` | 120ms | Hover/press background or border colour |
| `motion-reveal` | 160ms | Existing panel/sheet opacity; at most 4px translation |
| `motion-route` | 180ms | Content-only fade, stationary shell; no stagger |
| `motion-data` | 200ms | One chart opacity reveal or headline count-up when ready |
| `ease-standard` | cubic-bezier(0.2, 0, 0, 1) | Shared ease-out; no overshoot |

Count up only the main dashboard/runway amount, never every row, secondary currency,
or editable amount. Keep digit widths stable. Assistive technology receives the
final value without intermediate announcements. Both currencies settle together.
Refreshes and filter edits generally update directly, not repeatedly from zero.
Keep route content usable during transitions. Do not animate focus relocation or
transaction-row removal.

Reduced motion shows final values and states immediately: no count-up, translation,
chart reveal, smooth scroll, or delayed transition. JavaScript count-up must
explicitly respect the preference; shortening CSS durations alone is insufficient.

**Dependency decision:** React Bits remains the plan's preferred source if count-up
or route effects need one. The current frontend has a local count-up utility:
assess and preserve it before adding anything. CSS handles control feedback;
Recharts stays the renderer. No anime.js, transition package, shader, or WebGL
runtime is proposed. References do not require installing their libraries.

## Responsive behaviour and accessibility

Retain existing sm 640px, md 768px, and lg 1024px breakpoints. Sidebar remains desktop
at md; below md, the same routes remain available through a labelled navigation sheet.
Dashboard, review cards, and form/result pairs stack in reading order on narrow screens.
Never squeeze labels to maintain columns. Preserve forms' responsive groupings.

Touch targets are at least 44px. Dense desktop controls may be 32px where appropriate;
coarse-pointer layouts use the larger target. Tables may scroll within a labelled
region, but the page itself must not overflow. All existing columns and inline
actions remain available. No gesture-only interaction or new mobile data model.

Acceptance targets: WCAG AA text contrast (4.5:1 ordinary; 3:1 large), 3:1 for
essential control boundaries/indicators, visible focus, keyboard operation, associated
labels/errors, and non-colour status cues. Check 200% text zoom, 320px reflow,
long merchants/categories, large/negative amounts, zero data, missing conversions,
loading/error states, and both themes.

Initial sRGB calculations: light secondary text on soft ivory 6.21:1; white on
cobalt primary 5.96:1; dark secondary text on the dark canvas 9.90:1; periwinkle
action on its dark foreground 7.90:1. Status text/fill pairs range from 5.66:1 to 7.99:1.
These are flat-colour checks, not a rendered accessibility audit. Decorative borders
are intentionally subtle; use input or stronger semantic tokens for boundaries
needed to identify a control.

## Review and implementation boundary

Blue hour is the selected palette. Page composition and access to existing controls
have been redesigned without changing routes, financial behavior, data, or APIs.

Validation on 20 December 2026: all nine routes checked in light and dark themes at
1440px, 1024px, 390px, and 320px; no page-level horizontal overflow or browser
console errors. Impeccable detector returned `[]` for all nine routes at each
viewport. Reduced-motion mode shows the final headline value immediately and removes
route/chart animation. Frontend tests pass (`33`); production build passes with the
existing Recharts chunk-size warning.

Recurring expenses use compact bordered summaries with aligned amount, next due, and delete controls. Payment schedules are collapsed disclosures; expanded headers and rows share column widths. On narrow screens summaries use two rows and schedules retain all three columns. Wide desktops can show two cards per row.
