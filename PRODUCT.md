# Product: Exchange Budget Tracker

## Who it's for
One person: a university student on a Dublin exchange semester (January–May 2027).
Not multi-user, not a commercial product. Privacy matters: all data stays on the
student's own Mac.

## The job it does
Pull money activity from three banks (OCBC in SGD, Revolut and YouTrip in
multiple currencies) plus cash spending into one place, then answer four
questions the student actually asks:

1. **Where did my money go?** Spending by category, by country, by trip.
2. **Am I on track this month?** Budgets vs actuals, with an early warning before
   a category blows its budget.
3. **Will my money last until May?** A runway that says how much to transfer from
   the Singapore bank each month.
4. **How much should I set aside for a trip?** A recommended range for a new trip,
   based on past trips and the destination's cost level.

## Key tasks, in order of how often they happen
- **Log a cash expense** (daily, often on a phone-sized screen). Must be two or
  three taps. This is the single most frequent action.
- **Review flagged transactions** (every few days, after an import). Fast,
  keyboard-driven triage of the few transactions the importer was unsure about.
- **Check the dashboard** (weekly). Glanceable; the important numbers first.
- **Plan a trip** (a few times a semester). Pick a destination and dates, get a
  budget range, optionally turn it into a tracked trip.
- **Set up recurring costs and budgets** (once, at the start; edited rarely).

## What good looks like
- Numbers are always shown in both EUR and SGD so the student never has to do
  currency maths in their head.
- Dublin-base spending is clearly separated from trip spending.
- The student is never asked to categorise everything by hand; the app learns.
- Nothing silently guesses wrong: when the app is unsure, it asks in the review
  inbox instead of hiding the uncertainty.

## Explicitly out of scope (for now)
- Multiple users or accounts/login.
- Connecting directly to banks. Import from statements only, by choice.
- Investments, tax, or anything beyond day-to-day spending and saving.
