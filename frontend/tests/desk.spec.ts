import { test, expect } from "@playwright/test";
test("inspect the 700-guest stage and enter the private desk", async ({
  page,
}) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Business overview" }),
  ).toBeVisible();
  await page.getByLabel("Walkthrough stage").selectOption("5");
  await expect(page.getByText(/Quotation v2: ₹5,00,000/)).toBeVisible();
  await page.getByRole("button", { name: "Open Owner Desk" }).click();
  await expect(page.getByLabel("Password")).toBeVisible();
});
test("mobile login form is reachable", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await page.getByRole("button", { name: "Open Owner Desk" }).click();
  await expect(
    page.getByRole("button", { name: "Sign in", exact: true }),
  ).toBeInViewport();
});
