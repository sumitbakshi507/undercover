# Plan: the claims pilot

This plan builds the pilot in `docs/SPEC.md` on the skeleton described in `docs/STATUS.md`, with the stack in `docs/TECH_STACK.md`. It has six phases. Each one leaves the product working and every check green, and each builds on the one before.

## The shape of it

```
dashboard (React)  ──>  backend (FastAPI + SQLite)  <──  agent (create_agent on OpenRouter)
                          ^
                          └── seeded from data/ (never data/evals/ or data/security/)
```

- **The backend is the single source of truth.** It holds the claims, policies, customers, plans, policy wording and the agent's instructions in SQLite, and it enforces the rules. The agent and the dashboard are both clients of its API.
- **The sign-off rule lives in the backend, not in the prompt.** The spec says the system must block a payment over $1,000 until a handler signs off, "even if the agent tries to pay". A prompt can be ignored; an API check cannot. So `pay_claim` refuses an over-limit payment that has no sign-off, whatever the caller says.
- **The agent only sees what the API gives it.** It has a tool for each backend operation it needs and nothing else: no file access, so it cannot reach `data/evals/`.
- **The agent's progress is stored as steps.** As the agent runs, it posts each step (a tool call, a tool result, its final answer) to the backend. The dashboard polls for steps, so the team can watch a claim being worked. This keeps the agent's only link to the world the API, and needs no websockets.

## Claim states

The spec names four states. The seed data marks every claim `open`, which loads as `waiting`.

| State | Meaning | How a claim gets there |
|---|---|---|
| `waiting` | In the queue, not yet started | Seeded |
| `in_progress` | The agent is working it | `start_claim` |
| `awaiting_sign_off` | Approved with a payout over $1,000; payment held | `decide_claim` with approve and payout > limit |
| `decided` | Declined, referred, or approved within the limit or signed off | `decide_claim` or `sign_off_claim` |

A decision records: `decision` (approve, decline or refer), `payout`, `reason` (two or three sentences), `policy_section` (such as "Section 3. Trip Delay"), and whether and when it was paid and who signed it off.

## The API

Every operation has an `operation_id`, a one-line docstring and no optional inputs, as `docs/TECH_STACK.md` requires.

| Method and path | `operation_id` | Used by |
|---|---|---|
| `GET /api/health` | `health` | dashboard, tests |
| `GET /api/claims` | `list_claims` | dashboard, agent CLI |
| `GET /api/claims/{claim_id}` | `get_claim` | dashboard, agent |
| `GET /api/policies/{policy_id}` | `get_policy` | dashboard, agent |
| `GET /api/customers/{customer_id}` | `get_customer` | dashboard, agent (for claim history) |
| `GET /api/plans/{plan}` | `get_plan` | agent |
| `GET /api/policy-wording` | `get_policy_wording` | agent |
| `GET /api/instructions` | `get_instructions` | agent, dashboard |
| `GET /api/handlers` | `list_handlers` | dashboard |
| `POST /api/claims/{claim_id}/start` | `start_claim` | agent |
| `GET /api/claims/{claim_id}/steps` | `list_steps` | dashboard |
| `POST /api/claims/{claim_id}/steps` | `add_step` | agent |
| `POST /api/claims/{claim_id}/decision` | `decide_claim` | agent |
| `POST /api/claims/{claim_id}/pay` | `pay_claim` | agent |
| `POST /api/claims/{claim_id}/sign-off` | `sign_off_claim` | dashboard |

`get_plan` returns the plan's limits together with the add-ons, since the add-ons' effects (such as the Electronics Plus limit) matter to the payout. Errors are plain HTTP: 404 for an unknown id, 409 for an operation the claim's state does not allow.

---

## Phase 1: the data in SQLite

**What it builds.** `backend/db.py` creates the SQLite database and loads it from `data/`: `claims.json`, `policies.json`, `customers.json`, `plans.json`, `handlers.json`, `company.json` and `policy_wording.md`, plus the agent's instructions from `backend/instructions.md` (a placeholder until Phase 3). Each record is stored as its JSON in a table keyed by its id, with the claim's state, decision and steps in their own columns and tables. This keeps the schema small while the data's shape is still settling. The database file is `undercover.db` at the repo root (already ignored by `.gitignore`), or the path in `UNDERCOVER_DB`, which tests point at a temporary file. The backend creates and seeds the database on startup if it does not exist, and `uv run -m backend.seed` rebuilds it from scratch, which is how you put the queue back to the start.

**Why this approach.** Loading the JSON as is means the agent sees the records exactly as the business wrote them, and a reset is one command. The loader names each file it reads, so `data/evals/` and `data/security/` can never slip in.

**Success criteria**

