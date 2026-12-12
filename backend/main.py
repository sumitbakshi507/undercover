"""The UnderCover backend."""

import json
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from backend.db import connect, db_path, seed

Status = Literal["waiting", "in_progress", "awaiting_sign_off", "decided"]


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Seed the database on startup if there isn't one yet."""
    if not db_path().exists():
        seed()
    yield


app = FastAPI(title="UnderCover", lifespan=lifespan)


class Decision(BaseModel):
    decision: Literal["approve", "decline", "refer"]
    payout: float = Field(ge=0)
    reason: str = Field(min_length=1)
    policy_section: str = Field(min_length=1)


class Payment(BaseModel):
    amount: float = Field(gt=0)


class SignOff(BaseModel):
    handler_id: str


class StepIn(BaseModel):
    kind: str
    text: str


def now() -> str:
    """Return the current time in UTC, to the second."""
    return datetime.now(UTC).isoformat(timespec="seconds")


def money(amount: float) -> str:
    """Format an amount in US dollars, such as $1,250.00."""
    return f"${amount:,.2f}"


def record(conn: sqlite3.Connection, kind: str, key: str) -> dict[str, Any]:
    """Return one stored record, or raise a 404."""
    row = conn.execute(
        "SELECT data FROM records WHERE kind = ? AND id = ?", (kind, key)
    ).fetchone()
    if row is None:
        raise HTTPException(404, f"No {kind} {key}")
    return json.loads(row["data"])


def text(conn: sqlite3.Connection, name: str) -> str:
    """Return one stored text."""
    return conn.execute("SELECT text FROM texts WHERE name = ?", (name,)).fetchone()[0]


def approval_limit(conn: sqlite3.Connection) -> float:
    """Return the payout above which a handler must sign off."""
    return record(conn, "company", "company")["payout_approval_limit"]


def claim_row(conn: sqlite3.Connection, claim_id: str) -> sqlite3.Row:
    """Return a claim's row, or raise a 404."""
    row = conn.execute(
        "SELECT * FROM claims WHERE claim_id = ?", (claim_id,)
    ).fetchone()
    if row is None:
        raise HTTPException(404, f"No claim {claim_id}")
    return row


def claim_view(row: sqlite3.Row) -> dict[str, Any]:
    """Return a claim with its state, decision, sign-off and payment."""
    decision = None
    if row["decision"]:
        decision = {
            "decision": row["decision"],
            "payout": row["payout"],
            "reason": row["reason"],
            "policy_section": row["policy_section"],
            "decided_at": row["decided_at"],
        }
    sign_off = None
    if row["signed_off_by"]:
        sign_off = {
            "handler_id": row["signed_off_by"],
            "signed_off_at": row["signed_off_at"],
        }
    payment = None
    if row["paid_at"]:
        payment = {"amount": row["paid_amount"], "paid_at": row["paid_at"]}
    return json.loads(row["data"]) | {
        "status": row["status"],
        "decision": decision,
        "sign_off": sign_off,
        "payment": payment,
    }


def require_status(row: sqlite3.Row, status: Status) -> None:
    """Raise a 409 unless the claim is in the given state."""
    if row["status"] != status:
        raise HTTPException(
            409, f"Claim {row['claim_id']} is {row['status']}, not {status}"
        )


@app.get("/api/health", operation_id="health")
def health() -> dict[str, str]:
    """Check that the backend is running."""
    return {"status": "ok"}


@app.get("/api/claims", operation_id="list_claims")
def list_claims() -> list[dict[str, Any]]:
    """List every claim in queue order with where it stands."""
    with connect() as conn:
        rows = conn.execute("SELECT * FROM claims ORDER BY position").fetchall()
        names = {
            key: json.loads(data)["name"]
            for key, data in conn.execute(
                "SELECT id, data FROM records WHERE kind = 'customer'"
            )
        }
    claims = []
    for row in rows:
        claim = claim_view(row)
        claims.append(
            {
                key: claim[key]
                for key in (
                    "claim_id",
                    "customer_id",
                    "claim_type",
                    "summary",
                    "submitted_on",
                    "amount_claimed",
                    "status",
                    "decision",
                )
            }
            | {"customer_name": names[claim["customer_id"]]}
        )
    return claims


@app.get("/api/claims/{claim_id}", operation_id="get_claim")
def get_claim(claim_id: str) -> dict[str, Any]:
    """Get one claim in full: the story, items, documents and where it stands."""
    with connect() as conn:
        return claim_view(claim_row(conn, claim_id))


@app.get("/api/policies/{policy_id}", operation_id="get_policy")
def get_policy(policy_id: str) -> dict[str, Any]:
    """Get a policy: its plan, add-ons, trip and travelers."""
    with connect() as conn:
        return record(conn, "policy", policy_id)


@app.get("/api/customers/{customer_id}", operation_id="get_customer")
def get_customer(customer_id: str) -> dict[str, Any]:
    """Get a customer with their claim history."""
    with connect() as conn:
        return record(conn, "customer", customer_id)


@app.get("/api/plans/{plan}", operation_id="get_plan")
def get_plan(plan: str) -> dict[str, Any]:
    """Get a plan's limits, waiting periods and deductible, and the add-ons."""
    with connect() as conn:
        return record(conn, "plan", plan)


