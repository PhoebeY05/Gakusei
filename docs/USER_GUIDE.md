# User Guide — Travel & Exchange Budget Tracker

A local-only budgeting app for a multi-month trip or exchange abroad. It pulls bank and
multi-currency wallet statements, manual cash entries, and a plain-text cash log into one
place, keeps base-country spending separate from trip spending, and shows analytics,
month-end forecasts, and a trip-money runway.

The guide follows the order you'll actually use the app: set it up, get your money in, keep
it accurate, then understand your spending.

---

# Part 1 — Set up

## Getting started

### Running the app
- `make dev` starts the app, bound to localhost only. There is no login and nothing leaves
  your machine.
- Your data lives in a local database that is backed up daily and before every update.

### Trip profiles (Settings)
A default profile is active when you first open the app. Create profiles in Settings and
switch between them from Settings or the selector in the header. Each profile has its own
transactions, trips, import history, budgets, savings goals, recurring costs, and settings:
- **Profile name** and **watched folder**.
- **Start and end dates** — the dashboard lists every month touched by this trip,
  including partial months. It opens on the current month when that is within the trip,
  otherwise the nearest trip month. Leave both dates empty to use the current month.
- **Home country** and **timezone** — the default location; trips override it.
- **Primary and secondary currencies** — shown side by side throughout the app.

Accounts, categories, category rules, exchange rates, and destination cost data are shared
between profiles. Categories and their automatic rules can be added, renamed, recoloured,
reordered, and managed from Settings. System categories and the Emergency fund category are
protected from deletion.

### Dropdown-first input
Anywhere a value comes from a fixed set — currency, country, city, month, day, category,
account, timezone, recurrence frequency — the form uses a dropdown. Free text is reserved
for open fields like merchant and notes, which keeps typos from becoming bad data.
Date fields also offer a calendar with month/year navigation, Today, and Clear for
optional dates. You can type a date directly or open the calendar with Alt+Down;
Escape closes it and returns focus to the field.

## Accounts

An account is a bank account or wallet, each with its own currency. Cash is an account too,
one per currency (for example Cash EUR and Cash SGD), so cash spending works like any other
account. Add the accounts you use for the trip.

## Money and currency

### What it does
Every amount is shown in both your spending currency and your home currency at once, with
the exchange rate used and where it came from. Reports stay stable over time.

### How it works
- Amounts are stored exactly (as whole cents plus a currency code), so there is no rounding
  drift.
- Each transaction keeps its converted values together with the rate and the rate's source,
  so a report you generate months later shows the same numbers it showed on the day.
- The rate is chosen in this order:
  1. **Statement rate** — if the bank's statement shows the rate it actually applied, that is
     used.
  2. **ECB daily rate**, fetched once and cached. Weekends and holidays use the previous
     business day's rate, which is how the ECB publishes.
  3. **Latest cached rate** at or before the date, used when offline and marked as cached so
     you know it is approximate.
- Conversions between two non-euro currencies go via the euro. An amount already in one of
  your currencies keeps that value exactly, so it never drifts by a cent.
- Hover any amount to see the original value, the converted values, and the rate and source.

## Locations and trips

### What it does
Keeps "life at base" spending separate from travel. You define your base country once, add
trips for the places you visit, and every transaction is tagged with the country you were in,
so the dashboard can split base vs trips and break spending down by country.

### How it works
- A trip has a start and end time, each in its own timezone. Your base country covers the
  whole period; trips override the base for their dates. Trips can't overlap each other; a
  trip during your base period simply takes precedence.
- How a transaction is tagged depends on how precisely its time is known:
  - **With a time** → the country you were in at that exact moment (a trip beats the base).
  - **Date only** (common for card postings) → the country for that whole day. If the day
    sits entirely in one country, that country is used. If the day straddles a border, such
    as a travel day, it is tagged with the country you left from and sent to the review inbox
    so you can confirm it.
