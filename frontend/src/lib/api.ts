export type User = {
  id: string;
  email: string;
  full_name: string;
  organization_id: string;
  organization_name: string;
  role: string;
};
export type AvailabilitySlot = { id: string; session_id: string; start_at: string; end_at: string; timezone: string; available: boolean; cancelled_at: string | null };
export type InterviewBooking = { id: string; session_id: string; invitation_id: string; candidate_id: string; slot_id: string; replaces_booking_id: string | null; status: "proposed" | "confirmed" | "rescheduled" | "cancelled" | "completed"; scheduled_start: string; scheduled_end: string; timezone: string; cancellation_reason: string | null; created_at: string };
export type EvaluationLabRun = { id: string; status: "draft" | "running" | "completed" | "failed" | "cancelled"; provider_metadata: Record<string, unknown>; metrics: Record<string, any> | null; reproducibility: Record<string, unknown>; error_message: string | null; latency_ms: number | null; created_at: string };
export type EvaluationExperiment = { id: string; name: string; description: string; objective: string; dataset_id: string; dataset_version: string; providers: string[]; configuration: Record<string, unknown>; created_at: string; runs: EvaluationLabRun[] };
export type WorkflowExecutionEvent = { id: string; event_type: string; actor_type: string; actor_id: string | null; attempt: number; safe_details: Record<string, unknown>; created_at: string };
export type WorkflowExecution = { id: string; workflow_type: string; workflow_name: string; status: "queued" | "running" | "succeeded" | "failed" | "retrying" | "cancelled"; actor_type: string; actor_id: string | null; related_entities: Record<string, unknown>; correlation_id: string | null; parent_execution_id: string | null; retry_count: number; provider_name: string | null; model_name: string | null; failure_category: string | null; error_summary: string | null; started_at: string | null; completed_at: string | null; duration_ms: number | null; created_at: string; events: WorkflowExecutionEvent[] };
export type ExecutionPage = { items: WorkflowExecution[]; total: number; limit: number; offset: number };
export type ExecutionSummary = { total: number; queued: number; running: number; succeeded: number; failed: number; retrying: number; cancelled: number };

export type Job = {
  id: string;
  title: string;
  location: string | null;
  description: string;
  status: "draft" | "open" | "paused" | "closed";
  created_at: string;
  updated_at: string;
};

export type EvidenceReference = {
  page_number: number;
  source_kind: "pdf_page" | "docx_logical_page";
  snippet: string;
  start_offset: number;
  end_offset: number;
};

export type ExtractedField = {
  value: string;
  uncertainty: number;
  evidence: EvidenceReference;
};

export type CandidateProfile = {
  schema_version: "1.0";
  full_name: ExtractedField | null;
  email: ExtractedField | null;
  phone: ExtractedField | null;
  skills: Array<{ name: string; uncertainty: number; evidence: EvidenceReference }>;
  experience: Array<{
    title: string | null;
    organization: string | null;
    period: string | null;
    summary: string;
    uncertainty: number;
    evidence: EvidenceReference;
  }>;
  education: Array<{ qualification: string; uncertainty: number; evidence: EvidenceReference }>;
  projects: Array<{
    name: string;
    summary: string;
    uncertainty: number;
    evidence: EvidenceReference;
  }>;
  safety_flags: string[];
};

export type ProcessingEvent = {
  status: "queued" | "processing" | "completed" | "failed";
  attempt: number;
  message: string;
  created_at: string;
};

export type ResumeVersion = {
  id: string;
  version_number: number;
  original_filename: string;
  media_type: string;
  size_bytes: number;
  status: "queued" | "processing" | "completed" | "failed";
  attempt_count: number;
  max_attempts: number;
  page_count: number | null;
  error_code: string | null;
  last_error: string | null;
  created_at: string;
  processed_at: string | null;
  events: ProcessingEvent[];
};

export type CandidateSummary = {
  id: string;
  display_name: string;
  status: ResumeVersion["status"];
  resume_version: number;
  updated_at: string;
};

