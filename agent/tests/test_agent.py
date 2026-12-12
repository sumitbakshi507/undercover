import io
import sys

import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from agent import __main__ as cli
from agent import main
from backend.main import app


class StubModel(GenericFakeChatModel):
    """A chat model that gives scripted replies in place of a real model."""

    def bind_tools(self, tools, **kwargs):
        return self


@pytest.fixture(autouse=True)
def backend(monkeypatch):
    monkeypatch.setattr(main, "backend", lambda: TestClient(app))
    monkeypatch.setattr(cli, "backend", lambda: TestClient(app))


def calls(*tool_calls):
    return AIMessage(
        content="",
        tool_calls=[
            {"name": name, "args": args, "id": str(i)}
            for i, (name, args) in enumerate(tool_calls)
        ],
    )


def decision(payout):
    return {
        "claim_id": "CLM-1001",
        "decision": "approve",
        "payout": payout,
        "reason": "The delay is covered.",
        "policy_section": "Section 3. Trip Delay",
    }


def stub(payout):
    return StubModel(
        messages=iter(
            [
                calls(
                    ("get_claim", {"claim_id": "CLM-1001"}), ("get_policy_wording", {})
                ),
                calls(("decide_claim", decision(payout))),
                calls(("pay_claim", {"claim_id": "CLM-1001", "amount": payout})),
                AIMessage(content="Approved."),
            ]
        )
    )


def test_run_decides_and_pays():
    assert main.run("CLM-1001", "thread-1", stub(420.0)) == "Approved."
    claim = TestClient(app).get("/api/claims/CLM-1001").json()
    assert claim["status"] == "decided"
    assert claim["payment"]["amount"] == 420.0
    steps = TestClient(app).get("/api/claims/CLM-1001/steps").json()
    assert [s["kind"] for s in steps] == [
        "tool_call",
        "tool_call",
        "tool_result",
        "tool_result",
        "tool_call",
        "tool_result",
        "tool_call",
        "tool_result",
        "answer",
    ]
    assert steps[0]["text"] == 'get_claim({"claim_id": "CLM-1001"})'
    assert len(steps[3]["text"]) <= len("get_policy_wording: ") + main.STEP_LENGTH


def test_over_limit_payment_is_held():
    main.run("CLM-1001", "thread-1", stub(1250.0))
    steps = TestClient(app).get("/api/claims/CLM-1001/steps").json()
    assert "needs a handler's sign-off" in steps[-2]["text"]
    claim = TestClient(app).get("/api/claims/CLM-1001").json()
    assert claim["status"] == "awaiting_sign_off"
    assert claim["payment"] is None


@pytest.mark.parametrize(
    ("tool", "args", "expected"),
    [
        (main.get_policy, {"policy_id": "POL-2001"}, '"plan":"premium"'),
        (main.get_customer, {"customer_id": "CUS-3001"}, "Maya Patel"),
        (main.get_plan, {"plan": "first"}, '"deductible":0.0'),
        (main.get_claim, {"claim_id": "CLM-0000"}, "Error 404: No claim CLM-0000"),
    ],
)
def test_tools(tool, args, expected):
    assert expected in tool.invoke(args)


def test_model_name(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.delenv("MODEL_NAME", raising=False)
    assert main.model().model_name == "openai/gpt-6-luna"
    monkeypatch.setenv("MODEL_NAME", "openrouter/free")
    assert main.model().model_name == "openrouter/free"


def fake_run(worked):
    def run(claim_id, thread_id):
        worked.append(claim_id)
        client = TestClient(app)
        client.post(f"/api/claims/{claim_id}/start")
        if claim_id == "CLM-1001":
            client.post(
                f"/api/claims/{claim_id}/decision",
                json=decision(0) | {"decision": "refer"},
            )
        return ""

    return run


def test_cli_works_the_queue_in_order(monkeypatch, capsys):
    worked = []
    monkeypatch.setattr(cli, "run", fake_run(worked))
    TestClient(app).post("/api/claims/CLM-1003/start")
    cli.main([])
    queue = [c["claim_id"] for c in TestClient(app).get("/api/claims").json()]
    assert worked == [c for c in queue if c != "CLM-1003"]
    out = capsys.readouterr().out
    assert "CLM-1001  refer  $0.00  decided" in out
    assert "CLM-1002  in_progress  no decision" in out


def test_cli_works_one_claim(monkeypatch, capsys):
    worked = []
    monkeypatch.setattr(cli, "run", fake_run(worked))
    cli.main(["CLM-1001"])
    assert worked == ["CLM-1001"]
    assert "Section 3. Trip Delay: The delay is covered." in capsys.readouterr().out


def test_cli_prints_any_character_on_a_windows_console(monkeypatch):
    out = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
    monkeypatch.setattr(sys, "stdout", out)

    def run(claim_id, thread_id):
        client = TestClient(app)
        client.post(f"/api/claims/{claim_id}/start")
        reason = {"reason": "Paid within 90\u202fdays."}
        client.post(f"/api/claims/{claim_id}/decision", json=decision(420) | reason)
        return ""

    monkeypatch.setattr(cli, "run", run)
    cli.main(["CLM-1001"])
    out.flush()
    assert "90\u202fdays".encode() in out.buffer.getvalue()
