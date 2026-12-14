import { expect, test } from "@playwright/test";

test("demo plays on demand, closes cleanly and works on a narrow phone", async ({ page }) => {
  const requests: string[] = [];
  page.on("request", request => {
    if (request.url().endsWith(".mp4")) requests.push(request.url());
  });
  await page.goto("/welcome");
  const play = page.getByRole("button", { name: /Watch product demo/ });
  const dialog = page.getByRole("dialog", { name: "Adwise AI product demo" });
  const video = page.locator("video");
  await expect(play).toBeVisible();
  expect(requests).toHaveLength(0);
  await play.click();
  await expect(dialog).toBeVisible();
  await expect.poll(() => video.evaluate((el: HTMLVideoElement) => el.currentTime)).toBeGreaterThan(0);
  expect(await video.evaluate((el: HTMLVideoElement) => el.duration)).toBeCloseTo(50, 1);
  await video.evaluate((el: HTMLVideoElement) => { el.currentTime = 40; });
  await expect.poll(() => video.evaluate((el: HTMLVideoElement) => el.currentTime)).toBeGreaterThan(40);
  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
  await expect(play).toBeFocused();
  await expect.poll(() => video.evaluate((el: HTMLVideoElement) => el.paused && !el.hasAttribute("src"))).toBe(true);

  await page.setViewportSize({ width: 320, height: 760 });
  await page.goto("/");
  await play.click();
  await expect(dialog).toBeVisible();
  await expect.poll(() => video.evaluate((el: HTMLVideoElement) => el.currentTime)).toBeGreaterThan(0);
  expect(await dialog.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
  await dialog.getByRole("button", { name: "Close demo" }).click();
  await expect(dialog).toBeHidden();
});