export type CandidateDetail = {
  id: string;
  display_name: string;
  created_at: string;
  updated_at: string;
  profile: CandidateProfile | null;
  resume_history: ResumeVersion[];
};

export type EvidenceState =
  | "demonstrated"
  | "partially_demonstrated"
  | "not_evidenced"
  | "requires_human_verification";

export type Criterion = {
  id: string;
  name: string;
  description: string;
  category: "skill" | "experience" | "education" | "project" | "technical" | "domain";
  weight: number;
  normalized_weight: number;
  is_required: boolean;
  terms: string[];
  related_terms: string[];
  minimum_years: number | null;
};

export type CriteriaConfiguration = {
  id: string;
  job_id: string;
  version: number;
  checksum: string;
  total_weight: number;
  criteria: Criterion[];
  created_at: string;
};

export type AssessmentEvidence = {
  id: string;
  resume_version_id: string;
  field_path: string;
  page_number: number;
  snippet: string;
  start_offset: number;
  end_offset: number;
  match_type: string;
  similarity: number | null;
};

export type AssessmentReview = {
  id: string;
  reviewer_id: string;
  corrected_state: EvidenceState | null;
  corrected_score: number | null;
  marked_for_verification: boolean;
  comment: string;
  created_at: string;
};

export type Assessment = {
  id: string;
  criterion_id: string;
  criterion_name: string;
  criterion_description: string;
  category: Criterion["category"];
  weight: number;
  normalized_weight: number;
  is_required: boolean;
  original_state: EvidenceState;
  original_score: number | null;
  effective_state: EvidenceState;
  effective_score: number | null;
  uncertainty: number;
  explanation: string;
  match_method: string;
  semantic_similarity: number | null;
  evidence: AssessmentEvidence[];
  reviews: AssessmentReview[];
};

export type Evaluation = {
  id: string;
  job_id: string;
  job_title: string;
  candidate_id: string;
  candidate_name: string;
  criteria_version: number;
  criteria_checksum: string;
  engine_version: string;
  embedding_model: string;
  total_score: number | null;
  evidence_coverage: number;
  latency_ms: number;
  quality_metrics: Record<string, unknown>;
  created_at: string;
  assessments: Assessment[];
};

export type EvaluationSummary = Pick<
  Evaluation,
  "id" | "job_id" | "candidate_id" | "candidate_name" | "total_score" | "evidence_coverage" | "criteria_version" | "created_at"
>;

export type Comparison = {
  job_id: string;
  job_title: string;
  disclaimer: string;
  criteria: Array<{
    criterion_id: string;
    criterion_name: string;
    weight: number;
    candidates: Array<{
      candidate_id: string;
      candidate_name: string;
      state: EvidenceState;
      score: number | null;
      explanation: string;
      evidence: AssessmentEvidence[];
    }>;
  }>;
};

export type SkillGapItem = {
  assessment_id: string;
  criterion_id: string;
  criterion_name: string;
  criterion_description: string;
  category: Criterion["category"];
  weight: number;
  normalized_weight: number;
  is_required: boolean;
  original_state: EvidenceState;
  effective_state: EvidenceState;
  uncertainty: number;
  semantic_similarity: number | null;
  match_method: string;
  explanation: string;
  matched_terms: string[];
  matched_related_terms: string[];
  missing_terms: string[];
  evidence: AssessmentEvidence[];
  reviews: AssessmentReview[];
};

export type SkillGapReport = {
  evaluation_id: string;
  job_id: string;
  job_title: string;
  candidate_id: string;
  candidate_name: string;
  criteria_version: number;
  latest_criteria_version: number;
  resume_version_id: string;
  engine_version: string;
  embedding_model: string;
  is_stale: boolean;
  stale_reason: string | null;
  disclaimer: string;
  summary: {
    demonstrated: number;
    partially_demonstrated: number;
    requires_human_verification: number;
    not_evidenced: number;
    required_gaps_count: number;
    total_requirements: number;
  };
  groups: {
    demonstrated: SkillGapItem[];
    partially_demonstrated: SkillGapItem[];
    requires_human_verification: SkillGapItem[];
    not_evidenced: SkillGapItem[];
  };
  created_at: string;
};

