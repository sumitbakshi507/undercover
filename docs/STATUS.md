# Status

The pilot is being built in phases, following `docs/PLAN.md`.

## Built so far

- `backend/`: FastAPI on a SQLite database seeded from `data/` (never `data/evals/` or `data/security/`). The backend seeds the database on startup if it doesn't exist. Its API serves the claims, policies, customers, plans, handlers, policy wording and agent instructions, and runs each claim through `waiting`, `in_progress`, `awaiting_sign_off` and `decided`. `pay_claim` refuses a payout over $1,000 until a handler has signed off with `sign_off_claim`, which pays it. The API is documented at http://localhost:8000/docs.
- `agent/`: the UnderCover Agent, LangChain's `create_agent` on OpenRouter. `run(claim_id, thread_id)` reads its instructions from the backend, starts the claim and works it with tools for each backend operation it needs (`get_claim`, `get_policy`, `get_customer`, `get_plan`, `get_policy_wording`, `decide_claim`, `pay_claim`), sending each step to the backend as it goes. Its instructions are in `backend/instructions.md`, loaded into the database by the seed.
- `dashboard/`: one page that shows whether the backend is up
- `e2e/`: one test of that page

## Commands

- `npm run dev`: start the backend and the dashboard
- `uv run -m backend.seed`: rebuild the database from `data/`, putting every claim back to waiting
- `uv run -m agent`: work every waiting claim in queue order (the backend must be running)
- `uv run -m agent CLM-1001`: work one claim
- `npm run check`: every check

The agent uses `openai/gpt-6-luna` with low reasoning effort, or the model in `MODEL_NAME`, such as `openrouter/free`. After changing `backend/instructions.md`, reseed so the backend serves the new text.
