import { expect, test } from "@playwright/test";

test("product landing, icon and demo handoff work on a narrow phone", async ({ page, request }) => {
  await page.goto("/new-workspace");
  await page.getByLabel("Business name").fill("Studio sandbox");
  await page.getByRole("button", { name: "Create workspace" }).click();
  await expect(page.getByRole("heading", { name: "Import performance data" })).toBeVisible();

  await page.setViewportSize({ width: 320, height: 760 });
  await page.goto("/welcome");
  await expect(page.getByRole("heading", { name: "Know where to spend next." })).toBeVisible();
  await expect(page.getByAltText(/Adwise dashboard with synthetic campaign metrics/)).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
  const icon = await page.locator('link[rel="icon"]').first().getAttribute("href");
  expect(icon).toMatch(/icon\.png/);
  const iconResponse = await request.get(new URL(icon!, page.url()).href);
  expect(iconResponse.ok()).toBeTruthy();

  await page.getByRole("link", { name: "Open synthetic demo" }).click();
  await expect(page.getByText("Synthetic demo", { exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Performance trend" })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
});
