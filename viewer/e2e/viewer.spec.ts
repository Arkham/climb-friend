import { expect, test } from "@playwright/test";

test("viewer renders overlay and scrubs", async ({ page }) => {
  await page.goto("/");
  await page.waitForSelector("#video");
  await page.waitForTimeout(1500);
  const nonBlank = await page.evaluate(() => {
    const c = document.getElementById("overlay") as HTMLCanvasElement;
    const ctx = c.getContext("2d")!;
    const { data } = ctx.getImageData(0, 0, c.width, c.height);
    for (let i = 3; i < data.length; i += 4) if (data[i] !== 0) return true;
    return false;
  });
  expect(nonBlank).toBe(true);

  await expect(page.locator("#stats")).toContainText("%");

  await page.locator("#timeline").click({ position: { x: 5, y: 10 } });
  await page.waitForTimeout(300);
});

test("threshold slider re-colors without reload", async ({ page }) => {
  await page.goto("/");
  await page.waitForTimeout(1000);
  const before = await page.locator("#stats").innerText();
  await page.locator("#rthr").fill("80");
  await page.dispatchEvent("#rthr", "input");
  await page.waitForTimeout(300);
  const after = await page.locator("#stats").innerText();
  expect(after).not.toEqual(before);
});

test("export produces a non-empty webm download", async ({ page }) => {
  await page.goto("/");
  await page.waitForTimeout(1000);
  await page.locator("#trimend").fill("300");
  await page.dispatchEvent("#trimend", "input");
  const downloadPromise = page.waitForEvent("download", { timeout: 45000 });
  await page.locator("#export").click();
  const download = await downloadPromise;
  const path = await download.path();
  const fs = await import("node:fs");
  expect(fs.statSync(path!).size).toBeGreaterThan(1000);
});