export type InterviewStatus = "draft" | "prepared" | "ready" | "completed" | "cancelled";
export type InterviewQuestionStatus = "proposed" | "approved" | "retired";

export type InterviewSummary = {
  id: string;
  candidate_id: string;
  candidate_name: string;
  job_id: string;
  job_title: string;
  configuration_id: string;
  configuration_version: number;
  resume_version_id: string;
  resume_version_number: number;
  stage: string;
  interview_type: "technical" | "behavioral" | "competency" | "mixed";
  difficulty: "foundational" | "standard" | "advanced";
  competency_ids: string[];
  max_follow_up_questions: number;
  status: InterviewStatus;
  scheduled_at: string | null;
  timezone: string;
  duration_minutes: number | null;
  notes: string | null;
  active_consent: boolean;
  question_count: number;
  approved_question_count: number;
  created_at: string;
  updated_at: string;
};

export type InterviewQuestionRevision = {
  id: string;
  revision_number: number;
  question_text: string;
  status: InterviewQuestionStatus;
  change_note: string | null;
  edited_by: string;
  created_at: string;
};

export type InterviewQuestion = {
  id: string;
  assessment_run_id: string;
  criterion_id: string;
  criterion_name: string;
  position: number;
  question_type: string;
  original_text: string;
  purpose: string;
  rationale: string;
  expected_evidence_type: string;
  source_gap_state: EvidenceState;
  supporting_evidence_ids: string[];
  current_revision_number: number;
  current_revision: InterviewQuestionRevision;
  revisions: InterviewQuestionRevision[];
};

export type InterviewDetail = InterviewSummary & {
  interviewers: Array<{ id: string; user_id: string; full_name: string; assignment_role: string; created_at: string }>;
  consents: Array<{
    id: string;
    consent_type: string;
    notice_version: string;
    confirmation_method: string;
    decision: "accepted" | "declined" | "revoked";
    source: "candidate_self_service" | "recruiter_attested";
    notice_id: string | null;
    invitation_id: string | null;
    candidate_attested_at: string | null;
    recorded_by: string | null;
    consented_at: string;
    revoked_at: string | null;
    revoked_by: string | null;
    revocation_reason: string | null;
  }>;
  assessment_runs: Array<{
    id: string;
    configuration_id: string;
    resume_version_id: string;
    evaluation_id: string | null;
    engine_version: string;
    input_checksum: string;
    output_checksum: string | null;
    requested_provider: string;
    provider_name: string;
    model_name: string | null;
    prompt_template_version: string;
    output_schema_version: string;
    generation_status: string;
    validation_status: string;
    latency_ms: number | null;
    input_tokens: number | null;
    output_tokens: number | null;
    fallback_reason: string | null;
    created_at: string;
  }>;
  questions: InterviewQuestion[];
};

export type InterviewInvitation = {
  id: string;
  status: "pending" | "redeemed" | "accepted" | "declined" | "revoked" | "expired";
  destination_email_masked: string;
  consent_notice_version: string;
  expires_at: string;
  redeemed_at: string | null;
  invitation_accepted_at: string | null;
  invitation_declined_at: string | null;
  revoked_at: string | null;
  created_at: string;
  notification_status: string;
  invitation_url: string | null;
};

export type CandidateInterview = {
  organization_name: string;
  candidate_display_name: string;
  destination_email_masked: string;
  job_title: string;
  stage: string;
  interview_type: string;
  scheduled_at: string | null;
  timezone: string;
  duration_minutes: number | null;
  invitation_status: string;
  consent_status: string;
};

export type ConsentNotice = {
  version: string;
  title: string;
  body: string;
  purposes: string[];
  content_checksum: string;
};

export type LiveInterviewQuestion = {
  id: string;
  position: number;
  question_text: string | null;
  state: "pending" | "active" | "answered" | "skipped" | "recovery_required";
  attempt_count: number;
  has_recording: boolean;
  recovery_reason: string | null;
};