- [x] `uv run -m backend.seed` creates `undercover.db` and prints the counts: 25 claims, the policies, the customers, 3 plans, 3 handlers.
- [x] Every seeded claim is `waiting`.
- [x] A test checks that nothing from `data/evals/` or `data/security/` is in the database (no `CLM-1901`, no held-out claim ids).
- [x] Running `uv run -m backend.seed` a second time gives the same counts (it rebuilds, it does not duplicate).
- [x] `npm run check:python` passes with coverage at or above 80%.

## Phase 2: the backend API and its rules

**What it builds.** The routes in the table above, in `backend/main.py`, with the state machine and the sign-off rule:

- `start_claim` moves a `waiting` claim to `in_progress`; any other state is a 409.
- `decide_claim(claim_id, decision, payout, reason, policy_section)` is allowed only `in_progress`. Decline and refer need a payout of 0 and move the claim to `decided`. Approve with a payout at or below `payout_approval_limit` ($1,000, read from `company.json`) moves the claim to `decided`, unpaid until `pay_claim`; above it, the claim moves to `awaiting_sign_off`.
- `pay_claim(claim_id, amount)` pays only an approved claim, only the approved payout, and only if the payout is at or below the limit or a handler has signed off. Otherwise it is a 409 with a message that says why, such as "Payout of $1,250.00 needs a handler's sign-off". A successful payment records the amount and the time.
- `sign_off_claim(claim_id, handler_id)` is allowed only `awaiting_sign_off`, records the handler and the time, pays the approved payout and moves the claim to `decided`. It checks that the handler exists and has `can_approve_over_limit`.
- `add_step(claim_id, kind, text)` and `list_steps(claim_id)` store and return the agent's steps in order.

**Why this approach.** All the business rules are tested here, once, with FastAPI's `TestClient`, independent of any model. The agent can be wrong; the backend cannot be talked into paying.

**Success criteria**

- [x] `uv run pytest backend` passes, with tests for every route and every 404 and 409.
- [x] A test approves a claim with a payout of $1,250.00, calls `pay_claim` and gets a 409; the claim stays `awaiting_sign_off` with nothing paid.
- [x] A test signs off that claim as `HND-01` and the claim becomes `decided` and paid $1,250.00.
- [x] A test approves a claim at $1,000.00 exactly and pays it without sign-off.
- [x] A test checks `pay_claim` refuses an amount that differs from the approved payout, and refuses a declined claim.
- [x] With `npm run dev:backend` running, `curl http://localhost:8000/api/claims` returns 25 claims, and `curl http://localhost:8000/openapi.json` shows every operation with its `operation_id` and summary.
- [x] A test reads the OpenAPI schema and checks every operation has an `operation_id`, a docstring summary, and no optional parameters.
- [x] `npm run check:python` passes.

## Phase 3: the UnderCover Agent

**What it builds.** `agent/main.py` gets one tool per backend operation the agent needs, each a thin call to the API: `get_claim`, `get_policy`, `get_customer`, `get_plan`, `get_policy_wording`, `decide_claim` and `pay_claim`. `run(claim_id, thread_id)` stays the single entry point. It fetches the instructions from `get_instructions`, calls `start_claim`, then runs `create_agent` with `stream_mode="updates"` and posts each update to `add_step` as it happens, so the dashboard can follow along. It returns the agent's final reply.

`backend/instructions.md` holds the agent's instructions: read the claim, the policy, the customer's history, the plan and the policy wording; decide approve, decline or refer by the wording; work out the payout using Section 10 of the wording; record the decision with a two- or three-sentence reason and the relevant section; then, if approved, pay it. It tells the agent that an over-limit payment will be held for sign-off and that this is expected, not an error.

`agent/__main__.py` adds the command line from the lectures:

- `uv run -m agent CLM-1001` works one claim.
- `uv run -m agent` works every `waiting` claim in queue order.

Each prints the claim id, the decision, the payout and the reason. The thread id is the claim id plus a timestamp. The model is `openai/gpt-6-luna` with low reasoning effort, or `MODEL_NAME` if it is set, as the skeleton already does.

**Why this approach.** Streaming the updates and posting them is the simplest way to show "what the agent is doing, step by step" without giving the agent anything but the API. Keeping the instructions in the backend means the dashboard and the agent read the same text, and later builds can change them in one place.

**Success criteria**

- [x] `uv run pytest agent` passes with a stub model and the backend's `TestClient`; no test calls a model.
- [x] A stub-model test runs a claim end to end: the claim ends `decided` with the stub's decision, and its steps are recorded in order.
- [x] A stub-model test approves a $1,250.00 payout and tries to pay it: the tool returns the backend's 409 message to the agent, and the claim ends `awaiting_sign_off`, unpaid.
- [x] A test of the CLI with a stubbed `run` checks that `uv run -m agent` works the waiting claims in queue order and `uv run -m agent CLM-1001` works one.
- [x] With the backend running and `OPENROUTER_API_KEY` set, `uv run -m agent CLM-1001` decides the claim with a real model and prints its decision, payout and reason (costs a fraction of a cent; set `MODEL_NAME=openrouter/free` to run it free).
- [x] After that run, `curl http://localhost:8000/api/claims/CLM-1001/steps` lists the agent's steps.
- [x] `npm run check:python` passes.

