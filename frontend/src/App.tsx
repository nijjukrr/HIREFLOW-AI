import { Navigate, Outlet, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/AppShell";
import { useAuth } from "./lib/auth";
import { AuthPage } from "./pages/AuthPage";
import { CandidatesPage } from "./pages/CandidatesPage";
import { DashboardPage } from "./pages/DashboardPage";
import { JobsPage } from "./pages/JobsPage";
import { JobCriteriaPage } from "./pages/JobCriteriaPage";
import { EvaluationsPage } from "./pages/EvaluationsPage";
import { EvaluationDetailPage } from "./pages/EvaluationDetailPage";
import { SkillGapPage } from "./pages/SkillGapPage";
import { InterviewDetailPage } from "./pages/InterviewDetailPage";
import { InterviewsPage } from "./pages/InterviewsPage";
import { CandidateJoinPage } from "./pages/CandidateJoinPage";
import { SchedulingPage } from "./pages/SchedulingPage";
import { EvaluationLabPage } from "./pages/EvaluationLabPage";
import { ExecutionAuditPage } from "./pages/ExecutionAuditPage";

function ProtectedLayout() {
  const { authenticated, loading } = useAuth();
  if (loading) return <div className="app-loader"><span /><p>Opening your workspace…</p></div>;
  if (!authenticated) return <Navigate to="/login" replace />;
  return <AppShell><Outlet /></AppShell>;
}

export function App() {
  return <Routes><Route path="/login" element={<AuthPage mode="login" />} /><Route path="/register" element={<AuthPage mode="register" />} /><Route path="/join" element={<CandidateJoinPage />} /><Route element={<ProtectedLayout />}><Route index element={<DashboardPage />} /><Route path="jobs" element={<JobsPage />} /><Route path="jobs/:jobId/criteria" element={<JobCriteriaPage />} /><Route path="candidates" element={<CandidatesPage />} /><Route path="candidates/:candidateId" element={<CandidatesPage />} /><Route path="evaluations" element={<EvaluationsPage />} /><Route path="evaluations/:evaluationId" element={<EvaluationDetailPage />} /><Route path="skill-gaps" element={<SkillGapPage />} /><Route path="interviews" element={<InterviewsPage />} /><Route path="interviews/:sessionId" element={<InterviewDetailPage />} /><Route path="scheduling" element={<SchedulingPage />} /><Route path="evaluation-lab" element={<EvaluationLabPage />} /><Route path="execution-audit" element={<ExecutionAuditPage />} /></Route><Route path="*" element={<Navigate to="/" replace />} /></Routes>;
}

