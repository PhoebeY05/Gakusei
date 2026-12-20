# Implementation Plan: Travel & Exchange Budget Tracker

> First execution step: save this entire plan verbatim as `docs/PLAN.md` in the workspace so it can be referred to anytime. Keep it updated if scope changes during execution.

## Problem Statement
A local-only budgeting web app for any multi-month trip or exchange abroad. The trip profile — base country, trip dates, home currency, spending currency, and budget currency — is configurable, so the same app serves different trips, destinations, and people. It imports bank and multi-currency wallet statements (OCBC, Revolut, YouTrip, and additional parsers over time) plus manual cash entries into one place, keeps base-country spending separate from trip spending, and provides analytics, spending forecasts, a trip money runway, and trip budget recommendations.

## Configurable trip profile
Everything trip-specific lives in settings and is editable at any time, with sensible defaults so a fresh install works out of the box:
- **Base country** and its timezone (the default location; trips override it).
- **Trip period** (start and end dates) that frames runway and forecast horizons.
- **Home currency** (where money is funded from) and **display/spending currency**, shown side by side everywhere.
- **Budget currency** (defaults to the display currency).
- **Categories** and **budgets**, fully editable.
- **Accounts** (banks and wallets), added as needed.
Defaults ship as a starting template; none of these values are hardcoded into logic.

## Requirements
1. **Deployment:** Local-only web app bound to `127.0.0.1`, no auth. Structured so a hosted PWA with login can be added later: DB behind a repository layer, config from environment variables, stateless API, responsive UI.
2. **Automated import:** A watched folder imports new files automatically. Each bank gets a PDF parser plus a CSV parser where available. Duplicates removed at file (SHA-256) and transaction level. Only uncertain transactions go to a review inbox.
3. **Cash:** Fast manual cash entry. ATM withdrawals become transfers into a cash wallet, not spending.
4. **Currency:** Each transaction stores original amount + currency. Conversion uses the bank's applied rate when shown, else ECB daily rate via Frankfurter, cached locally. The display and home currencies are shown side by side everywhere. Budgets set in the configured budget currency.
5. **Country:** Location periods have start/end date-times with their own timezone; the configured base country is the default, trips override it. A statement-provided country is kept as a cross-check. Conflicts, and date-only transactions on border-crossing days, go to review. Per-transaction country override always wins.
6. **Transfers between own accounts** (top-ups, currency exchanges, ATM withdrawals) are auto-detected and excluded from spending.
7. **Recurring expenses:** Templates with a date range generate expected occurrences, matched to imported/manual transactions; after a grace window each is confirmed paid (incl. cash) or marked missed.
8. **Categories:** Seed a default set (Accommodation, Academic, Food & groceries, Transport, Social life) plus an Emergency fund as a **savings goal** (not spending), plus system categories Income, Transfer, Uncategorised. Categories editable; auto-categorisation learns from corrections.
9. **Predictions:** Month-end forecast per category with early warnings; trip-period runway with suggested recurring top-ups in the home currency.
10. **Trip recommendations:** Blend trip history with a starter baseline; adjust destinations with Eurostat per-category price levels, World Bank fallback for countries Eurostat doesn't cover (e.g. UK), optional city multipliers. Show a range, per-category breakdown, and which sources were used.
11. **UI:** Clean card-based dashboard, light/dark mode, shadcn/ui base with a few React Bits animations (count-ups, page transitions only). Design work goes through the Impeccable skill, referencing real finance apps. Responsive for later PWA.

## Plan scope notes
- **Impeccable install:** The execution agent installs Impeccable in the project (official setup from impeccable.style via `npx impeccable`), then runs `/impeccable init` and `/impeccable hooks on`.
- **Sample/parser research:** Search online for public redacted EUR Revolut/YouTrip statement samples and format docs to harden parsers. Hosted statement-parser APIs are evaluated ONLY as an optional fallback. Because deployment is local-only and privacy-driven, any cloud parser API would send statement data off-machine; it is **optional, off by default, with local pdfplumber parsing as the default**.
- **Dropdowns everywhere invalid input is possible:** currency (ISO list), country and city (bundled dataset), month, day, category, account, timezone, recurrence frequency, etc. Free text only for genuinely free fields (merchant, notes). This is an explicit rule in `DESIGN.md` and an acceptance criterion on every form-bearing task.

## Background (research findings)
**Statement formats (from real sample statements in `samples/`):**
- **OCBC FRANK PDF:** RC4-encrypted, owner password only (opens with empty password; pdfminer.six can decrypt). Columns: Transaction Date | Value Date | Description | Cheque | Withdrawal | Deposit | Balance. Dates `DD MON` with no year (year from statement period; watch Dec/Jan rollover and rows dated after period end, e.g. `01 AUG` in July statement). Multi-line descriptions; merchant names truncated with a location letter sometimes stuck on ("Fish SoupS"). FX fee is a separate `CCY CONVERSION FEE / FOR: x SGD` row that may sit across a page break from its purchase; original foreign amount/rate not shown. Page 2 is a code legend. B/F, C/F and totals enable reconciliation. Plain-text extraction scrambles columns — parser must use word coordinates and infer amount direction from running-balance delta.
- **YouTrip PDF:** One PDF per wallet currency. Columns: Completed Date (SGT) | Description | Money Out | Money In | Balance; times in SGT on a second line. Descriptions are Mastercard `NAME, CITY, COUNTRY` records, truncated ("SINGAPOR") — usable statement country. Opening/closing balance rows enable reconciliation.
- **Revolut:** Two PDF formats — account statement (separate money out/in columns) and consolidated "Custom Statement" (one signed column plus Category, Tax, Fees). Sections per currency ("Personal Account (SGD)"). Same transaction can appear in both formats — dedupe across formats. Only 1 SGD transaction in samples, so EUR wallets/exchanges/multi-page unverified.
- **Transfer keywords seen:** OCBC→YouTrip `COLLECTION/TRANSFER` + `COLL YOU TECHNOLOGI`; GrabPay `GRABPAY TOPUP`; Revolut `Apple Pay top-up by *NNNN`. PayNow counterparties are masked, so not usable for self-transfer detection.

**Data sources:**
- **Frankfurter v2** `api.frankfurter.dev/v2/rates?date=&base=EUR&quotes=SGD&providers=ecb` — free, no API key, daily history.
- **Eurostat `prc_ppp_ind`** — per-category price levels, EU27=100 (e.g. Ireland "Restaurants and hotels" A0111 = 128.3). Covers EU/EFTA/Balkans; no recent UK data.
- **World Bank `PA.NUS.PRVT.PP`** — household-consumption PPP for every country incl. UK; gives an overall price level.