- If a statement includes its own country and it disagrees with the tag, the transaction goes
  to the review inbox rather than being changed silently.
- A country you set by hand always wins and is kept even when you edit trips.

On the **Trips page** you see a timeline of your base and trips and can create, edit, or
delete trips (the base can't be deleted).

---

# Part 2 — Get your money in

There are three ways transactions get into the app: importing statements, having a watched
folder import them for you, and entering cash by hand.

## Importing statements

### What it does
Drop statements in and the app parses, de-duplicates, converts, tags, categorises, and files
them, surfacing only the few transactions it is unsure about.

### Supported statements
- **OCBC FRANK PDF** — handles multi-line descriptions, year roll-over across a December/
  January boundary, and foreign-exchange fee rows folded into the purchase they belong to.
- **YouTrip PDF** — one PDF per wallet currency; reads the time and the country from each card
  record.
- **Revolut** — both PDF formats (per-account statement and the consolidated "Custom
  Statement") and CSV export. A transaction that appears in more than one format is imported
  only once.

### How importing works
Each file is parsed, then its balances are checked: the opening balance plus all the
movements must equal the closing balance. If they don't add up, the whole file is rejected
with a reason instead of importing half-correct data. Identical files and identical
transactions are skipped, so re-importing the same statement, or the same transaction from a
second format, adds nothing. If a single row can't be read, it is skipped and reported while
the rest of the file still imports.

On the **Transactions page**, choose **Import** to open the upload panel. It shows each file's
status, imported/duplicate/skipped counts, warnings, and recent import history.

## Automatic watched folder

### What it does
Save a statement or cash file into one folder and it imports by itself within seconds, with a
notification — no manual upload.

### How it works
- The app watches the active profile's inbox folder (editable in Settings; the default is an
  iCloud Drive "Bank Statements" folder) and waits for a file to finish writing before
  importing it, which handles partial writes and iCloud placeholders. Switching profiles
  also switches the watched folder.
- After import the file is moved to a `processed` folder, or to a `failed` folder with a short
  text file explaining why.
- On startup the app scans for anything added while it was closed, so nothing is missed.
- Imports, failures, and new review items raise a desktop notification and an in-app message,
  and the screen refreshes itself.

## Manual cash entry

### Quick-add
A floating button (or **⌘K**) opens a quick-add sheet defaulting to your display currency,
today, and a cash account. Use it for a coffee or a bus fare you paid in cash.

### Cash-text log
You can also record cash by dropping a text file into the watched folder — handy for jotting
expenses in a phone note without opening the app.
- The app watches for a running `cash.txt` and any `*.cash.txt` file. Lines it has already
  imported are skipped, so you can keep appending to `cash.txt` safely.
- Put one expense per line, with fields separated by ` | `. Only the amount is required; the
  rest are optional, left to right:
  `amount | category | merchant/note | date | country | currency`
- The amount can include a currency (`30 EUR`, `18.90 sgd`); otherwise it uses your display
  currency. The category is matched to your category names; anything unknown or blank goes to
  the review inbox. The date defaults to the day of import (`YYYY-MM-DD` or `DD/MM/YYYY` to
  set it); the country defaults to that day's location (a two-letter code to set it). Blank
  lines and lines starting with `#` are ignored. A line that can't be read is reported and
  skipped while the rest import.
- A reference template lives at `docs/cash-format.txt`.

---

# Part 3 — Keep it accurate

The app cleans up your data as it comes in: it keeps transfers out of your spending, sorts
transactions into categories, and tracks repeating costs. Anything it's unsure about waits
for you in the review inbox.

## Transfers between your own accounts

Moving money between your own accounts is not spending, and the app detects it so it doesn't
inflate your totals.
- Top-ups, currency exchanges, and ATM withdrawals are recognised as transfers when imported,
  excluded from spending, and left uncategorised.
- An ATM withdrawal automatically creates the matching deposit into the right cash wallet, and
  the two are linked.
- After each import the app links an outgoing amount in one account to the matching incoming
  amount in another when the amounts match (exactly, or within 3% for a cross-currency move)
  and the dates are within three days of each other.
- If only one side of a transfer was imported, it goes to the review inbox so you can confirm
  or add the other side.

Transfers show a "transfer" badge in the transactions table and have no category.

## Categorisation

### What it does
Transactions are sorted into categories automatically. You correct the occasional mistake
with one keypress, and that correction sticks for similar transactions in the future.

### How it works
- The app matches each transaction's merchant against a set of rules (for example common
  supermarkets to Food, transit operators to Transport). Rules you create take precedence
  over the built-in starter rules.
