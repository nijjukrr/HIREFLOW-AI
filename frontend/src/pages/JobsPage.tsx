import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BriefcaseBusiness, MapPin, Plus, Search, X } from "lucide-react";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useSearchParams } from "react-router-dom";
import { z } from "zod";
import { api, type Job } from "../lib/api";

const jobSchema = z.object({ title: z.string().min(2), location: z.string().optional(), description: z.string().min(20) });
type JobForm = z.infer<typeof jobSchema>;

export function JobsPage() {
  const [params, setParams] = useSearchParams();
  const [search, setSearch] = useState("");
  const queryClient = useQueryClient();
  const jobs = useQuery({ queryKey: ["jobs"], queryFn: () => api<Job[]>("/jobs") });
  const form = useForm<JobForm>({ resolver: zodResolver(jobSchema) });
  const create = useMutation({
    mutationFn: (values: JobForm) => api<Job>("/jobs", { method: "POST", body: JSON.stringify({ ...values, location: values.location || null }) }),
    onSuccess: async () => { await queryClient.invalidateQueries({ queryKey: ["jobs"] }); form.reset(); setParams({}); },
  });
  const isOpen = params.get("new") === "true";
  useEffect(() => { if (!isOpen) form.reset(); }, [isOpen, form]);
  const visible = jobs.data?.filter((job) => `${job.title} ${job.location}`.toLowerCase().includes(search.toLowerCase()));

  return (
    <div className="page jobs-page">
      <div className="page-heading"><div><p className="eyebrow">Job management</p><h1>Jobs</h1><p>Define roles and the evidence criteria candidates will be reviewed against.</p></div><button className="primary-button compact" onClick={() => setParams({ new: "true" })}><Plus size={17} />Create job</button></div>
      <div className="toolbar"><label className="search-box"><Search size={17} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search jobs" /></label><span>{visible?.length ?? 0} roles</span></div>
      {jobs.isLoading ? <div className="skeleton-list large" /> : visible?.length ? <div className="job-cards">{visible.map((job) => <article key={job.id}><div className="job-card-top"><div className="job-glyph">{job.title[0]}</div><span className={`status ${job.status}`}>{job.status}</span></div><h2>{job.title}</h2><p><MapPin size={15} />{job.location || "Location flexible"}</p><div className="job-description">{job.description}</div><footer><span>Created {new Intl.DateTimeFormat(undefined, { dateStyle: "medium" }).format(new Date(job.created_at))}</span><Link to={`/jobs/${job.id}/criteria`}>Manage evidence criteria</Link></footer></article>)}</div> : <div className="panel empty-state large"><BriefcaseBusiness size={32} /><h2>No jobs yet</h2><p>Create your first job to establish evidence criteria and begin a candidate workflow.</p><button onClick={() => setParams({ new: "true" })}>Create your first job</button></div>}
      {isOpen && <div className="dialog-backdrop" role="presentation"><section className="dialog" role="dialog" aria-modal="true" aria-labelledby="create-job-title"><button className="dialog-close" onClick={() => setParams({})}><X size={20} /></button><p className="eyebrow">New role</p><h2 id="create-job-title">Create a job</h2><p>Start with the core role details, then add versioned evidence criteria.</p><form onSubmit={form.handleSubmit((values) => create.mutate(values))}><label>Job title<input {...form.register("title")} placeholder="Senior Platform Engineer" autoFocus /></label><label>Location<input {...form.register("location")} placeholder="Remote / Bengaluru" /></label><label>Description<textarea {...form.register("description")} rows={6} placeholder="Describe the role, outcomes, and requirements…" /></label>{create.isError && <div className="form-error">Unable to create this job.</div>}<div className="dialog-actions"><button type="button" className="secondary-button" onClick={() => setParams({})}>Cancel</button><button className="primary-button" disabled={create.isPending}>{create.isPending ? "Creating…" : "Create job"}</button></div></form></section></div>}
    </div>
  );
}