**Design references:** Copilot Money, Monarch Money, Lunch Money, YNAB, Linear. Browse real screens (Mobbin/Refero) over Dribbble concepts.

## Proposed Solution

Architecture: React SPA (Vite + shadcn) <-> FastAPI, both localhost-only on the local machine. A watchdog-based watched folder (`~/BudgetInbox`, path configurable) feeds ImportService. SQLite (WAL, daily backups) behind a repository layer. Services: FX, Location, Forecast, Recommendation. External (cached): Frankfurter, Eurostat, World Bank.

Import pipeline: new file -> SHA-256 dedupe check -> detect bank/format by fingerprint -> parse to raw rows -> reconcile (opening + sum == closing; on failure move to `failed/` with reason and surface error) -> normalize (money, dates, tz, merchant) -> transaction dedupe -> transfer matching -> FX conversion (display + home currency) -> country assignment -> categorize -> recurring match -> set review flags -> atomic commit, move to `processed/`.

**Key design decisions:**
- **Stack — backend:** Python 3.12, FastAPI, SQLAlchemy 2 + Alembic, Pydantic v2, pdfplumber, watchdog, httpx, pytest + Hypothesis; `uv` for packages.
- **Stack — frontend:** Vite + React + TypeScript, Tailwind v4, shadcn/ui, React Bits (sparingly), Recharts, TanStack Query + Router, react-hook-form + zod, date-fns-tz. API types generated from FastAPI OpenAPI via `openapi-typescript` so FE/BE can't drift.
- **Money:** integer minor units + ISO currency code (never floats). Each transaction caches the display-currency and home-currency values with rate + rate source so reports are stable over time.
- **Time:** each transaction stores a UTC instant + source timezone, OR a date only, with a `time_precision` field.
- **Core tables:** `accounts` (bank, wallet currency, type; cash wallets per currency are accounts), `import_files`, `transactions`, `categories`, `category_rules`, `location_periods` (base + trips), `recurring_templates`, `recurring_occurrences`, `budgets`, `savings_goals`, `fx_rates`, `cost_indices`, `city_multipliers`, `settings` (holds the trip profile: base country, trip dates, currencies).
- **Transaction kinds:** `expense | income | transfer | refund | savings`. Only expenses and refunds count as spending.
- **Review reasons (list per transaction):** low-confidence category, ambiguous country, statement-country mismatch, possible duplicate, unmatched transfer, unmatched recurring, parse warning.
- **Country assignment:** timestamped tx -> country of its location period; date-only tx -> that day's country if unambiguous, else departure country + review; manual overrides always win.
- **Forecasts (simple, explainable stats, not ML):** month-end = spent-so-far + known upcoming recurring + variable run-rate (median daily spend over recent weeks excluding trip days/outliers); range via resampling; budget used as starting estimate early. Runway = balances + planned top-ups − projected spend to the configured trip end date; suggested home-currency transfer = shortfall + buffer at current rate.
- **Trip recommendation formula:** normalise each past day's per-category spend to EU=100, multiply by destination per-category price level and city multiplier and days; blend history/baseline with `w = history_days / (history_days + k)`; range = 25th–75th percentile; each line shows its source.
- **Security:** localhost only, no credentials, validate every upload; `samples/`, `*.db`, backups gitignored; daily SQLite backup + backup before every migration; if a bank ever sends a password-protected PDF, store the password in the OS keychain via `keyring`.

## Task Breakdown

**Task 1: Project scaffold and design foundation**
- Monorepo: `backend/` (FastAPI, `/health`, env settings, Alembic init, SQLite WAL) and `frontend/` (Vite, Tailwind, shadcn init, app shell with sidebar, light/dark toggle, routing placeholders). Single `make dev` runs both; `make test`. `.gitignore` covering `samples/`, `*.db`, backups.
- Install Impeccable (official setup), then `/impeccable init` and `/impeccable hooks on`. Write `PRODUCT.md` (travel & exchange budgeting, key tasks) and `DESIGN.md` (tokens, typography, spacing, category colours, motion rules limiting React Bits to count-ups/page transitions, and the **dropdown-first input rule**). Wire OpenAPI type generation.
- Also create `docs/PLAN.md` containing this plan.
- Tests: pytest health test; Vitest app-shell render test.
- Demo: `make dev` opens styled app shell in light/dark; health check green.

**Task 2: Core data model and manual cash expenses**
- Money/time types; accounts, categories (seed default set + system), transactions models + migration. CRUD API for transactions. A cash account per configured currency. Quick-add sheet (floating button + `⌘K`) defaulting to the display currency/now/cash account — all constrained fields are dropdowns. Transactions table with filtering, sorting, inline edit of category and amount.
- Tests: Hypothesis money-precision tests; API validation; RTL quick-add form test.
- Demo: add a small cash coffee in the display currency; it appears under Food & groceries.

**Task 3: FX service and dual-currency display**
- Frankfurter client caching into `fx_rates`; weekend/holiday fallback to previous business day; priority statement-rate -> ECB -> latest cached (with review flag). Store converted values per transaction + backfill job. Amount component showing both currencies everywhere.
- Tests: rate selection, weekend fallback, offline (mocked HTTP), rounding.
- Demo: the coffee shows its display-currency and home-currency values side by side with a rate tooltip; works offline once cached.

**Task 4: Location periods, trips and country tagging**
- Location periods model (base + trips, start/end date-times + timezone) with overlap validation. Country assignment service (timestamp/date-only/border-day) with manual override. Trips page: timeline + create/edit dialog (country, city, timezone as dropdowns). Reassignment on change without touching overrides.
- Tests: same-day two-country, date-only ambiguity flag, DST changes, overrides survive reassignment.
- Demo: add a trip "Paris, 14 Feb 10:00 – 16 Feb 20:00" over a base country of Ireland; a 15 Feb cash entry tags as France, a 16 Feb 21:00 entry tags as the base country.

**Task 5: Import pipeline and YouTrip parser**
- `ImportService` with the pipeline stages and a parser interface (`detect()`, `parse()`, `reconcile()`). `import_files` model with SHA-256 + transaction-level dedupe. YouTrip PDF parser via word coordinates anchored on dates; extract SGT timestamps and statement country from `CITY,COUNTRY` (prefix-match truncations). Upload endpoint + Imports page (status, counts, errors). Committed synthetic test statements via reportlab; local-only tests against real sample statements. Research public EUR samples online to harden the parser.
- Tests: golden parse tests, reconciliation failure, idempotent re-import, malformed PDF.
- Demo: drag a YouTrip statement -> one card transaction with time, display + home currency, and a tagged statement country; re-upload imports nothing.

