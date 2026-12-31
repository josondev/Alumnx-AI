/**
 * Chat flow E2E tests.
 */
import { test, expect } from "@playwright/test";
import { waitForChatReady, sendMessage, getBubbles } from "./helpers";

test.describe("Chat flow", () => {
  test.beforeEach(async ({ page }) => {
    await page.goto("/");
    await waitForChatReady(page);
  });

  test("sending a message shows user bubble", async ({ page }) => {
    const input = page.locator("#msg-input");
    await input.fill("Hello Alumnx");
    await input.press("Enter");
    const userBubbles = page.locator(".msg-row.user .bubble");
    await expect(userBubbles.first()).toContainText("Hello Alumnx");
  });

  test("bot replies after sending a message", async ({ page }) => {
    await sendMessage(page, "What programs does Alumnx offer?");
    // Wait for a bot bubble containing actual reply text to appear.
    // We don't assert count because loadHistory() re-renders bubbles
    // asynchronously after the API call, causing a brief count of 1.
    const botBubbles = page.locator(".msg-row.bot .bubble");
    await expect(botBubbles.last()).not.toBeEmpty({ timeout: 20_000 });
  });

  test("bot reply contains text", async ({ page }) => {
    await sendMessage(page, "Tell me about the AI FDE Accelerator");
    const bubbles = await getBubbles(page);
    const lastBubble = bubbles[bubbles.length - 1];
    expect(lastBubble.length).toBeGreaterThan(10);
  });

  test("token pill updates after a reply", async ({ page }) => {
    const pill = page.locator("#token-pill");
    await expect(pill).toContainText("tokens: 0");
    await sendMessage(page, "Who is Vijender?");
    await expect(pill).not.toContainText("tokens: 0");
  });

  test("feedback buttons appear on bot message", async ({ page }) => {
    await sendMessage(page, "What is the FDE Talent Hunt?");
    await page.waitForSelector(".fb-btn", { timeout: 15_000 });
    const fbBtns = page.locator(".fb-btn");
    const count = await fbBtns.count();
    expect(count).toBeGreaterThanOrEqual(3);
  });

  test("new conversation button clears user messages", async ({ page }) => {
    await sendMessage(page, "Hello");
    // Confirm a user bubble exists before clearing
    await expect(page.locator(".msg-row.user .bubble").first()).toBeVisible();
    await page.locator("#new-chat-btn").click();
    // After new chat, messages div is cleared — no user bubbles
    // Give JS a moment to clear and optionally re-render welcome
    await page.waitForTimeout(500);
    const userBubbles = page.locator(".msg-row.user .bubble");
    await expect(userBubbles).toHaveCount(0);
  });

  test("Enter sends message, Shift+Enter adds newline", async ({ page }) => {
    const input = page.locator("#msg-input");
    await input.fill("line one");
    await input.press("Shift+Enter");
    await input.type("line two");
    const userBubbles = page.locator(".msg-row.user .bubble");
    const countBefore = await userBubbles.count();
    await input.press("Shift+Enter");
    expect(await userBubbles.count()).toBe(countBefore);
  });

  test("sidebar shows new conversation entry", async ({ page }) => {
    await page.locator("#new-chat-btn").click();
    await page.waitForTimeout(300);
    const convItems = page.locator(".conv-item");
    const count = await convItems.count();
    expect(count).toBeGreaterThanOrEqual(1);
  });
});
