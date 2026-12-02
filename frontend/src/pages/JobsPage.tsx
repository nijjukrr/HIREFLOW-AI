import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BriefcaseBusiness, MapPin, Pencil, Plus, Search, Trash2, X } from "lucide-react";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useSearchParams } from "react-router-dom";
import { z } from "zod";
import { ApiError, api, type Job } from "../lib/api";

const jobSchema = z.object({
  title: z.string().trim().min(2, "Job title must be at least 2 characters"),
  location: z.string().optional(),
  description: z.string().trim().min(20, "Description must be at least 20 characters"),
  status: z.enum(["draft", "open", "paused", "closed"]).optional(),
});
type JobForm = z.infer<typeof jobSchema>;

export function JobsPage() {
  const [params, setParams] = useSearchParams();
  const [search, setSearch] = useState("");
  const [successMessage, setSuccessMessage] = useState("");
  const [editingJob, setEditingJob] = useState<Job | null>(null);
  const [deletingJob, setDeletingJob] = useState<Job | null>(null);
  const queryClient = useQueryClient();
  const jobs = useQuery({ queryKey: ["jobs"], queryFn: () => api<Job[]>("/jobs") });
  const form = useForm<JobForm>({ resolver: zodResolver(jobSchema) });
  const create = useMutation({
    mutationFn: (values: JobForm) => api<Job>("/jobs", { method: "POST", body: JSON.stringify({ title: values.title, location: values.location?.trim() || null, description: values.description }) }),
    onSuccess: async (created) => {
      await queryClient.invalidateQueries({ queryKey: ["jobs"] });
      form.reset();
      setParams({});
      setSuccessMessage(`Created job "${created.title}".`);
    },
  });
  const update = useMutation({
    mutationFn: ({ id, values }: { id: string; values: JobForm }) =>
      api<Job>(`/jobs/${id}`, {
        method: "PATCH",
        body: JSON.stringify({
          title: values.title,
          location: values.location?.trim() || null,
          description: values.description,
          status: values.status,
        }),
      }),
    onSuccess: async (updated) => {
      await queryClient.invalidateQueries({ queryKey: ["jobs"] });
      setEditingJob(null);
      form.reset();
      setSuccessMessage(`Updated job "${updated.title}".`);
    },
  });
  const remove = useMutation({
    mutationFn: (id: string) => api<void>(`/jobs/${id}`, { method: "DELETE" }),
    onSuccess: async () => {
      const deletedTitle = deletingJob?.title;
      await queryClient.invalidateQueries({ queryKey: ["jobs"] });
      setDeletingJob(null);
      setSuccessMessage(deletedTitle ? `Deleted job "${deletedTitle}".` : "Deleted job.");
    },
  });

  const isCreateOpen = params.get("new") === "true";
  const isFormOpen = isCreateOpen || editingJob !== null;
  useEffect(() => {
    if (!isFormOpen) {
      form.reset();
      create.reset();
      update.reset();
    }
  }, [isFormOpen, form]);
  const visible = jobs.data?.filter((job) => `${job.title} ${job.location ?? ""}`.toLowerCase().includes(search.toLowerCase()));

  function openCreateModal() {
    setSuccessMessage("");
    setEditingJob(null);
    form.reset({ title: "", location: "", description: "", status: "open" });
    setParams({ new: "true" });
  }

  function openEditModal(job: Job) {
    setSuccessMessage("");
    setParams({});
    setEditingJob(job);
    form.reset({
      title: job.title,
      location: job.location ?? "",
      description: job.description,
      status: job.status,
    });
  }

  function closeFormModal() {
    setEditingJob(null);
    setParams({});
  }

  const activeMutation = editingJob ? update : create;

  return (
    <div className="page jobs-page">
      <div className="page-heading"><div><p className="eyebrow">Job management</p><h1>Jobs</h1><p>Define roles and the evidence criteria candidates will be reviewed against.</p></div><button className="primary-button compact" onClick={openCreateModal}><Plus size={17} />Create job</button></div>
      {successMessage && <div className="panel" role="status">{successMessage}</div>}
      <div className="toolbar"><label className="search-box"><Search size={17} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search jobs" /></label><span>{visible?.length ?? 0} roles</span></div>
      {jobs.isError ? (
        <div className="form-error" role="alert">{jobs.error instanceof ApiError ? jobs.error.message : "Unable to load jobs."}</div>
      ) : jobs.isLoading ? (
        <div className="skeleton-list large" />
      ) : visible?.length ? (
        <div className="job-cards">{visible.map((job) => <article key={job.id}><div className="job-card-top"><div className="job-glyph">{job.title[0]}</div><span className={`status ${job.status}`}>{job.status}</span></div><h2>{job.title}</h2><p><MapPin size={15} />{job.location || "Location flexible"}</p><div className="job-description">{job.description}</div><footer><span>Created {new Intl.DateTimeFormat(undefined, { dateStyle: "medium" }).format(new Date(job.created_at))}</span><div className="criterion-actions"><button type="button" onClick={() => openEditModal(job)} aria-label={`Edit ${job.title}`}><Pencil size={15} /></button><button type="button" onClick={() => { setSuccessMessage(""); remove.reset(); setDeletingJob(job); }} aria-label={`Delete ${job.title}`}><Trash2 size={15} /></button></div><Link to={`/jobs/${job.id}/criteria`}>Manage evidence criteria</Link></footer></article>)}</div>
      ) : (
        <div className="panel empty-state large"><BriefcaseBusiness size={32} /><h2>{jobs.data?.length ? "No matching jobs" : "No jobs yet"}</h2><p>{jobs.data?.length ? "Try a different search term." : "Create your first job to establish evidence criteria and begin a candidate workflow."}</p>{!jobs.data?.length && <button onClick={openCreateModal}>Create your first job</button>}</div>
      )}
      {isFormOpen && (
        <div className="dialog-backdrop" role="presentation">
          <section className="dialog" role="dialog" aria-modal="true" aria-labelledby="job-dialog-title">
            <button className="dialog-close" aria-label="Close dialog" onClick={closeFormModal}><X size={20} /></button>
            <p className="eyebrow">{editingJob ? "Update role" : "New role"}</p>
            <h2 id="job-dialog-title">{editingJob ? "Edit job" : "Create a job"}</h2>
            <p>{editingJob ? "Update role details or workflow status." : "Start with the core role details, then add versioned evidence criteria."}</p>
            <form
              onSubmit={form.handleSubmit((values) => {
                if (activeMutation.isPending) return;
                if (editingJob) {
                  update.mutate({ id: editingJob.id, values });
                } else {
                  create.mutate(values);
                }
              })}
            >
              <label>
                Job title
                <input {...form.register("title")} placeholder="Senior Platform Engineer" autoFocus />
                {form.formState.errors.title?.message && (
                  <span className="form-error" role="alert">{form.formState.errors.title.message}</span>
                )}
              </label>
              <label>
                Location
                <input {...form.register("location")} placeholder="Remote / Bengaluru" />
              </label>
              {editingJob && (
                <label>
                  Status
                  <select {...form.register("status")}>
                    <option value="draft">draft</option>
                    <option value="open">open</option>
                    <option value="paused">paused</option>
                    <option value="closed">closed</option>
                  </select>
                </label>
              )}
              <label>
                Description
                <textarea {...form.register("description")} rows={6} placeholder="Describe the role, outcomes, and requirements…" />
                {form.formState.errors.description?.message && (
                  <span className="form-error" role="alert">{form.formState.errors.description.message}</span>
                )}
              </label>
              {activeMutation.isError && (
                <div className="form-error" role="alert">
                  {activeMutation.error instanceof ApiError ? activeMutation.error.message : "Unable to save this job."}
                </div>
              )}
              <div className="dialog-actions">
                <button type="button" className="secondary-button" onClick={closeFormModal}>Cancel</button>
                <button className="primary-button" disabled={activeMutation.isPending}>
                  {activeMutation.isPending ? (editingJob ? "Saving…" : "Creating…") : (editingJob ? "Save changes" : "Create job")}
                </button>
              </div>
            </form>
          </section>
        </div>
      )}
      {deletingJob && (
        <div className="dialog-backdrop" role="presentation">
          <section className="dialog" role="dialog" aria-modal="true" aria-labelledby="delete-job-title">
            <button className="dialog-close" aria-label="Close dialog" onClick={() => setDeletingJob(null)}><X size={20} /></button>
            <p className="eyebrow">Confirm deletion</p>
            <h2 id="delete-job-title">Delete {deletingJob.title}?</h2>
            <p>This permanently removes the job and its evaluation criteria.</p>
            {remove.isError && (
              <div className="form-error" role="alert">
                {remove.error instanceof ApiError ? remove.error.message : "Unable to delete this job."}
              </div>
            )}
            <div className="dialog-actions">
              <button type="button" className="secondary-button" onClick={() => setDeletingJob(null)}>Cancel</button>
              <button type="button" className="primary-button" disabled={remove.isPending} onClick={() => remove.mutate(deletingJob.id)}>
                {remove.isPending ? "Deleting…" : "Confirm delete"}
              </button>
            </div>
          </section>
        </div>
      )}
    </div>
  );
}