**Task 6: Categorisation and review inbox**
- Rule engine matching normalised merchant names (contains/regex/exact) with priority; ship a small set of example seed rules (e.g. transit operators -> Transport; common supermarkets -> Food) that are editable like any other rule. On correction, offer to create a rule and apply to similar. Keyboard-first review inbox (`j/k`, `1–9` category, `c` country, `Enter` confirm, `x` exclude), reason per item, bulk actions, sidebar badge count. Category/country pickers are dropdowns.
- Tests: rule priority/conflicts, rule learning, review-state API; Impeccable `critique` of the inbox.
- Demo: an uncategorised tx in the inbox; one keypress assigns a category + creates a rule; the next import auto-categorises.

**Task 7: Watched folder automation**
- watchdog observer in a background thread started with the API; wait for file write to settle before importing. Move to `processed/` or `failed/` with `.reason.txt`. Folder path configurable in Settings. OS notification + in-app toast for imports/failures/new review items. On startup, scan for files added while closed.
- Tests: temp-folder integration, partial-write handling, restart catch-up.
- Demo: copy a statement into `~/BudgetInbox`; within seconds it moves to `processed/`, toast appears, transactions in table.

**Task 8: OCBC PDF parser**
- Open encrypted file with empty password; skip legend/marketing pages; drop rotated side text (x > ~520pt); group multi-line descriptions by row anchor; infer year from period (Dec/Jan + after-period rows); use running-balance delta for amount direction; reconcile against B/F, C/F, totals. Link each `CCY CONVERSION FEE` to its purchase across page breaks; store fee on purchase + fee line counted in purchase category. Keep card DD/MM/YY (line 2) as occurrence date, posting date as posted.
- Tests: both real samples (local-only); synthetic tests for page-break fees, year rollover, stuck location letters; reconciliation.
- Demo: import both OCBC months; totals match exactly (Jul 23,087.46 / 24,500.59); Apple.com purchases show fees.

**Task 9: Transfers between own accounts and cash wallet**
- Transfer matcher: keyword rules (`COLL YOU TECHNOLOGI`, `GRABPAY TOPUP`, `top-up`, exchange rows), same amount (or FX-converted within tolerance), ±3-day window; linked pairs share `transfer_group_id`. `CASH WITHDRAWAL ATM` -> transfer into matching cash wallet. One-sided transfer -> review. Card-suffix mapping in Settings for Revolut `*NNNN` top-ups.
- Tests: matching windows, FX tolerance, one-sided transfer, ATM-to-cash.
- Demo: OCBC->YouTrip S$20 top-up shows as a linked transfer, excluded from spending.

**Task 10: Revolut parsers (PDF formats and CSV)**
- Parsers for account-statement PDF and consolidated PDF, one account per currency section. CSV parser validated against a real export when one is available. Currency exchanges as transfer pairs. Dedupe across formats (date, amount, normalised description, balance). CSV wins over PDF for the same period. Research public EUR Revolut samples/docs online.
- Tests: both PDF samples, synthetic EUR pocket with an exchange, both-formats-keep-one-copy.
- Demo: import both Revolut PDFs -> one transaction; top-up shown as transfer.

**Task 11: Recurring expenses**
- Templates (amount, currency, category, monthly/weekly, day, start/end, amount tolerance, grace days — all constrained fields dropdowns) generate occurrences. Matcher links imported/manual tx to occurrences. On grace expiry, item -> review inbox to confirm paid (incl. cash) or mark missed. Recurring page: upcoming, matched, missed.
- Tests: generation over a multi-month range, matching tolerance, grace expiry, matched occurrence not double-counted.
- Demo: a monthly rent template over the trip period -> one expected entry per month; a matching import links to the first.

**Task 12: Budgets, emergency fund and analytics dashboard**
- Monthly budgets per category in the budget currency, copy-last-month option. Emergency fund goal, contributions from savings transfers or manual allocations. Dashboard: month spend vs budget per category (display + home currency), base country vs trips split, spending by country, per-trip cards, 12-week trend, top merchants, cash vs card, emergency fund progress. Charts link through to filtered transactions.
- Tests: aggregation queries (transfers excluded, refunds netted), budget edge cases; Impeccable `critique` + `polish` on dashboard.
- Demo: dashboard with imported data; clicking a country lists that country's transactions.

**Task 13: Predictions (month-end forecast and trip runway)**
- Forecast service (run-rate + recurring, resampled range, budget as early estimate). Over-budget warnings on dashboard. Runway page: balances from latest statement closing balances + manual adjustments, planned top-ups, projection chart to the configured trip end date, suggested recurring home-currency transfer with working shown.
- Tests: deterministic forecasts (fixed seeds), early-month no-history case, runway arithmetic.
- Demo: mid-month a category shows "projected over budget"; Runway suggests a recurring home-currency transfer to stay above a chosen buffer.

**Task 14: Cost indices and trip budget recommendations**
- Eurostat + World Bank fetchers caching into `cost_indices` (year + source) with a refresh button. Map categories to Eurostat codes (A0111 confirmed for Restaurants & hotels; verify others during implementation). City multipliers in Settings. Starter-baseline editor. Trip planner: pick destination/dates/city (dropdowns) -> range, per-category breakdown, sources, history/baseline weighting; "Create trip with this budget" prefills a trip.
- Tests: index normalisation, UK fallback path, blending weight, range narrows as history grows.
- Demo: plan "London, 3 days" (World Bank fallback) vs "Lisbon, 3 days" (Eurostat per category); compare breakdowns.

**Task 15: Journey report export (keepsake summary that survives a DB wipe)**
Goal: export a self-contained, human-readable report of the whole trip so the key points
are preserved even after the database is cleared for storage reasons. This is distinct
from the raw CSV/JSON export in Task 17 (that is a re-importable data dump): this report
is a readable narrative + summary meant to be kept and read on its own, needing no app.

- **Format:** a single self-contained PDF (embedded fonts and chart images, no external
  requests, opens in any PDF viewer forever offline) as the keepsake report. Ship the raw
  CSV/JSON dump alongside as the machine-readable backup. Bundle both as a single timestamped
  download (e.g. `journey-report-<trip-name>-<date>.zip`); the PDF is also downloadable on
  its own. Generate the PDF server-side (e.g. a headless-browser or reportlab/WeasyPrint-style
  renderer) so output is deterministic and needs no app to read.
- **Scope selector:** whole trip by default; optionally a date range or a single trip, so
  a partial report can be taken before pruning old data.
