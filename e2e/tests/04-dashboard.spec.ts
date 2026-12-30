/**
 * Analytics dashboard E2E tests.
 */
import { test, expect } from "@playwright/test";
import { waitForChatReady, sendMessage, goToDashboard } from "./helpers";

test.describe("Analytics dashboard", () => {
  test("clicking Analytics tab shows dashboard panel", async ({ page }) => {
    await page.goto("/");
    await page.locator(".tab-btn").nth(1).click();
    await expect(page.locator("#dash-panel")).toBeVisible();
    await expect(page.locator("#chat-panel")).toBeHidden();
  });

  test("clicking Chat tab returns to chat", async ({ page }) => {
    await page.goto("/");
    await page.locator(".tab-btn").nth(1).click();
    await page.locator(".tab-btn").nth(0).click();
    await expect(page.locator("#chat-panel")).toBeVisible();
    await expect(page.locator("#dash-panel")).toBeHidden();
  });

  test("dashboard shows KPI cards", async ({ page }) => {
    await page.goto("/");
    await waitForChatReady(page);
    await sendMessage(page, "What is Alumnx?");
    await goToDashboard(page);

    await expect(page.locator("#kpi-convs")).toBeVisible();
    await expect(page.locator("#kpi-queries")).toBeVisible();
    await expect(page.locator("#kpi-tokens")).toBeVisible();
    await expect(page.locator("#kpi-cost")).toBeVisible();
  });

  test("KPI values are non-zero after a chat", async ({ page }) => {
    await page.goto("/");
    await waitForChatReady(page);
    await sendMessage(page, "Tell me about Vijender Pochampally");
    await goToDashboard(page);

    const convs = await page.locator("#kpi-convs").textContent();
    expect(Number(convs?.replace(/[^0-9]/g, ""))).toBeGreaterThan(0);
  });

  test("refresh button reloads dashboard data", async ({ page }) => {
    await page.goto("/");
    await page.locator(".tab-btn").nth(1).click();
    await page.waitForSelector("#dash-panel", { state: "visible" });

    const refreshBtn = page.locator("#refresh-dash");
    await expect(refreshBtn).toBeVisible();
    await refreshBtn.click();
    // After click, KPIs should still be visible (didn't crash)
    await expect(page.locator("#kpi-convs")).toBeVisible();
  });

  test("recent conversations table is present", async ({ page }) => {
    await page.goto("/");
    await waitForChatReady(page);
    await sendMessage(page, "What programs does Alumnx offer?");
    await goToDashboard(page);

    await expect(page.locator("#recent-tbody")).toBeVisible();
  });

  test("recent table has at least one row after chat", async ({ page }) => {
    await page.goto("/");
    await waitForChatReady(page);
    await sendMessage(page, "What is the FDE Accelerator?");
    await goToDashboard(page);

    const rows = page.locator("#recent-tbody tr");
    await expect(rows).toHaveCount({ gte: 1 } as any);
  });

  test("sentiment donut is present", async ({ page }) => {
    await page.goto("/");
    await page.locator(".tab-btn").nth(1).click();
    await expect(page.locator("#donut")).toBeVisible();
  });

  test("feedback source pills are present", async ({ page }) => {
    await page.goto("/");
    await page.locator(".tab-btn").nth(1).click();
    await expect(page.locator("#src-human")).toBeVisible();
    await expect(page.locator("#src-ai")).toBeVisible();
  });
});
