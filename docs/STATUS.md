# Status

The pilot is being built in phases, following `docs/PLAN.md`.

## Built so far

- `backend/`: SQLite database seeded from `data/` (never `data/evals/` or `data/security/`), and `GET /api/health`. The backend seeds the database on startup if it doesn't exist.
- `agent/`: the entry point `run(claim_id, thread_id)`, with one tool that calls the health route
- `dashboard/`: one page that shows whether the backend is up
- `e2e/`: one test of that page

## Commands

- `npm run dev`: start the backend and the dashboard
- `uv run -m backend.seed`: rebuild the database from `data/`, putting every claim back to waiting
- `npm run check`: every check