- **Report contents (all in display + home currency, computed, not just dumped):**
  - Trip profile header: base country, trip dates, currencies, generated-on timestamp.
  - Totals: total spent, by category, base-country vs trips split, by country, cash vs card,
    income, transfers (noted as excluded from spending), savings/emergency-fund progress.
  - Per-trip cards: each trip's dates, destination, days, total and per-category spend.
  - Timeline/highlights: monthly spend, biggest single expenses, top merchants, busiest
    spending days, most/least expensive trip.
  - Budget vs actual per month and forecast-vs-final where history exists.
  - Key charts rendered as static images embedded in the PDF so they survive with no live data.
  - A short "data coverage" note: date span covered, transaction count, any still-unreviewed
    items, so a future reader knows what the numbers rest on.
- **Explicitly a read-only snapshot:** generating a report never changes or deletes data;
  clearing the DB is a separate, deliberate action. Optionally offer a "report generated,
  safe to prune" confirmation but never auto-delete.
- Backend: a report service that assembles the aggregates (reusing dashboard/analytics
  queries) + an endpoint streaming the zip. Frontend: an Export/Report section in Settings
  with scope controls and a download button; dropdown-first for any constrained field.
- Tests: aggregate correctness (totals reconcile with the dashboard; transfers excluded,
  refunds netted), empty-range and single-trip cases, the PDF is produced and opens as a
  valid standalone file (non-empty, expected page/section structure, charts embedded), zip
  contains PDF + CSV + JSON.
- Demo: generate a full-trip report; open the PDF offline and see totals, per-trip
  breakdowns, highlights and charts; confirm the data still reconciles with the live
  dashboard before any pruning.

**Task 16: Design revamp (after all features ship, before final hardening)**
Goal: give the app a distinctive, considered visual identity so it no longer reads as
a generic shadcn/Tailwind default. Scope is purely presentational — no behaviour, data,
or API changes, and every existing test must still pass. Work goes through the Impeccable
skill (`audit` -> redesign -> `polish`) and the dropdown-first and motion rules in
`DESIGN.md` still hold; this task updates those rules rather than breaking them.

- **Define the identity first.** Before touching components, refresh `DESIGN.md` with a
  concrete direction: a signature colour story (beyond default slate/zinc), a type pairing
  with real scale and weight contrast, deliberate spacing/density, an elevation/surface
  system (borders, shadows, subtle gradients or texture), iconography, and a short set of
  motion principles. Capture it as design tokens so it applies app-wide, not per page.