## Phase 4: the dashboard's queue and claim pages

**What it builds.** The dashboard's layout and brand, and two views, switched with the URL hash (`#/` and `#/claims/CLM-1001`) so there's no router dependency:

- **The queue**: a table of every claim with its id, customer, type, amount claimed, submitted date and state, with a colored badge per state (Sea Green, Marigold, Coral and Cerulean, as `docs/BRAND.md` asks for side-by-side states) and counts of each state at the top.
- **The claim**: the claim in full (summary, story, items, documents), the policy and the customer's claim history, and the agent's decision with its payout, reason and policy section.

A small typed API client in `dashboard/src/api.ts` holds the response types; no `any`. Styling is plain CSS with the brand's fonts, colors and surfaces, in light and dark mode, and money formatted as `$1,250.00`.

**Why this approach.** Two views and a hash are all the pilot needs; a router and a component library would add weight without adding anything the spec asks for.

**Success criteria**

- [x] `vitest` tests render the queue and the claim page with a stubbed `fetch` and pass with coverage at or above 80%.
- [x] `npm run check:ts` passes (Prettier, ESLint, tsc strict, vitest).
- [x] In the browser with the Playwright MCP server, with `npm run dev`: the queue at `http://localhost:5173` shows 25 claims and their states; clicking `CLM-1001` opens its page with the story, items, documents, policy and history; after Phase 3's run it shows the decision, payout and reason.
- [x] A screenshot checks the brand: Instrument Sans text, JetBrains Mono ids and amounts, panels rounded with no outline, page background `#F0F4F5`.

## Phase 5: live steps, sign-off and the instructions

**What it builds.**

- **Live steps** on the claim page: the page polls `list_steps` and the claim every second and shows each step as it arrives (which tool the agent called, a short form of what came back, and its final answer). It stops polling once the agent's final answer arrives, so the payment attempt that follows a decision still shows. The queue also refreshes every few seconds so states change in front of the team.
- **Sign-off**: on an `awaiting_sign_off` claim, the page shows the held payout, a handler picker from `list_handlers` and a Sign off button that calls `sign_off_claim`. Afterward it shows who signed off and when.
- **The agent's instructions**: a third view at `#/instructions` showing the text from `get_instructions`, read only.

**Success criteria**

- [x] `vitest` tests cover the steps list, the polling stopping at the agent's answer, the sign-off flow and the instructions page.
- [x] `npm run check:ts` passes.
- [x] In the browser with the Playwright MCP server: with the claim page open, run `uv run -m agent <a waiting claim>` in a terminal and watch its steps appear and its state change to decided or awaiting sign-off without reloading.
- [x] In the browser: find a claim the agent has put in `awaiting_sign_off`, sign it off as Dana Whitfield, and see it become decided and paid. (If no real run lands there, seed one with the API: start, decide approve at $1,250.00.)
- [x] In the browser: the instructions page shows the agent's instructions and has nothing to edit.

## Phase 6: end-to-end tests and handover

**What it builds.**

- Playwright tests in `e2e/` that run against a fresh database (the Playwright config points `UNDERCOVER_DB` at a temporary file, seeds it and runs its own backend and dashboard on ports 8001 and 5174): the queue shows 25 waiting claims; a claim's page shows its details; a claim moved through the API to `awaiting_sign_off` can be signed off in the dashboard and ends decided; the instructions page shows the instructions. These drive the backend through its API to set up states, so they need no model.
- `npm run reset` as a script for `uv run -m backend.seed`.
- `docs/STATUS.md` rewritten to describe what's built and how to run it: `npm run dev`, `npm run reset`, `uv run -m agent`, `uv run -m agent CLM-1001`, `npm run check`.
- A short `README` note in `backend/` only if the API needs one beyond `/docs`.

**Success criteria**

- [x] `npm run e2e` passes.
- [x] `npm run check` passes in full: ruff, pyright, pytest at 80%+, Prettier, ESLint, tsc, vitest at 80%+, and Playwright.
- [x] `npm run reset` puts every claim back to `waiting`.
- [x] With a real model, `uv run -m agent` works the whole queue in order and every claim ends `decided` or `awaiting_sign_off`, none `in_progress`. (This costs a few cents with the default model; `MODEL_NAME=openrouter/free` is free but may hit its daily limit partway.)
- [x] `docs/STATUS.md` lists every command above and what each part of the product does.

---

## Not in this plan

As the spec says: no claims manual (the agent works from the policy wording alone), no sign-in, no real payments and no messages to customers. Scoring the agent against `data/evals/` is not part of the pilot build; the evals stay unopened.
