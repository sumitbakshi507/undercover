import json

from fastapi.testclient import TestClient

from backend import seed as seed_cli
from backend.db import DATA, connect, seed
from backend.main import app


def test_seed_counts():
    counts = seed()
    assert counts == {
        "claim": 25,
        "policy": len(json.loads((DATA / "policies.json").read_text("utf-8"))),
        "customer": len(json.loads((DATA / "customers.json").read_text("utf-8"))),
        "handler": 3,
        "plan": 3,
        "company": 1,
    }


def test_seed_rebuilds():
    seed()
    seed()
    with connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0] == 25


def test_every_claim_waits():
    with connect() as conn:
        statuses = {r[0] for r in conn.execute("SELECT status FROM claims")}
    assert statuses == {"waiting"}


def test_only_the_queue_is_loaded():
    queue = {
        c["claim_id"] for c in json.loads((DATA / "claims.json").read_text("utf-8"))
    }
    with connect() as conn:
        ids = {r[0] for r in conn.execute("SELECT claim_id FROM claims")}
        dump = "\n".join(conn.iterdump())
    assert ids == queue
    assert "CLM-1901" not in dump


def test_seed_cli(capsys):
    seed_cli.main()
    out = capsys.readouterr().out
    assert "claim: 25" in out
    assert "handler: 3" in out


def test_startup_seeds_a_missing_database(tmp_path, monkeypatch):
    monkeypatch.setenv("UNDERCOVER_DB", str(tmp_path / "fresh.db"))
    with TestClient(app):
        pass
    with connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0] == 25
