"""Work claims from the command line: uv run -m agent [CLAIM_ID ...]"""

import io
import sys
from datetime import UTC, datetime

from agent.main import backend, run


def waiting_claims() -> list[str]:
    """Return the waiting claims in queue order."""
    with backend() as client:
        claims = client.get("/api/claims").json()
    return [c["claim_id"] for c in claims if c["status"] == "waiting"]


def summary(claim_id: str) -> str:
    """Describe where a claim stands after the agent has worked it."""
    with backend() as client:
        claim = client.get(f"/api/claims/{claim_id}").json()
    decision = claim["decision"]
    if decision is None:
        return f"{claim_id}  {claim['status']}  no decision"
    return (
        f"{claim_id}  {decision['decision']}  ${decision['payout']:,.2f}"
        f"  {claim['status']}\n  {decision['policy_section']}: {decision['reason']}"
    )


def main(claim_ids: list[str]) -> None:
    """Work the claims given, or every waiting claim in queue order."""
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    for claim_id in claim_ids or waiting_claims():
        stamp = datetime.now(UTC).strftime("%Y%m%d%H%M%S")
        run(claim_id, f"{claim_id}-{stamp}")
        print(summary(claim_id), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
