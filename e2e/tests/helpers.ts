import { Page } from "@playwright/test";

/** Wait for the chat UI to fully load (welcome bubble visible). */
export async function waitForChatReady(page: Page) {
  await page.waitForSelector(".bubble", { timeout: 15_000 });
}

/** Type a message and press Enter, return after the bot reply appears. */
export async function sendMessage(page: Page, text: string) {
  const input = page.locator("#msg-input");
  await input.fill(text);
  await input.press("Enter");
  // Wait for the typing indicator to disappear (bot finished responding)
  await page.waitForFunction(
    () => {
      const t = document.getElementById("typing");
      return t && t.style.display === "none";
    },
    { timeout: 20_000 }
  );
}

/** Get all visible bubble text contents. */
export async function getBubbles(page: Page): Promise<string[]> {
  const bubbles = await page.locator(".bubble").allTextContents();
  return bubbles.map((b) => b.trim());
}

/** Switch to the Analytics tab. */
export async function goToDashboard(page: Page) {
  await page.locator(".tab-btn").nth(1).click();
  // Wait for at least one KPI value to be populated
  await page.waitForFunction(
    () => document.getElementById("kpi-convs")?.textContent !== "—",
    { timeout: 10_000 }
  );
}
