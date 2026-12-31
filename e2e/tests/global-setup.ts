/**
 * Global setup: wake the Render free-tier instance before any tests run.
 * Render shows "Application loading" page during cold start (~30s).
 * We poll /health until it returns {"status":"ok"}, then proceed.
 */
import { request } from "@playwright/test";

async function globalSetup() {
  const baseURL = process.env.BASE_URL || "http://localhost:8000";
  const context = await request.newContext({ baseURL });

  const maxAttempts = 24;   // 24 × 5s = 2 min max wait
  const intervalMs  = 5_000;

  console.log(`\n⏳ Waiting for app at ${baseURL} to wake up...`);

  for (let i = 1; i <= maxAttempts; i++) {
    try {
      const res = await context.get("/health", { timeout: 5_000 });
      if (res.ok()) {
        const body = await res.json();
        if (body?.status === "ok") {
          console.log(`✅ App is ready (attempt ${i})\n`);
          await context.dispose();
          return;
        }
      }
    } catch {
      // Connection refused or timeout — still waking up
    }
    console.log(`   attempt ${i}/${maxAttempts} — not ready yet, retrying in 5s...`);
    await new Promise((r) => setTimeout(r, intervalMs));
  }

  await context.dispose();
  throw new Error(`App at ${baseURL} did not become ready within ${maxAttempts * intervalMs / 1000}s`);
}

export default globalSetup;
