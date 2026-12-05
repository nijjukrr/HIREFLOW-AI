import { expect, test } from "@playwright/test";

const live = process.env.HIREFLOW_LIVE_ACCEPTANCE === "1";
const email = process.env.HIREFLOW_LIVE_EMAIL ?? "";
const password = process.env.HIREFLOW_LIVE_PASSWORD ?? "";
const sessionId = process.env.HIREFLOW_LIVE_SESSION_ID ?? "";

test.describe("running HireFlow stack", () => {
  test.skip(!live, "Set HIREFLOW_LIVE_ACCEPTANCE=1 for the isolated local runtime check");

  for (const width of [375, 768, 1440]) {
    test(`synthetic recruiter navigation has no page overflow at ${width}px`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.goto("http://localhost:5173/login");
      await page.getByLabel("Work email").fill(email);
      await page.getByLabel("Password").fill(password);
      await page.getByRole("button", { name: "Sign in" }).click();
      await expect(page).toHaveURL("http://localhost:5173/");
      await expect(page.getByRole("navigation", { name: "Primary navigation" })).toBeVisible();

      for (const path of [
        "/jobs",
        "/candidates",
        "/interviews",
        "/scheduling",
        "/evaluation-lab",
        "/execution-audit",
        `/interviews/${sessionId}`,
      ]) {
        await page.goto(`http://localhost:5173${path}`);
        await expect(page.locator("body")).not.toBeEmpty();
        const dimensions = await page.evaluate(() => ({
          clientWidth: document.documentElement.clientWidth,
          scrollWidth: document.documentElement.scrollWidth,
        }));
        expect(dimensions.scrollWidth).toBeLessThanOrEqual(dimensions.clientWidth);
      }
    });
  }
});