- If nothing matches, the transaction is left uncategorised and sent to the review inbox.
- When you assign a category in the review inbox, the app can create a rule from that merchant
  and apply it to other matching transactions, so one correction fixes both past and future
  ones.
- In **Settings → Categories & rules**, you can manage shared categories and rules directly.
  Rule category and match type are selected from dropdowns.

## Recurring expenses

### What it does
Tracks rent, subscriptions, and other repeating costs: you see what's due, confirm what's
been paid (including cash), and get warned about anything that looks missed.

### How it works
- You set up a template with the amount, category, account, how often it repeats (monthly or
  weekly), the day, a start and end date, how much the amount may vary, and a grace period.
  The app then lays out the expected payments across those dates. For a monthly template, a
  day like the 31st is moved to the last day of shorter months.
- When a matching payment is imported or entered, it is linked to the expected payment, as
  long as it is within the allowed amount range and grace period. Each expected payment links
  to one transaction, and a linked payment isn't counted twice.
- If an expected payment passes its grace period with nothing matching, it is flagged overdue
  and shown in the review inbox, where you can confirm you paid it (for example in cash) or
  mark it missed.

The **Recurring page** shows each template with its schedule and status (upcoming, paid, or
overdue), with Paid and Missed actions on overdue items.

## The review inbox

Only transactions the app is unsure about land here, each with a reason: uncertain category,
uncertain country, a statement-country mismatch, a possible duplicate, a one-sided transfer,
an overdue recurring expense, or a parsing warning.

It is keyboard-first:
- `j` / `k` — move between items
- `1`–`9` — assign a category
- `c` — set the country
- `x` — dismiss / accept as-is
- `?` — show the shortcut help

A sidebar badge shows how many items are waiting.

---

# Part 4 — Understand your spending

## Budgets, emergency fund, and the dashboard

### What it does
Set a monthly budget per category, track progress, keep an emergency-fund savings goal, and
see where your money is going across the trip.

### What counts as spending
Only expenses and refunds count as spending, and refunds subtract. Transfers, income, savings
contributions, and anything you've marked excluded are left out of spending totals. Every
total is shown in both your display and home currency.

### Budgets
- Set a budget per category per month, in your budget currency.
- **Copy last month** carries a month's budgets forward so you don't re-enter them.
- A category over its budget is highlighted.

### Emergency fund
The emergency fund is a savings goal, not a spending category. Contributions move toward a
target and are never counted as spending.

### The dashboard
- Month total.
- Spending by category against budget, with over-budget warnings.
- Base vs trips split.
- Spending by country, a 12-week trend, top merchants, and cash vs card.
- Emergency-fund progress.
- A forecast "Heads up" banner for categories heading over budget (see Predictions below).

## Predictions — month-end forecast and runway

### Month-end forecast
For each category the app estimates where you'll finish the month:
- It takes your recent daily spending — the typical day over the last four weeks, so one big
  day doesn't skew it — and projects it across the days left in the month.
- Early in the trip, before there's enough spending history, it uses your budget as the
  estimate instead.
- It adds any recurring costs still due this month.
- Categories heading past their budget are flagged on the dashboard "Heads up" banner.

### Trip-money runway
The **Runway page** answers "will my money last, and how much should I top up?"
- You enter your current balance, any planned top-ups, and a safety buffer you want to stay
  above.
