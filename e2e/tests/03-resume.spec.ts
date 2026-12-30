/**
 * Resume upload E2E tests.
 * Uses a minimal synthetic PDF so no real file is needed.
 */
import { test, expect } from "@playwright/test";
import * as path from "path";
import * as fs from "fs";
import * as os from "os";

/** Create a minimal valid PDF in a temp file and return its path. */
function createTempPdf(): string {
  const content = `%PDF-1.4
1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj
2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj
3 0 obj<</Type/Page/MediaBox[0 0 612 792]/Parent 2 0 R/Resources<<>>>>endobj
xref
0 4
0000000000 65535 f 
0000000009 00000 n 
0000000058 00000 n 
0000000115 00000 n 
trailer<</Size 4/Root 1 0 R>>
startxref
217
%%EOF`;
  const tmpPath = path.join(os.tmpdir(), `test_resume_${Date.now()}.pdf`);
  fs.writeFileSync(tmpPath, content);
  return tmpPath;
}

test.describe("Resume upload", () => {
  test("file strip appears after selecting a file", async ({ page }) => {
    await page.goto("/");
    await page.waitForSelector(".bubble", { timeout: 10_000 });

    const tmpPdf = createTempPdf();
    try {
      const [fileChooser] = await Promise.all([
        page.waitForEvent("filechooser"),
        page.locator("#attach-btn").click(),
      ]);
      await fileChooser.setFiles(tmpPdf);
      await expect(page.locator("#file-strip")).toBeVisible();
    } finally {
      fs.unlinkSync(tmpPdf);
    }
  });

  test("file name shown in strip", async ({ page }) => {
    await page.goto("/");
    await page.waitForSelector(".bubble", { timeout: 10_000 });

    const tmpPdf = createTempPdf();
    try {
      const [fileChooser] = await Promise.all([
        page.waitForEvent("filechooser"),
        page.locator("#attach-btn").click(),
      ]);
      await fileChooser.setFiles(tmpPdf);
      await expect(page.locator("#file-name-txt")).toContainText(".pdf");
    } finally {
      fs.unlinkSync(tmpPdf);
    }
  });

  test("remove button clears the file strip", async ({ page }) => {
    await page.goto("/");
    await page.waitForSelector(".bubble", { timeout: 10_000 });

    const tmpPdf = createTempPdf();
    try {
      const [fileChooser] = await Promise.all([
        page.waitForEvent("filechooser"),
        page.locator("#attach-btn").click(),
      ]);
      await fileChooser.setFiles(tmpPdf);
      await expect(page.locator("#file-strip")).toBeVisible();

      await page.locator("#file-strip .remove-btn").click();
      await expect(page.locator("#file-strip")).toBeHidden();
    } finally {
      fs.unlinkSync(tmpPdf);
    }
  });

  test("caption can be typed while file is attached", async ({ page }) => {
    await page.goto("/");
    await page.waitForSelector(".bubble", { timeout: 10_000 });

    const tmpPdf = createTempPdf();
    try {
      const [fileChooser] = await Promise.all([
        page.waitForEvent("filechooser"),
        page.locator("#attach-btn").click(),
      ]);
      await fileChooser.setFiles(tmpPdf);
      // Input should still be editable
      const input = page.locator("#msg-input");
      await input.fill("Please review my resume");
      await expect(input).toHaveValue("Please review my resume");
    } finally {
      fs.unlinkSync(tmpPdf);
    }
  });

  test("resume upload flow shows analysis result", async ({ page }) => {
    await page.goto("/");
    await page.waitForSelector(".bubble", { timeout: 10_000 });

    const tmpPdf = createTempPdf();
    try {
      const [fileChooser] = await Promise.all([
        page.waitForEvent("filechooser"),
        page.locator("#attach-btn").click(),
      ]);
      await fileChooser.setFiles(tmpPdf);

      // Send — this triggers the real API call
      await page.locator("#send-btn").click();

      // Wait for the typing indicator to clear
      await page.waitForFunction(
        () => document.getElementById("typing")?.style.display === "none",
        { timeout: 30_000 }
      );

      const bubbles = await page.locator(".bubble").allTextContents();
      // The bot should have replied with something
      expect(bubbles.length).toBeGreaterThan(1);
    } finally {
      try { fs.unlinkSync(tmpPdf); } catch {}
    }
  });
});
