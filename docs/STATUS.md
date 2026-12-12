# Status

The pilot is being built in phases, following `docs/PLAN.md`.

## Built so far

- `backend/`: FastAPI on a SQLite database seeded from `data/` (never `data/evals/` or `data/security/`). The backend seeds the database on startup if it doesn't exist. Its API serves the claims, policies, customers, plans, handlers, policy wording and agent instructions, and runs each claim through `waiting`, `in_progress`, `awaiting_sign_off` and `decided`. `pay_claim` refuses a payout over $1,000 until a handler has signed off with `sign_off_claim`, which pays it. The API is documented at http://localhost:8000/docs.
- `agent/`: the entry point `run(claim_id, thread_id)`, with one tool that calls the health route
- `dashboard/`: one page that shows whether the backend is up
- `e2e/`: one test of that page

## Commands

- `npm run dev`: start the backend and the dashboard
- `uv run -m backend.seed`: rebuild the database from `data/`, putting every claim back to waiting
- `npm run check`: every check
