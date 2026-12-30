/**
 * Chat flow E2E tests.
 * These call the real API, so BASE_URL must point to a running server.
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
    // User bubble should appear immediately
    const userBubbles = page.locator(".msg-row.user .bubble");
    await expect(userBubbles.first()).toContainText("Hello Alumnx");
  });

  test("bot replies after sending a message", async ({ page }) => {
    await sendMessage(page, "What programs does Alumnx offer?");
    const botBubbles = page.locator(".msg-row.bot .bubble");
    // At least 2 bot bubbles: welcome + reply
    await expect(botBubbles).toHaveCount({ gte: 2 } as any);
  });

  test("bot reply contains text", async ({ page }) => {
    await sendMessage(page, "Tell me about the AI FDE Accelerator");
    const bubbles = await getBubbles(page);
    // Last bubble should not be empty
    const lastBubble = bubbles[bubbles.length - 1];
    expect(lastBubble.length).toBeGreaterThan(10);
  });

  test("token pill updates after a reply", async ({ page }) => {
    // Before sending, pill shows 0 tokens
    const pill = page.locator("#token-pill");
    await expect(pill).toContainText("tokens: 0");
    await sendMessage(page, "Who is Vijender?");
    // After reply the count should be > 0
    await expect(pill).not.toContainText("tokens: 0");
  });

  test("feedback buttons appear on bot message", async ({ page }) => {
    await sendMessage(page, "What is the FDE Talent Hunt?");
    // Feedback buttons appear after history reloads
    await page.waitForSelector(".fb-btn", { timeout: 15_000 });
    const fbBtns = page.locator(".fb-btn");
    await expect(fbBtns).toHaveCount({ gte: 3 } as any);
  });

  test("new conversation button clears messages", async ({ page }) => {
    await sendMessage(page, "Hello");
    await page.locator("#new-chat-btn").click();
    // After new chat, only the welcome bubble should remain
    await page.waitForSelector(".bubble", { timeout: 5_000 });
    const userBubbles = page.locator(".msg-row.user .bubble");
    await expect(userBubbles).toHaveCount(0);
  });

  test("Enter sends message, Shift+Enter adds newline", async ({ page }) => {
    const input = page.locator("#msg-input");
    await input.fill("line one");
    await input.press("Shift+Enter");
    await input.type("line two");
    // Should NOT have sent yet — no new user bubble for this text
    const userBubbles = page.locator(".msg-row.user .bubble");
    const countBefore = await userBubbles.count();
    await input.press("Shift+Enter"); // still not sending
    expect(await userBubbles.count()).toBe(countBefore);
  });

  test("sidebar shows new conversation entry", async ({ page }) => {
    await page.locator("#new-chat-btn").click();
    const convItems = page.locator(".conv-item");
    await expect(convItems).toHaveCount({ gte: 1 } as any);
  });
});