- Choose a target date; it defaults to the latest dated trip end, or 31 May 2027 when there
  is no dated trip. The app projects your balance to that date (current balance plus top-ups,
  minus projected spending) and tells you whether you're set or may run short.
- In the balance bar, stripes mark projected spending and the solid segment marks what
  remains. It is green above your safety buffer, amber below it, and red marks an unfunded
  shortfall.
- If you might run short, it suggests a regular top-up from your home currency, sized to keep
  you above your buffer until the end of the trip at the current exchange rate.

## Trips — track travel and plan a budget

The **Trips page** keeps your home base and dated trips together. Choose **Plan a
trip** there to switch to the budget planner without leaving the page.
- Pick a destination city from the dropdown and how many nights you'll stay.
- The app estimates a per-category budget by blending two things: your own past trip
  spending, and a cost index for that destination. The more history you have, the more it
  leans on your own numbers; with little or no history it leans on the cost index.
- The cost index comes from European price-level data, with a fallback source for the UK,
  adjusted by a per-city multiplier. The result shows which source was used.
- You get a total plus a per-category breakdown so you can see where the money goes.

## Journey report — a keepsake you can keep forever

The **Export / Report section in Settings** produces a self-contained report of your trip,
meant to be kept and read on its own — so the key numbers survive even after you clear the
database to free up space.
- **Scope.** Whole trip by default, or narrow it to a date range or a single trip (useful for
  taking a partial report before pruning old data).
- **What you get.** A single `.zip` named `journey-report-<trip>-<date>.zip` containing three
  files: a readable PDF (the keepsake), a CSV, and a JSON (the machine-readable backup). You
  can also download the PDF on its own.
- **Inside the PDF.** Your totals (by category, base country vs trips, by country, cash vs
  card, income, savings), per-trip cards, highlights (biggest expenses, top merchants, busiest
  days), budget-vs-actual, and the key charts as images — all in both currencies, so it reads
  correctly offline in any PDF viewer with no app needed.
- **Read-only.** Generating a report never changes or deletes anything. Clearing the database
  is always a separate, deliberate step you take yourself.

---

# Reference

## Privacy and safety

- **Local-only.** The app runs on your machine, has no login, and stores everything in a local
  database. The only thing it fetches online is exchange rates, which are then cached;
  destination cost indices ship bundled with the app, so the trip planner and reports work
  fully offline.
- **No cloud parsing.** Statements are read on your machine, so statement data never leaves it.
- **Backups.** Your data is backed up daily and before every update. Sample statements, the
  database, and backups are kept out of version control.
- **Passwords.** If a bank sends a password-protected PDF, the password is stored in the
  operating system's keychain, not in the app's files.

## Feature-to-use-case quick reference

| I want to… | Use |
| --- | --- |
| Add a cash expense fast | Quick-add (⌘K) |
| Record cash without opening the app | Drop a `cash.txt` line in the watched folder |
| Import a bank/wallet statement | Drop it in the active profile's watched folder, or choose Import on Transactions |
| Keep travel spending separate | Define trips on the Trips page |
| Stop a transfer counting as spending | It's auto-detected; fix one-sided ones in the inbox |
| Fix a wrong category for good | Correct it in the review inbox |
| Manage categories and automatic rules | Settings → Categories & rules |
| Track rent/subscriptions | Add a recurring template |
| Set and track budgets | Budgets on the dashboard; copy last month |
| Save toward an emergency fund | Emergency fund goal |
| See where money goes | Dashboard: category, country, base vs trips, trend |
| Know if I'll overspend this month | Forecast "Heads up" banner |
| Know how much to transfer from home by a chosen date | Runway page |
| Budget a new destination before I go | Trips → Plan a trip |
| Keep a copy of my trip after clearing data | Journey report (Settings → Export / Report) |

New categories are added one at a time in Settings, with a name and a color chosen
from swatches or the custom color picker. Custom colors also appear in charts and
transaction category tiles.
