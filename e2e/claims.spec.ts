import { expect, test, type APIRequestContext } from "@playwright/test";

test.describe.configure({ mode: "serial" });

const api = "http://127.0.0.1:8001/api";

async function approve(
  request: APIRequestContext,
  claimId: string,
  payout: number,
) {
  await request.post(`${api}/claims/${claimId}/start`);
  await request.post(`${api}/claims/${claimId}/decision`, {
    data: {
      decision: "approve",
      payout,
      reason: "The loss is covered by the wording.",
      policy_section: "Section 5. Baggage and Personal Effects",
    },
  });
}

test("the queue shows every claim waiting", async ({ page }) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Claims queue" }),
  ).toBeVisible();
  await expect(page.locator("tbody tr")).toHaveCount(25);
  const counts = page.getByRole("list", { name: "Claims by state" });
  await expect(counts.getByRole("listitem").first()).toHaveText("25Waiting");
});

test("a claim's page shows the claim in full", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "CLM-1001" }).click();
  await expect(
    page.getByText(/My flight home from Rome on June 18/),
  ).toBeVisible();
  await expect(page.getByText("Airport hotel, one night")).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Meridian Air cancellation notice" }),
  ).toBeVisible();
  await expect(page.getByText("POL-2001")).toBeVisible();
  await expect(
    page.getByText(/Checked bag arrived 30 hours late/),
  ).toBeVisible();
});

test("the agent's steps appear while it works", async ({ page, request }) => {
  await page.goto("/#/claims/CLM-1004");
  await expect(page.getByText("No steps yet.")).toBeVisible();
  await request.post(`${api}/claims/CLM-1004/start`);
  await request.post(`${api}/claims/CLM-1004/steps`, {
    data: { kind: "tool_call", text: 'get_claim({"claim_id": "CLM-1004"})' },
  });
  await expect(
    page.getByText('get_claim({"claim_id": "CLM-1004"})'),
  ).toBeVisible();
  await expect(page.locator(".badge")).toHaveText("In progress");
});

test("a handler signs off a payout over $1,000", async ({ page, request }) => {
  await approve(request, "CLM-1002", 1050);
  const pay = await request.post(`${api}/claims/CLM-1002/pay`, {
    data: { amount: 1050 },
  });
  expect(pay.status()).toBe(409);

  await page.goto("/#/claims/CLM-1002");
  await expect(page.locator(".badge")).toHaveText("Waiting for sign-off");
  await page.getByRole("combobox", { name: "Handler" }).selectOption("HND-03");
  await page.getByRole("button", { name: "Sign off and pay" }).click();
  await expect(page.getByText(/Signed off by Priya Raman/)).toBeVisible();
  await expect(page.getByText(/Paid \$1,050\.00/)).toBeVisible();
  await expect(page.locator(".badge")).toHaveText("Decided");
});

test("the agent's instructions are shown read only", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Instructions" }).click();
  await expect(page.getByText(/You are the UnderCover Agent/)).toBeVisible();
  await expect(page.getByRole("button")).toHaveCount(0);
  await expect(page.getByRole("textbox")).toHaveCount(0);
});
