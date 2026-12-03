import { expect, test, type Route } from "@playwright/test";

const now = "2026-12-02T12:00:00Z";
const user = {
  id: "user-1",
  email: "synthetic-owner@example.test",
  full_name: "Synthetic Owner",
  organization_id: "org-1",
  organization_name: "Synthetic QA Org",
  role: "owner",
};
const jobs = [{ id: "job-1", title: "Backend Engineer", location: null, description: "Synthetic role", status: "open", created_at: now, updated_at: now }];
const candidates = [
  { id: "candidate-1", display_name: "Synthetic Candidate A", status: "completed", resume_version: 1, updated_at: now },
  { id: "candidate-2", display_name: "Synthetic Candidate B", status: "completed", resume_version: 1, updated_at: now },
];
const evaluations = candidates.map((candidate, index) => ({
  id: `evaluation-${index + 1}`,
  job_id: "job-1",
  candidate_id: candidate.id,
  candidate_name: candidate.display_name,
  total_score: index ? 60 : 100,
  evidence_coverage: index ? 0.5 : 1,
  criteria_version: 1,
  created_at: now,
}));
const evidence = {
  id: "evidence-1",
  resume_version_id: "resume-1",
  field_path: "skills[0]",
  page_number: 1,
  snippet: "Built production Python APIs with FastAPI.",
  start_offset: 20,
  end_offset: 62,
  match_type: "exact",
  similarity: null,
};
let reviewed = false;

function assessment() {
  return {
    id: "assessment-1",
    criterion_id: "criterion-1",
    criterion_name: "Python",
    criterion_description: "Production Python delivery",
    category: "skill",
    weight: 100,
    normalized_weight: 100,
    is_required: true,
    original_state: "demonstrated",
    original_score: 100,
    effective_state: reviewed ? "requires_human_verification" : "demonstrated",
    effective_score: reviewed ? null : 100,
    uncertainty: reviewed ? 0.5 : 0.05,
    explanation: "Explicit Python delivery evidence was retrieved.",
    match_method: "exact_term",
    semantic_similarity: null,
    evidence: [evidence],
    reviews: reviewed
      ? [{ id: "review-1", reviewer_id: "user-1", corrected_state: "requires_human_verification", corrected_score: null, marked_for_verification: true, comment: "Verify production ownership during interview.", created_at: now }]
      : [],
  };
}

function evaluationDetail() {
  return {
    ...evaluations[0],
    job_title: "Backend Engineer",
    criteria_checksum: "synthetic-checksum",
    engine_version: "evidence-rules-v1",
    embedding_model: "BAAI/bge-small-en-v1.5",
    latency_ms: 12,
    quality_metrics: {},
    assessments: [assessment()],
  };
}

async function fulfill(route: Route, body: unknown, status = 200) {
  await route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });
}

test.beforeEach(async ({ page }) => {
  reviewed = false;
  await page.addInitScript(() => localStorage.setItem("hireflow_token", "synthetic-e2e-token"));
  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    if (path.endsWith("/auth/me")) return fulfill(route, user);
    if (path.endsWith("/jobs")) return fulfill(route, jobs);
    if (path.endsWith("/candidates")) return fulfill(route, candidates);
    if (path.endsWith("/evaluations/compare") && request.method() === "POST") {
      return fulfill(route, {
        job_id: "job-1",
        job_title: "Backend Engineer",
        disclaimer: "Evidence comparison only. This does not rank or recommend candidates.",
        criteria: [{ criterion_id: "criterion-1", criterion_name: "Python", weight: 100, candidates: [
          { candidate_id: "candidate-1", candidate_name: "Synthetic Candidate A", state: "demonstrated", score: 100, explanation: "Explicit evidence.", evidence: [evidence] },
          { candidate_id: "candidate-2", candidate_name: "Synthetic Candidate B", state: "partially_demonstrated", score: 60, explanation: "Related evidence only.", evidence: [] },
        ] }],
      });
    }
    if (path.endsWith("/evaluations/evaluation-1/assessments/assessment-1/reviews") && request.method() === "POST") {
      reviewed = true;
      return fulfill(route, { id: "review-1" }, 201);
    }
    if (path.endsWith("/evaluations/evaluation-1")) return fulfill(route, evaluationDetail());
    if (path.endsWith("/evaluations")) return fulfill(route, evaluations);
    if (path.endsWith("/skill-gaps")) {
      const item = { ...assessment(), assessment_id: "assessment-1", matched_terms: ["Python"], matched_related_terms: [], missing_terms: [] };
      return fulfill(route, {
        evaluation_id: "evaluation-1", job_id: "job-1", job_title: "Backend Engineer",
        candidate_id: "candidate-1", candidate_name: "Synthetic Candidate A", criteria_version: 1,
        latest_criteria_version: 1, resume_version_id: "resume-1", engine_version: "evidence-rules-v1",
        embedding_model: "BAAI/bge-small-en-v1.5", is_stale: false, stale_reason: null,
        disclaimer: "Missing resume evidence is not proof of missing capability.",
        summary: { demonstrated: reviewed ? 0 : 1, partially_demonstrated: 0, requires_human_verification: reviewed ? 1 : 0, not_evidenced: 0, required_gaps_count: 0, total_requirements: 1 },
        groups: { demonstrated: reviewed ? [] : [item], partially_demonstrated: [], requires_human_verification: reviewed ? [item] : [], not_evidenced: [] },
        created_at: now,
      });
    }
    return fulfill(route, { detail: `Unhandled synthetic route: ${request.method()} ${path}` }, 500);
  });
});

test("recruiter compares evidence, records a correction, and inspects skill gaps", async ({ page }) => {
  await page.goto("/evaluations");
  await expect(page.getByRole("heading", { name: "Candidate evidence workspace" })).toBeVisible();
  await page.getByLabel("Job").selectOption("job-1");
  await page.getByLabel("Synthetic Candidate A").check();
  await page.getByLabel("Synthetic Candidate B").check();
  await page.getByRole("button", { name: "Compare selected" }).click();
  await expect(page.getByRole("heading", { name: /Backend Engineer: evidence comparison/ })).toBeVisible();
  await expect(page.getByText(/does not rank or recommend candidates/i)).toBeVisible();

  await page.getByRole("link", { name: /Synthetic Candidate A/ }).click();
  await expect(page.getByText("Built production Python APIs with FastAPI.")).toBeVisible();
  await page.getByRole("button", { name: "Review or correct" }).click();
  await page.getByLabel("Corrected state").selectOption("requires_human_verification");
  await page.getByLabel("Review comment").fill("Verify production ownership during interview.");
  await page.getByRole("button", { name: "Record review" }).click();
  await expect(page.getByText("Verify production ownership during interview.")).toBeVisible();

  await page.goto("/skill-gaps?jobId=job-1&candidateId=candidate-1");
  await expect(page.getByRole("heading", { name: "Requirement & evidence gap analysis" })).toBeVisible();
  await expect(page.getByRole("region", { name: "Requires human verification" })).toContainText("Python");
  await expect(page.getByText(/Missing resume evidence is not proof/i)).toBeVisible();
});