export type LiveInterview = {
  id: string;
  status: "in_progress" | "completed" | "recovery_required";
  current_position: number;
  approved_question_count: number;
  interview_type: string;
  difficulty: string;
  max_follow_up_questions: number;
  started_at: string;
  completed_at: string | null;
  version: number;
  questions: LiveInterviewQuestion[];
  current_question: LiveInterviewQuestion | null;
};

export type QuestionProviderAvailability = {
  deterministic: boolean;
  gemini_enabled: boolean;
  gemini_configured: boolean;
  gemini_model: string | null;
};

export type AudioAsset = {
  id: string;
  session_id: string;
  consent_id: string;
  original_filename: string;
  media_type: string;
  size_bytes: number;
  duration_seconds: number | null;
  sample_rate: number | null;
  channels: number | null;
  status: "queued" | "processing" | "completed" | "failed" | "purged_on_revocation";
  model_name: string;
  engine_version: string;
  last_error: string | null;
  purge_reason: string | null;
  created_at: string;
};

export type TranscriptRevision = {
  id: string;
  revision_number: number;
  text: string;
  status: "proposed" | "approved" | "redacted";
  change_note: string | null;
  edited_by: string;
  created_at: string;
};

export type TranscriptLink = {
  id: string;
  segment_id: string;
  question_id: string | null;
  criterion_id: string;
  linked_by: string;
  note: string | null;
  created_at: string;
};

export type TranscriptSegment = {
  id: string;
  audio_asset_id: string;
  segment_index: number;
  start_seconds: number;
  end_seconds: number;
  speaker_label: string | null;
  uncertainty: number | null;
  current_revision_number: number;
  current_revision: TranscriptRevision;
  redacted_at: string | null;
  revisions: TranscriptRevision[];
  links: TranscriptLink[];
};

export type InterviewTranscript = {
  session_id: string;
  disclaimer: string;
  has_active_consent: boolean;
  audio_assets: AudioAsset[];
  segments: TranscriptSegment[];
};

export type AnswerFindingState =
  | "direct_evidence"
  | "related_evidence"
  | "requires_human_verification"
  | "not_evidenced";

export type AnswerReviewDecision = "accepted" | "rejected" | "corrected";

export type AnswerFindingReview = {
  id: string;
  reviewer_id: string;
  decision: AnswerReviewDecision;
  corrected_state: AnswerFindingState | null;
  corrected_summary: string | null;
  comment: string;
  created_at: string;
};

export type AnswerEvidenceSegmentRef = {
  segment_id: string;
  start_seconds: number;
  end_seconds: number;
  text: string;
};

export type AnswerFinding = {
  id: string;
  question_id: string;
  question_text: string;
  criterion_id: string;
  criterion_name: string;
  original_state: AnswerFindingState;
  effective_state: AnswerFindingState;
  summary: string;
  matched_terms: string[];
  matched_related_terms: string[];
  missing_terms: string[];
  similarity: number | null;
  uncertainty: number;
  segments: AnswerEvidenceSegmentRef[];
  redacted_at: string | null;
  reviews: AnswerFindingReview[];
};

export type AnswerEvidenceRun = {
  id: string;
  engine_version: string;
  input_checksum: string;
  output_checksum: string | null;
  requested_provider: string;
  provider_name: string;
  model_name: string | null;
  prompt_template_version: string;
  output_schema_version: string;
  validation_status: string;
  latency_ms: number | null;
  fallback_reason: string | null;
  created_at: string;
};

export type InterviewAnswerEvidence = {
  session_id: string;
  has_active_consent: boolean;
  disclaimer: string;
  run: AnswerEvidenceRun | null;
  findings: AnswerFinding[];
};

