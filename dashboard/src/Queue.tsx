import { useApi, type ClaimSummary } from "./api";
import { label, money, STATUS_LABELS, STATUSES } from "./format";
import { StatusBadge } from "./StatusBadge";

export function Queue() {
  const { data: claims, failed } = useApi<ClaimSummary[]>("/api/claims", 3000);

  if (failed) return <p>The claims could not be loaded.</p>;
  if (!claims) return <p>Loading the queue</p>;

  return (
    <>
      <h1>Claims queue</h1>
      <ul className="counts" aria-label="Claims by state">
        {STATUSES.map((status) => (
          <li key={status} className={`count badge-${status}`}>
            <span className="number">
              {claims.filter((c) => c.status === status).length}
            </span>
            <span>{STATUS_LABELS[status]}</span>
          </li>
        ))}
      </ul>
      <section className="panel">
        <table>
          <thead>
            <tr>
              <th>Claim</th>
              <th>Customer</th>
              <th>Type</th>
              <th>Summary</th>
              <th>Submitted</th>
              <th className="amount">Claimed</th>
              <th>State</th>
              <th>Decision</th>
            </tr>
          </thead>
          <tbody>
            {claims.map((claim) => (
              <tr key={claim.claim_id}>
                <td>
                  <a className="mono" href={`#/claims/${claim.claim_id}`}>
                    {claim.claim_id}
                  </a>
                </td>
                <td>{claim.customer_name}</td>
                <td>{label(claim.claim_type)}</td>
                <td>{claim.summary}</td>
                <td className="mono">{claim.submitted_on}</td>
                <td className="mono amount">{money(claim.amount_claimed)}</td>
                <td>
                  <StatusBadge status={claim.status} />
                </td>
                <td>
                  {claim.decision &&
                    `${label(claim.decision.decision)} ${money(claim.decision.payout)}`}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </>
  );
}
