/**
 * Basic page load tests — no API calls needed, just static HTML.
 */
import { test, expect } from "@playwright/test";

test.describe("Page load", () => {
  test("root serves the chat UI", async ({ page }) => {
    await page.goto("/");
    await expect(page).toHaveTitle(/Alumnx/i);
  });

  test("chat tab is active by default", async ({ page }) => {
    await page.goto("/");
    const chatBtn = page.locator(".tab-btn").first();
    await expect(chatBtn).toHaveClass(/active/);
  });

  test("chat panel is visible on load", async ({ page }) => {
    await page.goto("/");
    await expect(page.locator("#chat-panel")).toBeVisible();
  });

  test("analytics panel is hidden on load", async ({ page }) => {
    await page.goto("/");
    await expect(page.locator("#dash-panel")).toBeHidden();
  });

  test("message input is present", async ({ page }) => {
    await page.goto("/");
    await expect(page.locator("#msg-input")).toBeVisible();
  });

  test("send button is present", async ({ page }) => {
    await page.goto("/");
    await expect(page.locator("#send-btn")).toBeVisible();
  });

  test("attach button is present", async ({ page }) => {
    await page.goto("/");
    await expect(page.locator("#attach-btn")).toBeVisible();
  });

  test("health endpoint returns ok", async ({ request }) => {
    const r = await request.get("/health");
    expect(r.ok()).toBeTruthy();
    expect(await r.json()).toMatchObject({ status: "ok" });
  });

  test("welcome bubble appears on load", async ({ page }) => {
    await page.goto("/");
    // Allow time for JS init
    await page.waitForSelector(".bubble", { timeout: 10_000 });
    const bubbles = await page.locator(".bubble").allTextContents();
    expect(bubbles.some((b) => b.includes("Alumnx"))).toBeTruthy();
  });
});
