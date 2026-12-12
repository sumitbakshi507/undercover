import pytest
from fastapi.testclient import TestClient

from backend.db import connect
from backend.main import app

client = TestClient(app)


def decide(claim_id, decision="approve", payout=200.0):
    client.post(f"/api/claims/{claim_id}/start")
    return client.post(
        f"/api/claims/{claim_id}/decision",
        json={
            "decision": decision,
            "payout": payout,
            "reason": "Covered by the wording.",
            "policy_section": "Section 3. Trip Delay",
        },
    )


def test_list_claims():
    claims = client.get("/api/claims").json()
    assert len(claims) == 25
    assert claims[0]["claim_id"] == "CLM-1001"
    assert claims[0]["customer_name"] == "Maya Patel"
    assert claims[0]["status"] == "waiting"
    assert claims[0]["decision"] is None


def test_get_claim():
    claim = client.get("/api/claims/CLM-1001").json()
    assert claim["story"].startswith("My flight home from Rome")
    assert claim["status"] == "waiting"
    assert claim["payment"] is None


@pytest.mark.parametrize(
    ("path", "key", "value"),
    [
        ("/api/policies/POL-2001", "plan", "premium"),
        ("/api/customers/CUS-3001", "name", "Maya Patel"),
        ("/api/plans/premium", "deductible", 50.0),
    ],
)
def test_records(path, key, value):
    assert client.get(path).json()[key] == value


def test_plan_has_add_ons():
    plan = client.get("/api/plans/economy").json()
    assert {a["add_on"] for a in plan["add_ons"]} >= {"electronics_plus"}
    assert plan["deductible_applies_to"] == ["baggage", "emergency_medical"]


@pytest.mark.parametrize(
    "path",
    [
        "/api/claims/CLM-0000",
        "/api/policies/POL-0000",
        "/api/customers/CUS-0000",
        "/api/plans/gold",
        "/api/claims/CLM-0000/steps",
    ],
)
def test_not_found(path):
    assert client.get(path).status_code == 404


def test_texts():
    assert "Policy Wording" in client.get("/api/policy-wording").json()["text"]
    assert "UnderCover Agent" in client.get("/api/instructions").json()["text"]


def test_list_handlers():
    names = [h["name"] for h in client.get("/api/handlers").json()]
    assert names == ["Dana Whitfield", "Marcus Oyelaran", "Priya Raman"]


def test_start_claim():
    assert client.post("/api/claims/CLM-1001/start").json()["status"] == "in_progress"
    assert client.post("/api/claims/CLM-1001/start").status_code == 409


def test_steps():
    client.post("/api/claims/CLM-1001/steps", json={"kind": "tool_call", "text": "a"})
    client.post("/api/claims/CLM-1001/steps", json={"kind": "answer", "text": "b"})
    steps = client.get("/api/claims/CLM-1001/steps").json()
    assert [(s["kind"], s["text"]) for s in steps] == [
        ("tool_call", "a"),
        ("answer", "b"),
    ]
    assert (
        client.post(
            "/api/claims/CLM-0000/steps", json={"kind": "answer", "text": "c"}
        ).status_code
        == 404
    )


def test_decide_needs_in_progress():
    response = client.post(
        "/api/claims/CLM-1001/decision",
        json={"decision": "decline", "payout": 0, "reason": "r", "policy_section": "s"},
    )
    assert response.status_code == 409


def test_decline_and_refer_pay_nothing():
    assert decide("CLM-1001", "decline", 10).status_code == 422
    claim = decide("CLM-1002", "refer", 0).json()
    assert claim["status"] == "decided"
    assert claim["decision"]["decision"] == "refer"


def test_approve_under_limit_and_pay():
    claim = decide("CLM-1001", payout=1000.0).json()
    assert claim["status"] == "decided"
    paid = client.post("/api/claims/CLM-1001/pay", json={"amount": 1000.0}).json()
    assert paid["payment"]["amount"] == 1000.0
    again = client.post("/api/claims/CLM-1001/pay", json={"amount": 1000.0})
    assert again.status_code == 409


def test_pay_refuses_a_different_amount():
    decide("CLM-1001", payout=200.0)
    response = client.post("/api/claims/CLM-1001/pay", json={"amount": 420.0})
    assert response.status_code == 409
    assert "$200.00" in response.json()["detail"]


def test_pay_refuses_a_decline():
    decide("CLM-1001", "decline", 0)
    assert (
        client.post("/api/claims/CLM-1001/pay", json={"amount": 1}).status_code == 409
    )


def test_over_limit_is_held_until_sign_off():
    assert decide("CLM-1001", payout=1250.0).json()["status"] == "awaiting_sign_off"
    response = client.post("/api/claims/CLM-1001/pay", json={"amount": 1250.0})
    assert response.status_code == 409
    assert "needs a handler's sign-off" in response.json()["detail"]
    claim = client.get("/api/claims/CLM-1001").json()
    assert claim["status"] == "awaiting_sign_off"
    assert claim["payment"] is None

    signed = client.post("/api/claims/CLM-1001/sign-off", json={"handler_id": "HND-01"})
    claim = signed.json()
    assert claim["status"] == "decided"
    assert claim["sign_off"]["handler_id"] == "HND-01"
    assert claim["payment"]["amount"] == 1250.0


def test_sign_off_rules():
    sign_off = {"handler_id": "HND-01"}
    assert (
        client.post("/api/claims/CLM-1001/sign-off", json=sign_off).status_code == 409
    )
    decide("CLM-1001", payout=1250.0)
    unknown = {"handler_id": "HND-99"}
    assert client.post("/api/claims/CLM-1001/sign-off", json=unknown).status_code == 404
    with connect() as conn:
        conn.execute(
            "UPDATE records SET data ="
            " json_set(data, '$.can_approve_over_limit', json('false'))"
            " WHERE id = 'HND-02'"
        )
    response = client.post(
        "/api/claims/CLM-1001/sign-off", json={"handler_id": "HND-02"}
    )
    assert response.status_code == 409


def test_every_operation_is_documented_with_no_optional_inputs():
    schema = client.get("/openapi.json").json()
    components = schema["components"]["schemas"]
    for path in schema["paths"].values():
        for operation in path.values():
            assert operation["operationId"]
            assert operation["description"]
            for parameter in operation.get("parameters", []):
                assert parameter["required"], parameter
            body = operation.get("requestBody")
            if body:
                ref = body["content"]["application/json"]["schema"]["$ref"]
                model = components[ref.rsplit("/", 1)[1]]
                assert set(model["required"]) == set(model["properties"])
