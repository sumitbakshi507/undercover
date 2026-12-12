import { useState } from "react";
import { post, useApi, type Claim, type Handler } from "./api";
import { money } from "./format";

export function SignOffForm({
  claim,
  onSignedOff,
}: Readonly<{ claim: Claim; onSignedOff: () => void }>) {
  const { data: handlers } = useApi<Handler[]>("/api/handlers");
  const [handlerId, setHandlerId] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const signers = handlers?.filter((h) => h.can_approve_over_limit) ?? [];
  const chosen = handlerId || signers[0]?.handler_id || "";

  const signOff = () => {
    setBusy(true);
    post<Claim>(`/api/claims/${claim.claim_id}/sign-off`, {
      handler_id: chosen,
    }).then(onSignedOff, () => {
      setBusy(false);
      setError(
        "The sign-off did not go through. Reload the page and try again.",
      );
    });
  };

  return (
    <section className="panel">
      <h2>Waiting for sign-off</h2>
      <p>
        The agent approved a payout of{" "}
        <span className="mono">{money(claim.decision?.payout ?? 0)}</span>. A
        payout over $1,000 is held until a handler signs it off.
      </p>
      <label>
        Handler{" "}
        <select
          value={chosen}
          onChange={(event) => {
            setHandlerId(event.target.value);
          }}
        >
          {signers.map((h) => (
            <option key={h.handler_id} value={h.handler_id}>
              {h.name}
            </option>
          ))}
        </select>
      </label>{" "}
      <button type="button" disabled={busy || !chosen} onClick={signOff}>
        Sign off and pay
      </button>
      {error && <p role="alert">{error}</p>}
    </section>
  );
}

export function SignedOffBy({
  signOff,
}: Readonly<{ signOff: { handler_id: string; signed_off_at: string } }>) {
  const { data: handlers } = useApi<Handler[]>("/api/handlers");
  const name =
    handlers?.find((h) => h.handler_id === signOff.handler_id)?.name ??
    signOff.handler_id;
  return (
    <p>
      Signed off by {name} on{" "}
      <span className="mono">{signOff.signed_off_at}</span>
    </p>
  );
}
