/**
 * Feedback button E2E tests.
 */
import { test, expect } from "@playwright/test";
import { waitForChatReady, sendMessage } from "./helpers";

test.describe("Feedback buttons", () => {
  test.beforeEach(async ({ page }) => {
    await page.goto("/");
    await waitForChatReady(page);
    await sendMessage(page, "What programs does Alumnx offer?");
    // Wait for feedback buttons to appear after history reload
    await page.waitForSelector(".fb-btn", { timeout: 15_000 });
  });

  test("three feedback buttons are shown per bot message", async ({ page }) => {
    // Each feedback-row has 3 buttons
    const rows = page.locator(".feedback-row").first();
    await expect(rows.locator(".fb-btn")).toHaveCount(3);
  });

  test("clicking happy marks it selected", async ({ page }) => {
    const happyBtn = page.locator(".fb-btn").first();
    await happyBtn.click();
    await expect(happyBtn).toHaveClass(/selected/);
  });

  test("clicking a button deselects others in the row", async ({ page }) => {
    const row = page.locator(".feedback-row").first();
    const btns = row.locator(".fb-btn");

    // Click neutral (second button)
    await btns.nth(1).click();
    await expect(btns.nth(1)).toHaveClass(/selected/);
    // First and third should NOT be selected
    await expect(btns.nth(0)).not.toHaveClass(/selected/);
    await expect(btns.nth(2)).not.toHaveClass(/selected/);
  });
});
