import { vi } from "vitest";
import type {
  Claim,
  ClaimSummary,
  Customer,
  Decision,
  Handler,
  Policy,
} from "./api";

export const claim: Claim = {
  claim_id: "CLM-1001",
  policy_id: "POL-2001",
  customer_id: "CUS-3001",
  claim_type: "trip_delay",
  submitted_on: "2026-06-24",
  incident_date: "2026-06-18",
  incident_location: "Rome, Italy",
  summary: "Flight home canceled",
  story: "My flight home from Rome was canceled.",
  items: [
    { description: "Airport hotel", category: "accommodation", amount: 245 },
  ],
  amount_claimed: 245,
  documents: [
    { name: "Hotel receipt", type: "receipt", content: "Total paid: $245.00." },
  ],
  status: "waiting",
  decision: null,
  sign_off: null,
  payment: null,
};

export const summary: ClaimSummary = {
  claim_id: "CLM-1001",
  customer_id: "CUS-3001",
  customer_name: "Maya Patel",
  claim_type: "trip_delay",
  summary: "Flight home canceled",
  submitted_on: "2026-06-24",
  amount_claimed: 1250,
  status: "waiting",
  decision: null,
};

export const policy: Policy = {
  policy_id: "POL-2001",
  plan: "premium",
  add_ons: ["electronics_plus"],
  purchased_on: "2026-04-22",
  sold_through: "Meridian Air checkout",
  trip: {
    destination: "Rome, Italy",
    departs_on: "2026-06-10",
    returns_on: "2026-06-18",
    trip_cost: 3100,
  },
  travelers: ["Maya Patel"],
  status: "active",
};

export const customer: Customer = {
  customer_id: "CUS-3001",
  name: "Maya Patel",
  customer_since: "2023-04-11",
  previous_claims: [
    {
      claim_id: "CLM-0412",
      filed_on: "2024-08-19",
      incident_date: "2024-08-09",
      claim_type: "baggage_delay",
      summary: "Checked bag arrived late",
      outcome: "approved",
      amount_paid: 140,
    },
  ],
};

export type Routes = Record<string, unknown>;

export function stubApi(routes: Routes) {
  const fetchMock = vi.fn((path: string, init?: RequestInit) => {
    const key = init?.method === "POST" ? `POST ${path}` : path;
    if (!(key in routes))
      return Promise.resolve(new Response("{}", { status: 404 }));
    const route = routes[key];
    const body: unknown =
      typeof route === "function" ? (route as () => unknown)() : route;
    return Promise.resolve(new Response(JSON.stringify(body)));
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

export const decision: Decision = {
  decision: "approve",
  payout: 1250,
  reason: "The bag was lost by the carrier.",
  policy_section: "Section 5. Baggage and Personal Effects",
  decided_at: "2026-12-12T10:00:00+00:00",
};

export const handlers: Handler[] = [
  {
    handler_id: "HND-01",
    name: "Dana Whitfield",
    role: "Senior",
    can_approve_over_limit: true,
  },
  {
    handler_id: "HND-02",
    name: "Marcus Oyelaran",
    role: "Handler",
    can_approve_over_limit: true,
  },
  {
    handler_id: "HND-09",
    name: "Trainee",
    role: "Trainee",
    can_approve_over_limit: false,
  },
];
