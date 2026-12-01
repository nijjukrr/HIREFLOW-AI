import { useQuery } from "@tanstack/react-query";
import { ArrowUpRight, BriefcaseBusiness, FileUser, Plus, Sparkles, TimerReset } from "lucide-react";
import { Link } from "react-router-dom";
import { api, type CandidateSummary, type Job } from "../lib/api";
import { useAuth } from "../lib/auth";

export function DashboardPage() {
  const { user } = useAuth();
  const jobs = useQuery({ queryKey: ["jobs"], queryFn: () => api<Job[]>("/jobs") });
  const candidates = useQuery({
    queryKey: ["candidates"],
    queryFn: () => api<CandidateSummary[]>("/candidates"),
  });
  const openJobs = jobs.data?.filter((job) => job.status === "open").length ?? 0;
  const today = new Intl.DateTimeFormat(undefined, {
    weekday: "long",
    day: "numeric",
    month: "long",
  }).format(new Date());
  return (
    <div className="page dashboard-page">
      <div className="page-heading">
        <div><p className="eyebrow">{today}</p><h1>Good afternoon, {user?.full_name.split(" ")[0]}.</h1><p>Here’s what’s moving through your hiring workspace.</p></div>
        <Link className="primary-button compact" to="/jobs?new=true"><Plus size={17} />Create job</Link>
      </div>
      <section className="metric-grid" aria-label="Workspace summary">
        <article><div className="metric-icon green"><BriefcaseBusiness size={20} /></div><span>Open jobs</span><strong>{openJobs}</strong><small>Across this organization</small></article>
        <article><div className="metric-icon blue"><FileUser size={20} /></div><span>Candidates</span><strong>{candidates.data?.length ?? 0}</strong><small>With uploaded resumes</small></article>
        <article><div className="metric-icon amber"><TimerReset size={20} /></div><span>Pending reviews</span><strong>—</strong><small>Available in M3</small></article>
      </section>
      <div className="dashboard-grid">
        <section className="panel jobs-panel">
          <div className="panel-heading"><div><p className="eyebrow">Pipeline</p><h2>Recent jobs</h2></div><Link to="/jobs">View all <ArrowUpRight size={15} /></Link></div>
          {jobs.isLoading ? <div className="skeleton-list" /> : jobs.data?.length ? (
            <div className="job-list">{jobs.data.slice(0, 4).map((job) => <div className="job-row" key={job.id}><div className="job-glyph">{job.title[0]}</div><div><strong>{job.title}</strong><span>{job.location || "Location flexible"}</span></div><span className={`status ${job.status}`}>{job.status}</span></div>)}</div>
          ) : <div className="empty-state"><BriefcaseBusiness size={28} /><h3>Your hiring workspace is ready</h3><p>Create a job to define criteria and begin an evidence-grounded workflow.</p><Link to="/jobs?new=true">Create your first job</Link></div>}
        </section>
        <aside className="panel intelligence-card">
          <div className="insight-orb"><Sparkles size={22} /></div><p className="eyebrow">Responsible intelligence</p><h2>Evidence before inference.</h2><p>HireFlow separates what a candidate demonstrated from what still needs a human to verify.</p>
          <div className="evidence-key"><span><i className="demonstrated" />Demonstrated</span><span><i className="partial" />Partially demonstrated</span><span><i className="verify" />Human verification</span></div>
        </aside>
      </div>
    </div>
  );
}

