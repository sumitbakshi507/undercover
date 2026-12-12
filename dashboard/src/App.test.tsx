import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { App } from "./App";
import { claim, customer, policy, stubApi, summary } from "./testing";

beforeEach(() => {
  window.location.hash = "";
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("shows the queue with each claim's state", async () => {
  stubApi({
    "/api/claims": [
      summary,
      {
        ...summary,
        claim_id: "CLM-1002",
        status: "decided",
        decision: { ...decisionFixture(), decision: "decline", payout: 0 },
      },
    ],
  });
  render(<App />);
  expect(await screen.findByRole("link", { name: "CLM-1001" })).toBeDefined();
  expect(screen.getAllByText("Maya Patel")).toHaveLength(2);
  expect(screen.getAllByText("$1,250.00", { selector: "td" })).toHaveLength(2);
  expect(screen.getByText("Decline $0.00")).toBeDefined();
  const counts = screen.getByRole("list", { name: "Claims by state" });
  expect(within(counts).getByText("Waiting").previousSibling?.textContent).toBe(
    "1",
  );
  expect(within(counts).getByText("Decided").previousSibling?.textContent).toBe(
    "1",
  );
});

it("says when the queue cannot be loaded", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
  render(<App />);
  expect(
    await screen.findByText("The claims could not be loaded."),
  ).toBeDefined();
});

function decisionFixture() {
  return {
    decision: "approve" as const,
    payout: 245,
    reason: "The delay is covered.",
    policy_section: "Section 3. Trip Delay",
    decided_at: "2026-12-12T10:00:00+00:00",
  };
}

it("shows a claim in full with its policy and history", async () => {
  stubApi({
    "/api/claims/CLM-1001": claim,
    "/api/policies/POL-2001": policy,
    "/api/customers/CUS-3001": customer,
  });
  window.location.hash = "#/claims/CLM-1001";
  render(<App />);
  expect(
    await screen.findByText("My flight home from Rome was canceled."),
  ).toBeDefined();
  expect(screen.getByText("Airport hotel")).toBeDefined();
  expect(screen.getByText("Total paid: $245.00.")).toBeDefined();
  expect(
    screen.getByText("The agent has not decided this claim yet."),
  ).toBeDefined();
  expect(await screen.findByText("Electronics plus")).toBeDefined();
  expect(await screen.findByText(/Checked bag arrived late/)).toBeDefined();
});

it("shows the agent's decision and the payment", async () => {
  stubApi({
    "/api/claims/CLM-1001": {
      ...claim,
      status: "decided",
      decision: decisionFixture(),
      payment: { amount: 245, paid_at: "2026-12-12T10:00:01+00:00" },
    },
    "/api/policies/POL-2001": { ...policy, add_ons: [] },
    "/api/customers/CUS-3001": { ...customer, previous_claims: [] },
  });
  window.location.hash = "#/claims/CLM-1001";
  render(<App />);
  expect(await screen.findByText("The delay is covered.")).toBeDefined();
  expect(screen.getByText("Section 3. Trip Delay")).toBeDefined();
  expect(screen.getByText("2026-12-12T10:00:01+00:00")).toBeDefined();
  expect(await screen.findByText("None")).toBeDefined();
  expect(await screen.findByText("No earlier claims")).toBeDefined();
});

it("says when a claim cannot be loaded", async () => {
  stubApi({});
  window.location.hash = "#/claims/CLM-0000";
  render(<App />);
  expect(
    await screen.findByText("Claim CLM-0000 could not be loaded."),
  ).toBeDefined();
});

it("follows the hash to a claim", async () => {
  stubApi({ "/api/claims": [summary], "/api/claims/CLM-1001": claim });
  render(<App />);
  await screen.findByRole("link", { name: "CLM-1001" });
  window.location.hash = "#/claims/CLM-1001";
  window.dispatchEvent(new HashChangeEvent("hashchange"));
  expect(await screen.findByText("Back to the queue")).toBeDefined();
});
