"""The UnderCover database: SQLite, seeded from the business data in data/."""

import json
import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

ROOT = Path(__file__).parent.parent
DATA = ROOT / "data"
INSTRUCTIONS = Path(__file__).parent / "instructions.md"

SCHEMA = """
CREATE TABLE records (
    kind TEXT NOT NULL,
    id TEXT NOT NULL,
    data TEXT NOT NULL,
    PRIMARY KEY (kind, id)
);
CREATE TABLE texts (name TEXT PRIMARY KEY, text TEXT NOT NULL);
CREATE TABLE claims (
    claim_id TEXT PRIMARY KEY,
    position INTEGER NOT NULL,
    data TEXT NOT NULL,
    status TEXT NOT NULL,
    decision TEXT,
    payout REAL,
    reason TEXT,
    policy_section TEXT,
    decided_at TEXT,
    signed_off_by TEXT,
    signed_off_at TEXT,
    paid_amount REAL,
    paid_at TEXT
);
CREATE TABLE steps (
    step_id INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_id TEXT NOT NULL REFERENCES claims (claim_id),
    kind TEXT NOT NULL,
    text TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def db_path() -> Path:
    """Return the database file: UNDERCOVER_DB, or undercover.db at the repo root."""
    return Path(os.getenv("UNDERCOVER_DB", str(ROOT / "undercover.db")))


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    """Open the database for one unit of work, committing it at the end."""
    conn = sqlite3.connect(db_path())
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def load(name: str) -> Any:
    """Read one JSON file from data/."""
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def seed() -> dict[str, int]:
    """Rebuild the database from data/ and return the number of each record."""
    path = db_path()
    path.unlink(missing_ok=True)
    plans = load("plans.json")
    records = {
        "policy": [(p["policy_id"], p) for p in load("policies.json")],
        "customer": [(c["customer_id"], c) for c in load("customers.json")],
        "handler": [(h["handler_id"], h) for h in load("handlers.json")],
        "plan": [
            (
                p["plan"],
                {
                    **p,
                    "deductible_applies_to": plans["deductible_applies_to"],
                    "add_ons": plans["add_ons"],
                },
            )
            for p in plans["plans"]
        ],
        "company": [("company", load("company.json"))],
    }
    claims = load("claims.json")
    with connect() as conn:
        conn.executescript(SCHEMA)
        for kind, rows in records.items():
            conn.executemany(
                "INSERT INTO records VALUES (?, ?, ?)",
                [(kind, key, json.dumps(data)) for key, data in rows],
            )
        conn.executemany(
            "INSERT INTO claims (claim_id, position, data, status)"
            " VALUES (?, ?, ?, 'waiting')",
            [(c["claim_id"], i, json.dumps(c)) for i, c in enumerate(claims)],
        )
        conn.executemany(
            "INSERT INTO texts VALUES (?, ?)",
            [
                ("policy_wording", (DATA / "policy_wording.md").read_text("utf-8")),
                ("instructions", INSTRUCTIONS.read_text(encoding="utf-8")),
            ],
        )
    counts = {kind: len(rows) for kind, rows in records.items()}
    return {"claim": len(claims)} | counts
