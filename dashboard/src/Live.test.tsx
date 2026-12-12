import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
} from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { Claim, Step } from "./api";
import { App } from "./App";
import {
  claim,
  customer,
  decision,
  handlers,
  policy,
  stubApi,
} from "./testing";

beforeEach(() => {
  window.location.hash = "#/claims/CLM-1001";
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const base = {
  "/api/policies/POL-2001": policy,
  "/api/customers/CUS-3001": customer,
  "/api/handlers": handlers,
};

function step(step_id: number, kind: string, text: string): Step {
  return { step_id, kind, text, created_at: "2026-12-12T10:00:00+00:00" };
}

it("shows the agent's steps as they arrive and stops polling at its answer", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  const states: Claim[] = [
    { ...claim, status: "in_progress" },
    { ...claim, status: "in_progress" },
  ];
  const steps = [
    [step(1, "tool_call", 'get_claim({"claim_id": "CLM-1001"})')],
    [
      step(1, "tool_call", 'get_claim({"claim_id": "CLM-1001"})'),
      step(2, "answer", "The claim is approved."),
    ],
  ];
  const fetchMock = stubApi({
    ...base,
    "/api/claims/CLM-1001": () =>
      states.shift() ?? { ...claim, status: "decided", decision },
    "/api/claims/CLM-1001/steps": () =>
      steps.length > 1 ? steps.shift() : steps[0],
  });
  render(<App />);
  expect(
    await screen.findByText('get_claim({"claim_id": "CLM-1001"})'),
  ).toBeDefined();
  expect(screen.getByText("Called")).toBeDefined();

  await act(() => vi.advanceTimersByTimeAsync(1000));
  expect(await screen.findByText("The claim is approved.")).toBeDefined();
  expect(screen.getByText("Decided", { selector: ".badge" })).toBeDefined();

  const claimCalls = () =>
    fetchMock.mock.calls.filter(([path]) => path === "/api/claims/CLM-1001")
      .length;
  const before = claimCalls();
  await act(() => vi.advanceTimersByTimeAsync(5000));
  expect(claimCalls()).toBe(before);
});

it("shows that a claim has no steps yet", async () => {
  stubApi({
    ...base,
    "/api/claims/CLM-1001": claim,
    "/api/claims/CLM-1001/steps": [],
  });
  render(<App />);
  expect(await screen.findByText("No steps yet.")).toBeDefined();
});

it("signs off a held payout", async () => {
  let current: Claim = { ...claim, status: "awaiting_sign_off", decision };
  const fetchMock = stubApi({
    ...base,
    "/api/claims/CLM-1001": () => current,
    "/api/claims/CLM-1001/steps": [],
    "POST /api/claims/CLM-1001/sign-off": () => {
      current = {
        ...current,
        status: "decided",
        sign_off: {
          handler_id: "HND-02",
          signed_off_at: "2026-12-12T11:00:00+00:00",
        },
        payment: { amount: 1250, paid_at: "2026-12-12T11:00:00+00:00" },
      };
      return current;
    },
  });
  render(<App />);
  const select = await screen.findByRole("combobox", { name: "Handler" });
  expect(
    await screen.findByRole("option", { name: "Dana Whitfield" }),
  ).toBeDefined();
  expect(screen.queryByRole("option", { name: "Trainee" })).toBeNull();
  fireEvent.change(select, { target: { value: "HND-02" } });
  fireEvent.click(screen.getByRole("button", { name: "Sign off and pay" }));

  expect(
    await screen.findByText(/Signed off by Marcus Oyelaran/),
  ).toBeDefined();
  expect(screen.queryByRole("button", { name: "Sign off and pay" })).toBeNull();
  const signOff = fetchMock.mock.calls.find(
    ([path, init]) => path.endsWith("/sign-off") && init?.method === "POST",
  );
  expect(signOff?.[1]?.body).toBe(JSON.stringify({ handler_id: "HND-02" }));
});

it("says when a sign-off fails", async () => {
  stubApi({
    ...base,
    "/api/claims/CLM-1001": { ...claim, status: "awaiting_sign_off", decision },
    "/api/claims/CLM-1001/steps": [],
  });
  render(<App />);
  await screen.findByRole("option", { name: "Dana Whitfield" });
  fireEvent.click(screen.getByRole("button", { name: "Sign off and pay" }));
  expect((await screen.findByRole("alert")).textContent).toContain(
    "did not go through",
  );
});

it("shows the agent's instructions, read only", async () => {
  stubApi({ "/api/instructions": { text: "You are the UnderCover Agent." } });
  window.location.hash = "#/instructions";
  render(<App />);
  expect(
    await screen.findByText("You are the UnderCover Agent."),
  ).toBeDefined();
  expect(screen.queryByRole("textbox")).toBeNull();
  expect(screen.queryByRole("button")).toBeNull();
});
