import {
  useApi,
  type Claim,
  type Customer,
  type Policy,
  type Step,
} from "./api";
import { label, money } from "./format";
import { SignedOffBy, SignOffForm } from "./SignOff";
import { StatusBadge } from "./StatusBadge";
import { Steps } from "./Steps";

const POLL_MS = 1000;

function pollUntilAnswered(steps: Step[] | undefined): number {
  return steps?.at(-1)?.kind === "answer" ? 0 : POLL_MS;
}

function DecisionPanel({ claim }: Readonly<{ claim: Claim }>) {
  const { decision } = claim;
  return (
    <section className="panel">
      <h2>Decision</h2>
      {decision ? (
        <>
          <p className="decision">
            {label(decision.decision)}
            <span className="mono"> {money(decision.payout)}</span>
          </p>
          <p>{decision.reason}</p>
          <p className="muted">{decision.policy_section}</p>
          {claim.sign_off && <SignedOffBy signOff={claim.sign_off} />}
          {claim.payment && (
            <p>
              Paid <span className="mono">{money(claim.payment.amount)}</span>{" "}
              on <span className="mono">{claim.payment.paid_at}</span>
            </p>
          )}
        </>
      ) : (
        <p className="muted">The agent has not decided this claim yet.</p>
      )}
    </section>
  );
}

function PolicyPanel({ policyId }: Readonly<{ policyId: string }>) {
  const { data: policy } = useApi<Policy>(`/api/policies/${policyId}`);
  if (!policy) return null;
  return (
    <section className="panel">
      <h2>Policy</h2>
      <dl>
        <dt>Policy</dt>
        <dd className="mono">{policy.policy_id}</dd>
        <dt>Plan</dt>
        <dd>{label(policy.plan)}</dd>
        <dt>Add-ons</dt>
        <dd>
          {policy.add_ons.length
            ? policy.add_ons.map(label).join(", ")
            : "None"}
        </dd>
        <dt>Bought</dt>
        <dd className="mono">{policy.purchased_on}</dd>
        <dt>Trip</dt>
        <dd>
          {policy.trip.destination},{" "}
          <span className="mono">
            {policy.trip.departs_on} to {policy.trip.returns_on}
          </span>
        </dd>
        <dt>Trip cost</dt>
        <dd className="mono">{money(policy.trip.trip_cost)}</dd>
        <dt>Travelers</dt>
        <dd>{policy.travelers.join(", ")}</dd>
      </dl>
    </section>
  );
}

function HistoryPanel({ customerId }: Readonly<{ customerId: string }>) {
  const { data: customer } = useApi<Customer>(`/api/customers/${customerId}`);
  if (!customer) return null;
  return (
    <section className="panel">
      <h2>{customer.name}</h2>
      <p className="muted">
        Customer since <span className="mono">{customer.customer_since}</span>
      </p>
      <h3>Claim history</h3>
      {customer.previous_claims.length ? (
        <ul className="plain">
          {customer.previous_claims.map((c) => (
            <li key={c.claim_id}>
              <span className="mono">{c.filed_on}</span> {c.summary}.{" "}
              {label(c.outcome)},{" "}
              <span className="mono">{money(c.amount_paid)}</span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="muted">No earlier claims</p>
      )}
    </section>
  );
}

export function ClaimPage({ claimId }: Readonly<{ claimId: string }>) {
  const { data: steps } = useApi<Step[]>(
    `/api/claims/${claimId}/steps`,
    pollUntilAnswered,
  );
  const {
    data: claim,
    failed,
    reload,
  } = useApi<Claim>(`/api/claims/${claimId}`, pollUntilAnswered(steps));

  if (failed) return <p>Claim {claimId} could not be loaded.</p>;
  if (!claim) return <p>Loading {claimId}</p>;

  return (
    <>
      <p>
        <a href="#/">Back to the queue</a>
      </p>
      <h1>
        <span className="mono">{claim.claim_id}</span> {claim.summary}
      </h1>
      <p>
        <StatusBadge status={claim.status} /> {label(claim.claim_type)},{" "}
        {claim.incident_location},{" "}
        <span className="mono">{claim.incident_date}</span>
      </p>
      <div className="columns">
        <div>
          {claim.status === "awaiting_sign_off" && (
            <SignOffForm claim={claim} onSignedOff={reload} />
          )}
          <DecisionPanel claim={claim} />
          <Steps steps={steps} />
          <section className="panel">
            <h2>The customer&apos;s story</h2>
            <p>{claim.story}</p>
            <h3>Items claimed</h3>
            <table>
              <tbody>
                {claim.items.map((item) => (
                  <tr key={item.description}>
                    <td>{item.description}</td>
                    <td>{label(item.category)}</td>
                    <td className="mono amount">{money(item.amount)}</td>
                  </tr>
                ))}
                <tr className="total">
                  <td colSpan={2}>Total claimed</td>
                  <td className="mono amount">{money(claim.amount_claimed)}</td>
                </tr>
              </tbody>
            </table>
          </section>
          <section className="panel">
            <h2>Documents</h2>
            {claim.documents.map((doc) => (
              <article key={doc.name} className="document">
                <h3>{doc.name}</h3>
                <p>{doc.content}</p>
              </article>
            ))}
          </section>
        </div>
        <div>
          <PolicyPanel policyId={claim.policy_id} />
          <HistoryPanel customerId={claim.customer_id} />
        </div>
      </div>
    </>
  );
}
