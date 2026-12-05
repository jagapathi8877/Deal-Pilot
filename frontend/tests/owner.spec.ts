import { expect, test } from "@playwright/test";
test("signed-in owner reviews a versioned approval and opens the calendar", async ({
  page,
}) => {
  const id = "00000000-0000-4000-8000-000000000001";
  const now = Math.floor(Date.now() / 1000);
  const enc = (o: unknown) =>
    Buffer.from(JSON.stringify(o)).toString("base64url");
  const token =
    enc({ alg: "HS256", typ: "JWT" }) +
    "." +
    enc({
      sub: id,
      role: "authenticated",
      aud: "authenticated",
      iat: now,
      exp: now + 3600,
    }) +
    ".fixture";
  const user = {
    id,
    aud: "authenticated",
    role: "authenticated",
    email: "owner@example.invalid",
    app_metadata: { provider: "email" },
    user_metadata: {},
    created_at: new Date().toISOString(),
    identities: [],
  };
  await page.route("**/auth/v1/token?**", (r) =>
    r.fulfill({
      json: {
        access_token: token,
        token_type: "bearer",
        expires_in: 3600,
        refresh_token: "local-test",
        user,
      },
    }),
  );
  await page.route("**/auth/v1/user", (r) => r.fulfill({ json: user }));
  await page.route("**/api/me", (r) =>
    r.fulfill({ json: { business: id, role: "owner" } }),
  );
  await page.route("**/api/desk/overview", (r) =>
    r.fulfill({ json: { enquiries: 1, confirmed: 0, contribution_paise: 0 } }),
  );
  let state = "pending";
  await page.route("**/api/desk/approvals", (r) =>
    r.fulfill({
      json: [
        {
          id,
          kind: "booking",
          quote_version: 2,
          policy_version: 1,
          amount_paise: 50000000,
          state,
          expires_at: "2027-02-10",
        },
      ],
    }),
  );
  await page.route("**/api/approvals/" + id, (r) => {
    expect(r.request().postDataJSON()).toMatchObject({
      decision: "approved",
      partner_reference: "synthetic partner receipt",
    });
    state = "approved";
    return r.fulfill({ json: { state } });
  });
  await page.route("**/api/desk/calendar", (r) =>
    r.fulfill({
      json: [
        {
          id,
          venue: "Bommuru Grand Hall",
          status: "awaiting_payment",
          starts_at: "2027-02-14T09:00:00+05:30",
          ends_at: "2027-02-14T17:00:00+05:30",
        },
      ],
    }),
  );
  await page.goto("/");
  await page.getByRole("button", { name: "Open Owner Desk" }).click();
  await page.getByLabel("Email", { exact: true }).fill("owner@example.invalid");
  await page.getByLabel("Password").fill("fixture-only");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await page.getByRole("button", { name: "Approvals", exact: true }).click();
  await page
    .getByLabel("Partner confirmation reference")
    .fill("synthetic partner receipt");
  await page.getByRole("button", { name: "Approve", exact: true }).click();
  await expect(
    page.getByRole("cell", { name: "approved", exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Calendar", exact: true }).click();
  await expect(
    page.getByRole("cell", { name: "Bommuru Grand Hall", exact: true }),
  ).toBeVisible();
});
