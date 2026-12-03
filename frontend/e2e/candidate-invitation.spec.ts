import { expect, test, type Page, type Route } from "@playwright/test";

const details = {
  organization_name: "Synthetic Hiring Org",
  candidate_display_name: "Synthetic Candidate",
  destination_email_masked: "s*******@example.com",
  job_title: "Platform Engineer",
  stage: "Technical screen",
  interview_type: "technical",
  scheduled_at: "2026-12-10T10:00:00Z",
  timezone: "Asia/Kolkata",
  duration_minutes: 45,
  invitation_status: "redeemed",
  consent_status: "not_recorded",
};
const notice = {
  version: "interview-processing-v1",
  title: "Interview recording and AI processing consent",
  body: "Recording, transcription, answer-evidence analysis and summaries require consent.",
  purposes: ["audio_recording", "speech_transcription", "ai_answer_evidence"],
  content_checksum: "a".repeat(64),
};

async function fulfill(route: Route, body: unknown, status = 200) {
  await route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });
}

async function mockCandidateApi(page: Page) {
  let current = { ...details };
  await page.route("**/api/v1/candidate-access/**", async (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path.endsWith("/exchange")) return fulfill(route, { csrf_token: "synthetic-csrf", expires_at: "2026-12-10T11:00:00Z" });
    if (path.endsWith("/consent-notice")) return fulfill(route, notice);
    if (path.endsWith("/invitation-decision")) { current = { ...current, invitation_status: "accepted" }; return fulfill(route, current); }
    if (path.endsWith("/consent-decision")) { current = { ...current, consent_status: "accepted" }; return fulfill(route, { decision: "accepted", notice_version: notice.version }); }
    if (path.endsWith("/consent-revocation")) { current = { ...current, consent_status: "revoked" }; return fulfill(route, { decision: "revoked", notice_version: notice.version }); }
    if (path.endsWith("/interview")) return fulfill(route, current);
    return fulfill(route, { detail: "Unhandled synthetic candidate route" }, 500);
  });
}

for (const width of [375, 768, 1440]) {
  test(`candidate journey is responsive at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await mockCandidateApi(page);
    await page.goto("/join#token=synthetic-token-value-with-32-bytes-minimum");
    await expect(page).toHaveURL(/\/join$/);
    await expect(page.getByRole("heading", { name: "Platform Engineer" })).toBeVisible();
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true);
    await page.getByRole("button", { name: "Accept invitation" }).click();
    await expect(page.getByRole("heading", { name: notice.title })).toBeVisible();
    await page.getByRole("button", { name: "Accept consent" }).click();
    await expect(page.getByText("Consent accepted")).toBeVisible();
    page.once("dialog", (dialog) => dialog.accept());
    await page.getByRole("button", { name: "Revoke consent" }).click();
    await expect(page.getByText("Consent revoked")).toBeVisible();
  });
}
