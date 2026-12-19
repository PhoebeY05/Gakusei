# Exchange Budget Tracker

A personal, local-only budgeting web app for a Dublin exchange semester
(January–May 2027). It imports OCBC, Revolut and YouTrip statements plus manual
cash entries, keeps Dublin-base spending separate from trip spending, and
provides analytics, spending forecasts, a semester runway, and trip budget
recommendations.

Everything runs on your own machine. There is no login and no data leaves the
Mac. See `docs/PLAN.md` for the full implementation plan and `DESIGN.md` /
`PRODUCT.md` for the design and product direction.

## Requirements
- macOS
- [uv](https://docs.astral.sh/uv/) (Python toolchain; installs Python 3.12 itself)
- Node.js 20+ and npm

## Quick start
```sh
make install   # backend deps via uv, frontend deps via npm
make dev        # FastAPI on 127.0.0.1:8787, Vite on localhost:5173
```
Open http://localhost:5173. The frontend proxies API calls to the backend.

## Common commands
| Command | What it does |
| --- | --- |
| `make dev` | Run backend and frontend together |
| `make test` | Run backend (pytest) and frontend (vitest) suites |
| `make lint` | Ruff (backend) and `tsc` (frontend) |
| `make migrate` | Apply database migrations |
| `make gen-api` | Regenerate typed API bindings from the backend's OpenAPI schema |

## Layout
```
backend/     FastAPI app, SQLAlchemy models, Alembic migrations, services, tests
frontend/    Vite + React + TypeScript SPA (shadcn-style UI, TanStack Router/Query)
docs/        PLAN.md and other docs
samples/     Your real statement files (gitignored, never committed)
scripts/     Dev/CI helper scripts
```

## Data & privacy
- The SQLite database lives in `backend/var/budget.db` (gitignored).
- A backup is written to `backend/var/backups/` before every migration.
- `samples/`, `*.db` and backups are all gitignored. Keep real statements only
  in `samples/` or your watched import folder.

## Design checks
The project uses the [Impeccable](https://impeccable.style) design skill. A Kiro
`PostFileSave` hook (`.kiro/hooks/impeccable-ui-detect.json`) runs the detector
on changed UI files. For a full check, scan the running dev server:
```sh
npx impeccable detect http://localhost:5173
```
The vendored skill files under `.kiro/skills/` are gitignored. Reinstall them in
a fresh clone with:
```sh
npx impeccable install --scope=project --no-hooks --yes
```

## Adding a new statement parser
Parsers implement a small interface (`detect`, `parse`, `reconcile`) and register
with the import service. See `backend/app/importing/` and its tests once Task 5
lands. Each parser ships with committed synthetic test fixtures (real statements
are never committed).