- **Reference inspiration (browse for patterns and polish, don't copy):**
  - https://supahero.io/ — hero/section composition and landing-grade polish.
  - https://designspells.com/?utm_source=tldrdev — small interaction and microcopy "spells" that make UIs feel crafted.
  - https://threeui.com/browse?sort=recent — component styling and layout ideas.
  - https://21st.dev — community React/Tailwind/shadcn components to adapt (not paste wholesale).
  - https://animejs.com/ — animation technique reference (anime.js) for considered motion.
  - https://transitions.dev/ — page/element transition patterns.
- **Motion:** keep it purposeful and sparse — count-ups, page/route transitions, chart
  reveals, and subtle hover/press feedback. Respect `prefers-reduced-motion`. React Bits
  stays the default source; introduce anime.js or a transition library only where it
  clearly beats what's already there, and record the choice in `DESIGN.md`.
- **Apply consistently** across the shell (sidebar, header, theme toggle), dashboard cards
  and charts, the transactions table, review inbox, trips, recurring, runway, trip planner,
  settings, and all forms/empty/loading/error states — in both light and dark.
- **Guardrails:** accessibility must not regress (WCAG AA contrast, visible focus, labels);
  responsive/mobile breakpoints preserved; no new heavy dependencies without noting the
  trade-off; charts stay legible.
- Tests: existing unit/RTL/E2E suites still green; Impeccable `audit` + `polish` report
  zero detector findings on every page in light and dark.
- Demo: before/after of the dashboard and one dense page (transactions or review) showing
  the new identity, smooth route transitions, and animated chart/number reveals.

**Task 17: Hardening, polish and end-to-end verification (runs last)**
- Impeccable `audit` + `polish` on every page. Empty/loading/error states; shortcut help (`?`). Accessibility (contrast, focus, labels) and mobile breakpoints. Verify daily backups + restore. Data export to CSV and JSON. README (setup, folder workflow, adding a new parser).
- Tests: Playwright E2E: drop files -> review -> dashboard -> quick-add cash -> create trip -> plan trip -> generate a journey report (download the zip, assert it contains the standalone PDF + CSV + JSON and that the PDF is a valid non-empty file).
- Demo: fresh clone -> `make dev` -> drop all samples -> reconciled dashboard with zero Impeccable detector findings -> export a journey report and open its PDF offline.

## Cash-text importer (added by user request)
A line-based plain-text format for recording cash expenses by dropping a file in
the watched folder, so cash can be captured from a phone note without opening the
app. Implemented as a parser in the main import pipeline (Tasks 5/7) so it reuses
file + line dedupe, the review queue, and processed/failed handling. Decisions:

- **Filenames watched:** a running `cash.txt` AND any `*.cash.txt` file (3a). Seen
  lines are skipped via a per-line fingerprint so appending to `cash.txt` is safe.
- **One expense per line**, fields separated by ` | `. Only the amount is required;
  remaining fields are optional left to right:
  `amount | category | merchant/note | date | country | currency`
- **Amount** may embed a currency (`30 EUR`, `18.90 sgd`), case-insensitive;
  default EUR. Stored as minor units.
- **Category** matched loosely against category names/slugs; unknown/blank ->
  Uncategorised + review flag.
- **Date** defaults to today (the import date); a per-line date overrides.
  Accepts `YYYY-MM-DD` and `DD/MM/YYYY`. (No file-mtime fallback — mtime is
  misleading for a file appended over several days.)
- **Freshness:** event-driven import (instant on file drop or append, Task 7)
  plus a startup catch-up scan for anything added while the app was closed. No
  fixed daily timer — event + catch-up is strictly more up-to-date than a
  once-a-day sweep.
- **Country** defaults to the day's location (Task 4); a 2-letter code overrides.
- **Currency** trailing field is an alternative to embedding it in the amount.
- Blank lines and `#` comments ignored. A malformed line is reported and skipped;
  the rest of the file still imports (never fail the whole file for one bad line).
- Kind is always `expense` (cash income/transfers stay app-only for now).
- A reference template lives at `docs/cash-format.txt`.

## Assumptions and open items
- Revolut CSV parser and EUR-wallet handling built against synthetic + online-sourced samples first; validated on a real EUR export once one is available.
- Statement times for Revolut/YouTrip assumed SGT (YouTrip header states SGT); parser tz setting adjustable if a statement differs.
- No subcategories yet; categories renamable/addable.
- Cloud statement-parser APIs are optional and off by default because they send data off-machine; local pdfplumber parsing is the default.
- The trip profile (base country, dates, currencies) ships with defaults and is editable in Settings; no trip-specific value is hardcoded.

## Execution log
- **Task 1 — done.** Scaffold + design foundation. Backend (FastAPI/SQLAlchemy/Alembic,
  /health, SQLite WAL, env settings, pre-migration backup); frontend (Vite+React+TS,
  Tailwind v4 tokens light/dark, shadcn-style primitives, TanStack Router/Query shell,
  theme toggle, placeholder routes); Makefile, OpenAPI->TS gen; PRODUCT.md, DESIGN.md
  (incl. dropdown-first rule), Impeccable installed + Kiro PostFileSave detector hook,
  telemetry off. Tests: backend health; frontend shell render + theme toggle. Build,
  typecheck, lint all green. Verified in-browser: shell renders in light + dark, routing
  works. Committed 9220d3a.
  - Note: Python pinned to 3.12 via uv (system is 3.14). Residual dev-only npm advisories
    live in the vitest test worker (`@vitest/mocker`/`tinypool`), fixed only by an
    unreleased vitest major; left on stable 3.x, no runtime exposure.
- **Task 2 — done.** Core data model + manual cash expenses. Money value type (integer
  minor units + ISO currency, half-up rounding); ORM models (accounts, categories,
  transactions) with StrEnums and a portable JSONList type; initial Alembic migration;
  idempotent seeding of the six student categories + Emergency fund (savings) + system
  categories, plus Cash EUR/SGD accounts; transaction CRUD API with a validation service;
  migrations + seeding run on app startup. Frontend: typed API client from generated
  OpenAPI schema, TanStack Query hooks, dropdown-first UI primitives (Select/Input/Label/
  Sheet), quick-add sheet (floating button + Cmd-K) defaulting to EUR cash today, and a
  transactions table with account/type filters, inline category + amount editing, and
  empty/loading/error states. Tests: Hypothesis money precision, transaction API
  validation (18 backend), quick-add form + money helpers (9 frontend). Verified in-browser:
  logged a €4.50 cash coffee that landed under Food & groceries; Impeccable live-URL detector
  returned 0 findings. All lint/typecheck/build green.
  - Gotcha fixed: orphaned uvicorn workers on port 8787 served a stale DB during the demo;
    killed stray port listeners and reset the dev DB. Non-reload uvicorn spawns a parent+child,
    so both must be killed.
- **Task 3 — done.** FX service + dual-currency display. Frankfurter v2 ECB client
  (array response shape `[{date,base,quote,rate}]`, `quotes=`/`date=` params, API resolves
  weekends to prior business day and reports the used date). `fx_rates` cache table +
  migration. FxService resolves a pair by priority: exact cache -> cached-for-requested-date
  -> network fetch (caches resolved date + requested date) -> latest cached at/before
  (flagged `cached`); identity for same currency; cross-currency composes through EUR.
  Enrichment stores per-transaction EUR + SGD values with rate + source; statement rate
  wins when present; a tx in SGD keeps its SGD value exact (no round-trip drift), same for
  EUR. Recompute on amount/currency/date edit; `/fx/backfill` + `/fx/rate` endpoints;
  `BUDGET_FX_ALLOW_NETWORK` flag (tests run offline/hermetic). Frontend: MoneyAmount component
  shows original + EUR/SGD reporting values with rate+source on hover and a "converting…"
  placeholder; wired into the transactions table. Tests: FX resolution/weekend/offline/
  conversion + enrichment (backend 30 total), MoneyAmount (frontend 13 total). Verified
  live: SGD 18.90 -> €13.54 (ECB 0.7162) shown both ways, SGD kept exact; detector 0 findings.
- **Task 4 — done.** Location periods, trips, country tagging. `location_periods` table +
  migration (half-open [start,end) UTC intervals + timezone; is_base flag). Country service:
  precise instant -> covering trip (trips beat base) else base else home; date-only ->
  samples the calendar day across all relevant tz boundaries and period edges, single country
  = unambiguous, >1 = departure country + `ambiguous_country` review flag; statement-country
  kept as cross-check with `statement_country_mismatch` flag; user override never overwritten
  by reassignment. SQLite-naive datetimes coerced to UTC on read. Dublin base seeded (Jan 1 –
  Jun 1 2027). Trips CRUD service with trip-vs-trip overlap rejection (base overlap allowed);
  create/update/delete trigger reassign_all; country recomputed on tx create and on timing
  edits. Frontend: bundled country+timezone geo dataset (dropdowns, tz defaults from country),
  Trips page (timeline of base + trips, create/edit sheet, delete with base protected),
  Country column in the transactions table with an ambiguous-day marker. Tests: 9 country-
  assignment (timestamp/date-only/border/DST/override) + 5 trips API (backend 44 total);
  4 trip-dialog (frontend 17 total). Verified live: Paris 14 Feb 10:00–16 Feb 20:00 ->
  15 Feb=FR, 16 Feb 21:00=IE, 14 Feb=IE+ambiguous flag; detector 0 findings on both pages.
- **Task 5 — done.** Import pipeline + YouTrip parser. `import_files` table (SHA-256 file
  dedupe, status, counts, warnings) + migration. Parser interface (ParsedStatement/ParsedRow,
  detect/parse/reconcile). ImportService pipeline: file dedupe -> detect -> parse -> reconcile
  (failure imports nothing) -> ensure account -> per-row transaction dedupe (account|source|
  hint) -> build tx -> FX enrich (statement rate wins) -> country assign; one bad row skipped,
  not fatal; atomic commit + summary. Upload endpoint (multipart) + Imports list. YouTrip PDF
  parser via pdfplumber word coordinates: currency/period/opening/closing from header, column
  x-bands from "Out/In/Balance" headers, transactions clustered by nearest date anchor (lines
  straddle the date), SGT time parsed to UTC, truncated CITY,COUNTRY resolved by prefix.
  Validated against the REAL sample (1 txn, reconciles 4194->3251). Synthetic reportlab
  fixtures for committed tests. Enrich fix: same-currency reporting value always set exact
  even when the cross-currency leg is offline. Frontend: Imports page (drag-drop upload,
  result summary, history with status badges). Tests: 5 parser + 7 import service (55 backend);
  frontend typecheck/build (17 tests). Verified live: uploaded real YouTrip PDF -> SHOPEE SG MP
  SGD 9.43 -> EUR 6.55 (ECB), country IE + statement_country SG + statement_country_mismatch
  flag (no SG trip defined), re-upload = duplicate. Detector flagged a low-contrast success
  badge; fixed to WCAG AA, re-scan 0 findings.
- **Task 6 — done.** Categorisation + review inbox. `category_rules` table + migration
  (contains/exact/regex match, priority, is_user). Rule engine: normalise merchant text,
  match by priority (user rules @200 beat seeds @100), no match -> category unset +
  low_confidence_category review flag; learn_rule creates a user 'contains' rule from a
  correction and backfills matching unreviewed rows, dedupes by normalised pattern. Seeded
  starter rules (Tesco/Lidl/Aldi/Dunnes->food, Dublin Bus/Leap/Luas->transport, etc).
  Categorisation wired into import pipeline and manual create (spending rows only). Review
  router: list flagged (non-empty review_reasons, unreviewed), count, resolve (set category
  +optional learn rule, set country as override, clear relevant flags, mark reviewed),
  dismiss (accept as-is). Frontend: keyboard-first Review inbox (j/k navigate, 1-9 assign
  category + learn, x dismiss, ? help; reason badges, dual-currency, country dropdown when
  flagged), sidebar badge count (polls /review/count). Tests: 6 categorize + 6 review API
  (66 backend); review inbox keyboard flow + app-shell QueryClient wrap (21 frontend).
  Verified live: YouTrip import (SG mismatch) + uncategorised cash both flagged (badge 2);
  pressing "3" assigned Food, learned a rule, marked reviewed, badge -> 1; detector 0 findings.
- **Task 7 — done.** Watched-folder automation + cash-text parser. Inbox default set to
  iCloud Drive/Bank Statements (`~/Library/Mobile Documents/com~apple~CloudDocs/Bank
  Statements`), configurable via BUDGET_INBOX_DIR; created with processed/ + failed/ on boot.
  Cash-text parser (the user's ` | ` format): amount-only required, embedded/trailing
  currency, loose category hint, date default today, country code, '#' comments, malformed
  line skipped not fatal; per-line currency routes to Cash (EUR)/Cash (SGD) via a new
  ParsedRow account_name_override; category_hint_text resolved loosely before rule fallback.
  FolderWatcher (watchdog observer thread, started in lifespan, stopped on shutdown): stable-
  size + non-zero settle check (handles iCloud placeholders / partial writes / .icloud / dot
  files), moves to processed/ or failed/+.reason.txt, startup catch-up scan. SSE event bus
  (/events) + native macOS osascript notifications; frontend Toaster subscribes, shows toasts,
  and invalidates queries live. Settings endpoint + page (shows watched folder, location,
  currencies). Tests: 5 cash parser + 6 watcher (77 backend); 21 frontend. Verified live:
  saved cash.txt to the real iCloud folder -> 3 txns imported + categorised automatically,
  file moved to processed/, table refreshed live via SSE. Detector: SSE kept pages from
  reaching network-idle (30s timeout) -> guarded EventSource behind !navigator.webdriver;
  then fixed a global skipped-heading issue (CardTitle now h2) and straggler (text-wrap:
  pretty on p). All pages 0 findings.
- **Task 8 — done.** OCBC PDF parser. pdfplumber word-coordinate parse of the RC4-encrypted
  (empty-password) statement. Column classification by right-edge x-band (withdrawal ~379,
  deposit ~464, balance ~560, tol 14); amount DIRECTION from the running-balance delta
  (authoritative). Table-region isolation: a transaction anchor needs a leading DD-MON date
  AND a balance-column amount, which excludes the page-2 code legend, repeated page headers,
  and footer/legal text; continuation lines kept only if short, in the description column, and
  noise-free. Rotated text (reg number + side legal, upright=False) and anything right of the
  balance column dropped. Year inference from the period with Dec->Jan rollover and after-
  period rows (01 AUG interest in a July statement). FX: CCY CONVERSION FEE row folded into
  the following DEBIT PURCHASE (across a page break too), fee stored on ParsedRow.fee_minor
  and added to the purchase amount so signed deltas still reconcile. Card DD/MM/YY date ->
  occurred_on, posting date -> posted_on. Merchant cleanup (strip type prefix, card prefix,
  trailing location letter). Registered in the pipeline. Synthetic reportlab fixtures (simple/
  fx-fee/page-break-fee/year-rollover). Tests: 8 OCBC parser incl. both REAL samples reconcile
  exactly (Jul 2,991.41->4,404.54 w/ 2 fees; Aug ->2,654.44 w/ 4 fees) + pipeline (85 backend).
  Verified live: both months imported (235 txns), dual-currency, clean merchants; detector 0.
  Fixed a reg-number merchant leak by dropping non-upright words. Note: COLL YOU TECHNOLOGI
  top-up currently shows as an expense; Task 9 detects it as a transfer.
- **Task 9 — done.** Transfers between own accounts + cash wallet. Added
  transfer_direction ('out'/'in') column + migration (amount_minor stays unsigned). Transfer
  service: keyword classify_kind (COLL YOU TECHNOLOGI, GRABPAY TOPUP, Apple Pay top-up,
  Revolut, currency exchange, ATM withdrawal) -> kind=transfer; book_atm_cash creates the
  matching Cash (<ccy>) deposit sharing a transfer_group_id; match_transfers links unpaired
  out/in legs across accounts by amount (exact, or EUR value within 3% cross-currency) and a
  +/-3 day window, flags unpaired legs unmatched_transfer. Wired into the import pipeline
  (classify at import, book ATM cash, skip categorisation for transfers; match_transfers after
  each file). Frontend: transactions table shows a 'transfer' badge and '-' category for
  transfers. Tests: 6 (classify/ATM-cash/same+cross-currency match/unmatched flag/real OCBC
  top-up) (91 backend); 21 frontend. Verified live: both OCBC months -> 5 transfers (2 YouTrip
  top-ups, 1 GrabPay, ATM withdrawal + auto Cash(SGD) deposit linked by group); top-ups with
  no imported counter-leg flagged for review; detector 0.
  - Note: Revolut *NNNN card-suffix mapping for top-ups is deferred to Task 10 (Revolut parsers).
- **Task 10 — done.** Revolut parsers (both PDF formats + CSV). User added a real EUR/GBP
  multi-transaction sample (samples/revolut.pdf, 3 pages, 36 txns) which drove a rewrite.
  Account-statement parser: coordinate-based (Money out ~378 / Money in ~455 / Balance ~556
  right edges, nearest-column within 40pt), amount DIRECTION from running-balance delta carried
  across pages (authoritative), multi-line To:/From: sub-lines, country hint from "(GB)",
  card suffix captured; stops at the "Reverted"/"Pending" section so reversals don't hit the
  balance. Consolidated "Custom Statement" parser: per-currency "Personal Account (CCY)"
  sections, signed Money in/out column, Category hint. CSV parser: header-validated
  (Completed Date/Description/Amount/Currency required), skips non-COMPLETED, fee folded.
  Currency from "<CCY> Statement"/symbol. Dedupe hint normalises From: sub-line AND includes
  the running balance (so same-day same-amount txns stay distinct) and is parser-source-
  agnostic -> cross-format dedupe (account vs consolidated vs CSV import once; whichever lands
  first wins, so CSV-before-PDF registry order gives CSV priority). Currency exchanges flagged
  transfer by Task 9 keywords. Synthetic reportlab fixtures. Tests: 7 Revolut (direction/
  reconcile/EUR country/consolidated/cross-format dedupe/CSV/real sample 36 rows reconciles)
  (98 backend). Verified live: revolut.pdf -> Revolut (GBP) account, 36 txns, GBP·EUR·SGD
  triple currency, same-day duplicates preserved, "Exchanged to BONK" = transfer; detector 0.
  Also made the import dedupe key parser-source-agnostic (account + row hint).
- **Task 11 — done.** Recurring expenses. recurring_templates + recurring_occurrences tables
  + migration. Service: generate_occurrences (monthly with day-of-month clamped to month
  length, or weekly by weekday; idempotent over a date range), match_all (links an expected
  occurrence to a spending tx within amount tolerance + grace-day window, one tx per
  occurrence, marks matched + records transaction_id), flag_overdue (past grace, unmatched),
  confirm_paid/mark_missed. Wired match_all into the import pipeline (after transfers) and the
  manual-create path (cash rent matches too). API: create (generates occurrences + matches),
  list with occurrences, delete, occurrence paid/missed. Frontend: Recurring page (template
  cards with occurrence schedule + status badges, Paid/Missed actions on overdue), create
  dialog (dropdowns for frequency/day/currency/category/account/grace). Tests: 12 (monthly/
  weekly generation, day clamping, idempotent, tolerance, grace window, no-double-match,
  overdue flag, API create/match/paid/missed) (110 backend); 21 frontend. Verified live:
  "Rent EUR 850, 1st, Jan-May" -> 5 expected; a EUR 850 payment on 2 Jan matched January,
  rest expected; detector 0.
- **Task 12 — done.** Budgets, emergency fund, analytics dashboard. budgets + savings_goals
  tables + migration. Analytics service with consistent counting rules (only expense+refund
  count; refunds subtract via a signed CASE; transfers/income/savings and is_excluded rows
  excluded; EUR+SGD from cached values): month total, spending by category (+ the month's
  budget), by country, base-vs-trips (home country vs rest), 12-week trend, top merchants,
  cash-vs-card. Budget service: upsert per category/month, copy-last-month. Emergency fund
  savings goal (backed by the seeded emergency category; never spending): target +
  contributions. Endpoints: /dashboard (typed response models so TS types are concrete),
  /budgets (+copy-last-month), /goals/emergency (get/contribute/target). Frontend: Dashboard
  page with a month selector, count-up headline (reduced-motion aware), category budget bars
  (Recharts, category colours) with over-budget warning, base-vs-trips bar, country donut,
  12-week line, top merchants, cash-vs-card, emergency progress; Goals page (contribute/set
  target). Tests: 10 analytics (counting rules/excluded/budget/base-vs-trips/country/cash-vs-
  card/top-merchants/copy/goal/dashboard API) (120 backend); 21 frontend. Verified live:
  imported OCBC Aug + Paris trip + food budget + emergency contribution -> dashboard shows
  EUR 3,252.62 total, base EUR 3,227.74 / trips EUR 24.88, food 58.50/200, emergency 120/500;
  detector 0 on dashboard + goals.
  - Note: Vite warns Recharts pushes the bundle >500kB gzip; fine for a local app, could be
    code-split later.
- **Task 13 — done.** Predictions: month-end forecast + semester runway. Forecast service
  (`app/forecast/service.py`): `forecast_month` projects each category to month-end from a
  variable run-rate (median daily spend over a 28-day window, needs >=10 days WITH spend,
  else falls back to the category budget) plus a recurring daily load, and flags over-budget
  categories; `semester_runway` projects the end-of-May balance from current balance +
  planned top-ups - projected spend, computes days/months remaining, a safety buffer, and a
  suggested monthly SGD transfer to stay above the buffer. Simple explainable stats, no ML.
  Endpoints: /forecast (typed response models), /runway (POST). Frontend: Dashboard forecast
  "Heads up" warning banner (projected over-budget categories) + month selector reuse; Runway
  page (balance/top-ups/buffer inputs, dropdown-first where constrained, auto-runs on mount,
  result card with last-until-May vs run-short state, projected-balance breakdown, suggested
  SGD transfer; count-up headline). Fixed the -EUR sign display on the projected ending line.
  Fixed 4 Impeccable low-contrast findings (warning "run short" title + danger negative/over-
  budget text) by switching to the darker oklch danger/warning foregrounds already used in
  imports/recurring status styles. Tests: 128 backend (forecast run-rate/fallback/recurring-
  load/over-budget/runway/transfer-suggestion), 21 frontend. Verified live: seeded over-budget
  Social + raised run-rate -> dashboard shows the forecast warning and over-budget banner,
  runway shows "You may run short before May" with the negative projected balance and an SGD
  transfer suggestion; detector 0 on / and /runway.
- **Task 14 — done.** Trip recommendations: destination cost indices + a Trip Planner page.
  Data sources: Eurostat `prc_ppp_ind` A0111 per-category price levels (accommodation,
  academic, food, transport, social) as the primary index, with the World Bank
  `PA.NUS.PRVT.PP` overall PPP conversion factor as the UK (GB) fallback where Eurostat has
  no coverage. Chosen approach: a bundled cost-index snapshot (`app/recommend/cost_index_snapshot.json`)
  seeded on startup into a new `cost_indices` cache table (migration `7585a432efb5`), with an
  optional live `/recommend/refresh` that re-seeds (fetch/cache hook in place, gated behind
  `BUDGET_RECOMMEND_ALLOW_NETWORK`, default off). Resolution (`app/recommend/cost_index.py`)
  degrades gracefully and never raises: exact cached row -> network fetch-on-miss (when
  allowed) -> latest cached -> bundled snapshot default, so recommendations work fully
  offline with no runtime network fetch on page load. Recommendation service
  (`app/recommend/service.py`) blends the user's past-trip per-category spend with the
  destination baseline using weight `w = history_days / (history_days + 7)` (no history =>
  pure baseline), scaled by a bundled intra-country city multiplier, and reports the index
  source used (`eurostat` | `worldbank`). Typed endpoints: POST /recommend/trip, GET
  /recommend/destinations, POST /recommend/refresh (Pydantic response models only). Frontend:
  dropdown-first Trip Planner page (`pages/trip-planner-page.tsx`) — destination + trip-length
  + optional-month Selects, mutation-driven result card with count-up headline, per-category
  breakdown (total + per-day) and an index-source note, plus a graceful "couldn't build a
  recommendation" error path. Tests: 139 backend (cost-index resolution/offline fallback/
  snapshot seeding, blend weight + recommendation, endpoints), 23 frontend. Verified live on a
  fresh DB (startup migrations ran through `7585a432efb5`, 101 indices seeded): London 3
  nights = €492.41 resolving to World Bank (UK fallback), Lisbon 3 nights = €289.32 resolving
  to Eurostat per-category, offline-fallback path serving entirely from the bundled snapshot
  with network off; detector 0 on /trip-planner.
- **Task 15 — done.** Journey report export: a keepsake PDF plus CSV/JSON backups that
  survive a DB wipe. Backend (`app/report/`): a read-only report service that REUSES
  `app/analytics/service.py` so every total reconciles with the dashboard — `assemble()`
  runs the existing analytics helpers (month_total, spending_by_category/country,
  base_vs_trips, cash_vs_card, top_merchants) over a resolved window and per non-base
  LocationPeriod for per-trip cards; income/transfers use the same signed pattern
  (transfers reported as excluded, not counted), refunds netted. Chosen renderer:
  reportlab platypus (`SimpleDocTemplate`, A4) with reportlab VECTOR graphics charts
  (`VerticalBarChart` by category, `Pie` by country, `HorizontalLineChart` monthly spend)
  embedded as `Drawing`s, and bundled Vera TTFs (`reportlab/fonts/Vera*.ttf`) embedded via
  `pdfmetrics` — deterministic (visible generated-on text derived from data, fixed PDF
  title/author, no wall-clock in metadata) and makes NO network calls at render time; the
  raster backend `renderPM` (needs rlPyCairo, not installed) is avoided by staying vector.
  reportlab moved from the dev `[dependency-groups]` to runtime `[project]` dependencies
  (>=4.2, `uv.lock` updated) — trade-off: a heavier default install, accepted because PDF
  export is now a shipped runtime feature rather than a test-only fixture dependency.
  Endpoints: typed GET `/report/preview` (`ReportPreviewOut`), POST `/report/zip` and
  `/report/pdf` returning binary attachments with a `journey-report-<slug>-<date>` filename;
  the zip bundles exactly `report.pdf` + `transactions.csv` + `report.json`. NO migration
  was added — the feature reads existing tables only and writes nothing. Frontend: a
  dropdown-first Export/Report Card on the Settings page (`features/report/report-export.tsx`)
  — a scope Select (Whole trip default / Date range / Single trip), a trip Select revealed
  for single-trip scope (non-base locations), date pickers for a range, a live scope summary
  (date span, transaction count, dual EUR+SGD total that reconciles with the dashboard) via
  `useReportPreview`, primary ".zip" + secondary "PDF only" download buttons wired to
  `useDownloadReport` (raw-fetch blob download via an object-URL anchor using the
  Content-Disposition filename, mirroring `uploadImport`), a "snapshot — safe to prune"
  note, and loading/empty/error states; status text reuses the darker-oklch WCAG-AA
  danger/warning foregrounds. The typed TS client (`src/api/schema.ts`, gitignored) was
  regenerated against the live backend so report models are concrete types. Tests: 150
  backend (139 existing + 11 in `tests/test_report.py`: reconciliation, empty-range,
  single-trip scope, valid `%PDF`/charts/sections, zip contents, endpoint content-type, no
  mutation), 26 frontend (23 existing + 3 in `report-export.test.tsx`: three scope options,
  single-trip reveals the trip selector, download enabled once a preview loads). Verified
  live on a fresh DB (revolut + consolidated statements imported, a Paris trip added):
  whole-trip report downloaded from Settings as `journey-report-ie-2026-12-19.zip`
  containing report.pdf + transactions.csv + report.json; the PDF is a valid non-empty
  5-page file with embedded Vera fonts and the expected sections (Totals, Spending by
  category bar chart, Spending by country pie, Trips, Monthly spend); report total
  €3,285.86 / S$4,788.31 reconciled exactly with the live dashboard preview; no data
  mutated (tx/location counts unchanged, no backups written); detector 0 on /settings.
- **Trip profiles + editable categories + import/runway UX — done.** Added a persisted
  active `TripProfile` scope to `transactions`, `location_periods`, `import_files`, `budgets`,
  `savings_goals`, `recurring_templates`, and `recurring_occurrences`. `fx_rates`,
  `cost_indices`, `categories`, `category_rules`, and `accounts` remain shared. Profile
  endpoints now list/create/edit/activate profiles; Settings reads the active profile, and
  changing its watched folder or activating another profile restarts the folder watcher.
  Shared categories support create/rename/recolour/reorder and rule CRUD; Income, Transfer,
  Uncategorised, and Emergency categories cannot be deleted. Frontend adds profile editing
  and quick switching, a category/rule editor, moves statement upload/history into an Import
  sheet on Transactions, removes the Imports route/sidebar item, and lets the user choose a
  Runway target date (defaulting to the latest non-base trip end, else 31 May 2027). The
  generated TypeScript schema was regenerated for these APIs and remains gitignored. Tests:
  backend `163 passed, 5 skipped`; frontend `33 passed`; `npx tsc --noEmit` and production
  build pass (existing Recharts chunk-size warning). Verified live on Transactions, Runway,
  and Settings; Impeccable detector returned `[]` for all three routes.
- Task 16 complete: presentation-only Field Ledger redesign with the user-selected
  Blue hour palette, shared OKLCH tokens, locally bundled Source Sans 3/Source Serif 4,
  consistent page/control styling, and reduced-motion-aware reveals. All nine routes
  were verified in light and dark at 1440, 1024, 390, and 320px with no page overflow
  or console errors; Impeccable detector returned `[]` for every route at those
  viewports. Frontend tests: `33 passed`; production build passes (existing Recharts
  chunk-size warning). Task 17 (hardening, polish, and end-to-end verification) is next.