export type InterviewSummaryStructuredPayload = {
  overview?: {
    total_questions: number;
    direct_evidence: number;
    related_evidence: number;
    requires_human_verification: number;
    not_evidenced: number;
  };
  question_summaries?: Array<{
    finding_id: string;
    question_id: string | null;
    question_text: string;
    criterion_id: string;
    criterion_name: string;
    effective_state: AnswerFindingState;
    original_state: AnswerFindingState;
    summary: string;
    matched_terms: string[];
    matched_related_terms: string[];
    missing_terms: string[];
    segments: AnswerEvidenceSegmentRef[];
    review_ids: string[];
  }>;
  criterion_coverage?: Array<{
    criterion_id: string;
    criterion_name: string;
    states: AnswerFindingState[];
    segment_count: number;
  }>;
  unresolved_and_followups?: Array<{
    finding_id: string;
    question_id: string | null;
    criterion_name: string;
    effective_state: AnswerFindingState;
    follow_up_prompt: string;
  }>;
};

export type InterviewSummaryRevision = {
  id: string;
  revision_number: number;
  summary_text: string;
  structured_payload: InterviewSummaryStructuredPayload;
  status: "proposed" | "approved" | "redacted";
  change_note: string | null;
  edited_by: string | null;
  created_at: string;
};

export type InterviewSummaryDetail = {
  id: string;
  answer_evidence_run_id: string;
  engine_version: string;
  input_checksum: string;
  output_checksum: string;
  requested_provider: string;
  provider_name: string;
  model_name: string;
  prompt_template_version: string;
  output_schema_version: string;
  validation_status: string;
  latency_ms: number | null;
  fallback_reason: string | null;
  is_stale: boolean;
  current_revision_number: number;
  current_revision: InterviewSummaryRevision;
  revisions: InterviewSummaryRevision[];
  redacted_at: string | null;
  redaction_reason: string | null;
  created_at: string;
};

export type InterviewSummaryWrapper = {
  session_id: string;
  has_active_consent: boolean;
  disclaimer: string;
  summary: InterviewSummaryDetail | null;
};

const API_URL = import.meta.env.VITE_API_URL ?? "";

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
  }
}

let unauthorizedHandler: (() => void) | null = null;

export function setUnauthorizedHandler(handler: (() => void) | null) {
  unauthorizedHandler = handler;
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = localStorage.getItem("hireflow_token");
  const response = await fetch(`${API_URL}/api/v1${path}`, {
    ...init,
    headers: {
      ...(init.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...init.headers,
    },
  });
  if (!response.ok) {
    if (response.status === 401 && path !== "/auth/login" && path !== "/auth/register") {
      localStorage.removeItem("hireflow_token");
      unauthorizedHandler?.();
    }
    const body = await response.json().catch(() => ({ detail: "Request failed" }));
    const detail = body.detail;
    const message =
      typeof detail === "string"
        ? detail
        : typeof detail?.message === "string"
          ? detail.message
          : "Request failed";
    throw new ApiError(message, response.status);
  }
  if (response.status === 204) return undefined as T;
  return response.json();
}

export async function candidateApi<T>(path: string, init: RequestInit = {}): Promise<T> {
  const csrf = sessionStorage.getItem("hireflow_candidate_csrf");
  const response = await fetch(`${API_URL}/api/v1/candidate-access${path}`, {
    ...init,
    credentials: "include",
    headers: {
      ...(init.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(csrf ? { "X-CSRF-Token": csrf } : {}),
      ...init.headers,
    },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: "Request failed" }));
    throw new ApiError(typeof body.detail === "string" ? body.detail : "Request failed", response.status);
  }
  if (response.status === 204) return undefined as T;
  return response.json();
}

export async function uploadCandidateAudio(
  progressId: string,
  recording: Blob,
  timeoutMs = 45_000,
): Promise<AudioAsset> {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), timeoutMs);
  const form = new FormData();
  form.append("file", recording, `candidate-interview-${Date.now()}.wav`);
  form.append("progress_id", progressId);
  try {
    return await candidateApi<AudioAsset>("/audio", {
      method: "POST",
      body: form,
      signal: controller.signal,
    });
  } finally {
    window.clearTimeout(timeout);
  }
}