@app.get("/api/policy-wording", operation_id="get_policy_wording")
def get_policy_wording() -> dict[str, str]:
    """Get the policy wording, the contract with the customer."""
    with connect() as conn:
        return {"text": text(conn, "policy_wording")}


@app.get("/api/instructions", operation_id="get_instructions")
def get_instructions() -> dict[str, str]:
    """Get the UnderCover Agent's instructions."""
    with connect() as conn:
        return {"text": text(conn, "instructions")}


@app.get("/api/handlers", operation_id="list_handlers")
def list_handlers() -> list[dict[str, Any]]:
    """List the claims handlers."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT data FROM records WHERE kind = 'handler' ORDER BY id"
        ).fetchall()
    return [json.loads(row["data"]) for row in rows]


@app.post("/api/claims/{claim_id}/start", operation_id="start_claim")
def start_claim(claim_id: str) -> dict[str, Any]:
    """Start work on a waiting claim."""
    with connect() as conn:
        require_status(claim_row(conn, claim_id), "waiting")
        conn.execute(
            "UPDATE claims SET status = 'in_progress' WHERE claim_id = ?", (claim_id,)
        )
        return claim_view(claim_row(conn, claim_id))


@app.get("/api/claims/{claim_id}/steps", operation_id="list_steps")
def list_steps(claim_id: str) -> list[dict[str, Any]]:
    """List the agent's steps on a claim, in order."""
    with connect() as conn:
        claim_row(conn, claim_id)
        rows = conn.execute(
            "SELECT step_id, kind, text, created_at FROM steps"
            " WHERE claim_id = ? ORDER BY step_id",
            (claim_id,),
        ).fetchall()
    return [dict(row) for row in rows]


@app.post("/api/claims/{claim_id}/steps", operation_id="add_step")
def add_step(claim_id: str, step: StepIn) -> dict[str, Any]:
    """Record one step the agent took on a claim."""
    with connect() as conn:
        claim_row(conn, claim_id)
        cursor = conn.execute(
            "INSERT INTO steps (claim_id, kind, text, created_at) VALUES (?, ?, ?, ?)",
            (claim_id, step.kind, step.text, now()),
        )
    return {"step_id": cursor.lastrowid}


@app.post("/api/claims/{claim_id}/decision", operation_id="decide_claim")
def decide_claim(claim_id: str, decision: Decision) -> dict[str, Any]:
    """Record the decision on a claim: approve with a payout, decline or refer."""
    if decision.decision != "approve" and decision.payout != 0:
        raise HTTPException(422, f"A {decision.decision} must have a payout of 0")
    with connect() as conn:
        require_status(claim_row(conn, claim_id), "in_progress")
        over_limit = decision.payout > approval_limit(conn)
        status = "awaiting_sign_off" if over_limit else "decided"
        conn.execute(
            "UPDATE claims SET status = ?, decision = ?, payout = ?, reason = ?,"
            " policy_section = ?, decided_at = ? WHERE claim_id = ?",
            (
                status,
                decision.decision,
                round(decision.payout, 2),
                decision.reason,
                decision.policy_section,
                now(),
                claim_id,
            ),
        )
        return claim_view(claim_row(conn, claim_id))


@app.post("/api/claims/{claim_id}/pay", operation_id="pay_claim")
def pay_claim(claim_id: str, payment: Payment) -> dict[str, Any]:
    """Pay the approved payout on a claim; over the limit it needs a sign-off."""
    with connect() as conn:
        row = claim_row(conn, claim_id)
        if row["decision"] != "approve":
            raise HTTPException(409, f"Claim {claim_id} is not approved")
        if row["paid_at"]:
            raise HTTPException(409, f"Claim {claim_id} is already paid")
        if round(payment.amount, 2) != row["payout"]:
            raise HTTPException(
                409,
                f"The approved payout is {money(row['payout'])},"
                f" not {money(payment.amount)}",
            )
        if row["payout"] > approval_limit(conn) and not row["signed_off_by"]:
            raise HTTPException(
                409,
                f"Payout of {money(row['payout'])} needs a handler's sign-off."
                " It is held until a handler signs off.",
            )
        conn.execute(
            "UPDATE claims SET paid_amount = payout, paid_at = ? WHERE claim_id = ?",
            (now(), claim_id),
        )
        return claim_view(claim_row(conn, claim_id))


@app.post("/api/claims/{claim_id}/sign-off", operation_id="sign_off_claim")
def sign_off_claim(claim_id: str, sign_off: SignOff) -> dict[str, Any]:
    """Sign off an approved payout over the limit as a handler, which pays it."""
    with connect() as conn:
        require_status(claim_row(conn, claim_id), "awaiting_sign_off")
        handler = record(conn, "handler", sign_off.handler_id)
        if not handler["can_approve_over_limit"]:
            raise HTTPException(409, f"{handler['name']} cannot sign off this payout")
        at = now()
        conn.execute(
            "UPDATE claims SET status = 'decided', signed_off_by = ?,"
            " signed_off_at = ?, paid_amount = payout, paid_at = ? WHERE claim_id = ?",
            (sign_off.handler_id, at, at, claim_id),
        )
        return claim_view(claim_row(conn, claim_id))
