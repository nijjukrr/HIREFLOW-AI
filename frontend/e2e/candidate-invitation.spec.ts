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
  let live: Record<string, unknown> | null = null;
  await page.route("**/api/v1/candidate-access/**", async (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path.endsWith("/exchange")) return fulfill(route, { csrf_token: "synthetic-csrf", expires_at: "2026-12-10T11:00:00Z" });
    if (path.endsWith("/consent-notice")) return fulfill(route, notice);
    if (path.endsWith("/invitation-decision")) { current = { ...current, invitation_status: "accepted" }; return fulfill(route, current); }
    if (path.endsWith("/consent-decision")) { current = { ...current, consent_status: "accepted" }; return fulfill(route, { decision: "accepted", notice_version: notice.version }); }
    if (path.endsWith("/consent-revocation")) { current = { ...current, consent_status: "revoked" }; return fulfill(route, { decision: "revoked", notice_version: notice.version }); }
    if (path.endsWith("/live/start")) {
      live = {
        id: "live-1", status: "in_progress", current_position: 1, approved_question_count: 2,
        interview_type: "technical", difficulty: "standard", max_follow_up_questions: 2,
        started_at: "2026-12-10T10:00:00Z", completed_at: null, version: 1,
        questions: [
          { id: "progress-1", position: 1, question_text: "Describe a resilient API you built.", state: "active", attempt_count: 0, has_recording: false, recovery_reason: null },
          { id: "progress-2", position: 2, question_text: null, state: "pending", attempt_count: 0, has_recording: false, recovery_reason: null },
        ],
        current_question: { id: "progress-1", position: 1, question_text: "Describe a resilient API you built.", state: "active", attempt_count: 0, has_recording: false, recovery_reason: null },
      };
      return fulfill(route, live, 201);
    }
    if (path.endsWith("/live")) return live ? fulfill(route, live) : fulfill(route, { detail: "The live interview has not started" }, 404);
    if (path.endsWith("/interview")) return fulfill(route, current);
    return fulfill(route, { detail: "Unhandled synthetic candidate route" }, 500);
  });
}

test("candidate starts and restores the approved-question workflow on mobile", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 900 });
  await mockCandidateApi(page);
  await page.goto("/join#token=synthetic-token-value-with-32-bytes-minimum");
  await page.getByRole("button", { name: "Accept invitation" }).click();
  await page.getByRole("button", { name: "Accept consent" }).click();
  await page.getByRole("button", { name: "Start interview" }).click();
  await expect(page.getByRole("heading", { name: "Describe a resilient API you built." })).toBeVisible();
  await expect(page.getByText("Question 1 of 2")).toBeVisible();
  await expect(page.getByRole("button", { name: "Start recording" })).toBeVisible();
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true);
});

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

test("recruiter creates a candidate invitation from the interview workspace", async ({ page }) => {
  const now = "2026-12-04T10:00:00Z";
  const invitation = {
    id: "invitation-1",
    status: "pending",
    destination_email_masked: "s********@example.com",
    consent_notice_version: notice.version,
    expires_at: "2026-12-07T10:00:00Z",
    redeemed_at: null,
    invitation_accepted_at: null,
    invitation_declined_at: null,
    revoked_at: null,
    created_at: now,
    notification_status: "queued",
    invitation_url: null,
  };
  let created = false;
  await page.setViewportSize({ width: 375, height: 900 });
  await page.addInitScript(() =>
    localStorage.setItem("hireflow_token", "synthetic-recruiter-token"),
  );
  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    if (path.endsWith("/auth/me"))
      return fulfill(route, {
        id: "user-1",
        email: "owner@example.com",
        full_name: "Synthetic Owner",
        organization_id: "org-1",
        organization_name: "Synthetic Hiring Org",
        role: "owner",
      });
    if (path.endsWith("/interviews/providers"))
      return fulfill(route, {
        deterministic: true,
        gemini_enabled: false,
        gemini_configured: false,
        gemini_model: null,
      });
    if (path.endsWith("/interviews/session-1/invitations")) {
      if (request.method() === "POST") {
        created = true;
        return fulfill(
          route,
          {
            ...invitation,
            invitation_url:
              "http://localhost:5173/join#token=synthetic-one-time-link",
          },
          201,
        );
      }
      return fulfill(route, created ? [invitation] : []);
    }
    if (path.endsWith("/interviews/session-1/transcript"))
      return fulfill(route, {
        session_id: "session-1",
        disclaimer: "Synthetic transcript",
        has_active_consent: false,
        audio_assets: [],
        segments: [],
      });
    if (path.endsWith("/interviews/session-1/answer-evidence"))
      return fulfill(route, {
        session_id: "session-1",
        has_active_consent: false,
        disclaimer: "Synthetic evidence",
        run: null,
        findings: [],
      });
    if (path.endsWith("/interviews/session-1/summary"))
      return fulfill(route, {
        session_id: "session-1",
        has_active_consent: false,
        disclaimer: "Synthetic summary",
        summary: null,
      });
    if (path.endsWith("/interviews/session-1"))
      return fulfill(route, {
        id: "session-1",
        job_id: "job-1",
        job_title: "Platform Engineer",
        candidate_id: "candidate-1",
        candidate_name: "Synthetic Candidate",
        configuration_id: "config-1",
        configuration_version: 1,
        resume_version_id: "resume-1",
        resume_version_number: 1,
        stage: "Technical screen",
        interview_type: "technical",
        difficulty: "standard",
        competency_ids: [],
        max_follow_up_questions: 3,
        status: "draft",
        scheduled_at: null,
        timezone: "Asia/Kolkata",
        duration_minutes: 45,
        notes: null,
        active_consent: false,
        question_count: 0,
        approved_question_count: 0,
        created_at: now,
        updated_at: now,
        interviewers: [],
        consents: [],
        assessment_runs: [],
        questions: [],
      });
    return fulfill(route, { detail: `Unhandled ${request.method()} ${path}` }, 500);
  });

  await page.goto("/interviews/session-1");
  await expect(
    page.getByRole("heading", { name: "Invitation", exact: true }),
  ).toBeVisible();
  await page.getByLabel("Confirmed destination email").fill("synthetic@example.com");
  await page.getByRole("button", { name: "Create invitation" }).click();
  await expect(page.getByText(/Copy the link now/i)).toBeVisible();
  await expect(page.getByText(/notification queued/i)).toBeVisible();
  await expect
    .poll(() =>
      page.evaluate(
        () => document.documentElement.scrollWidth <= document.documentElement.clientWidth,
      ),
    )
    .toBe(true);
});
