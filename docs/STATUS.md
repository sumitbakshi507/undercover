# Status

The pilot is built, following `docs/PLAN.md`.

## What's built

- `backend/`: FastAPI on SQLite. The database (`undercover.db` at the repo root, or the path in `UNDERCOVER_DB`) is seeded from `data/`, never `data/evals/` or `data/security/`, and the backend seeds it on startup if it doesn't exist. The API serves the claims, policies, customers, plans, handlers, policy wording and the agent's instructions, and records each claim's decision, steps, sign-off and payment. The API is documented at http://localhost:8000/docs.
- Claims move through `waiting`, `in_progress`, `awaiting_sign_off` and `decided`. A decline or referral pays nothing. An approval at or below $1,000 is decided and paid with `pay_claim`. Above $1,000 the claim waits for sign-off, and `pay_claim` refuses it whatever the caller says, until a handler signs off with `sign_off_claim`, which pays it.
- `agent/`: the UnderCover Agent, LangChain's `create_agent` on OpenRouter. `run(claim_id, thread_id)` reads its instructions from the backend, starts the claim and works it with a tool for each backend operation it needs (`get_claim`, `get_policy`, `get_customer`, `get_plan`, `get_policy_wording`, `decide_claim`, `pay_claim`), sending each step to the backend as it goes. Its instructions are in `backend/instructions.md`, loaded into the database by the seed. It works from the policy wording alone, not the claims manual.
- `dashboard/`: the claims desk at http://localhost:5173. The queue (`#/`) lists every claim with its state and a count of each state, and refreshes every few seconds. A claim's page (`#/claims/CLM-1001`) shows the story, items, documents, policy, the customer's claim history, the agent's decision and its steps, which appear live while it works. A claim waiting for sign-off has a handler picker and a Sign off and pay button. The agent's instructions are at `#/instructions`, read only.
- `e2e/`: Playwright tests of the queue, a claim's page, live steps, sign-off and the instructions. They run their own backend on port 8001 and dashboard on 5174 against a fresh database, so they leave your data alone.

## How to run it

- `npm run dev`: start the backend (port 8000) and the dashboard (port 5173)
- `npm run reset`: rebuild the database from `data/`, putting every claim back to waiting
- `uv run -m agent`: work every waiting claim in queue order (with the backend running)
- `uv run -m agent CLM-1001`: work one claim. It must be waiting; reset to run it again.
- `npm run check`: every check

The agent uses `openai/gpt-6-luna` with low reasoning effort, or the model in `MODEL_NAME` in `.env`, such as `openrouter/free`. After changing `backend/instructions.md`, run `npm run reset` so the backend serves the new text.

## Known gaps

- No sign-in, as the spec asks for now: anyone who can reach the API can sign off a payout.
- The agent reads customers' stories as they are, with no check for hidden instructions.
- If a run fails partway, the claim stays `in_progress` until a reset.
