import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Pencil, Plus, Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { ApiError, api, type CriteriaConfiguration, type Criterion, type Job } from "../lib/api";

const emptyForm = {
  name: "",
  description: "",
  category: "skill" as Criterion["category"],
  weight: "",
  terms: "",
  relatedTerms: "",
  minimumYears: "",
  required: false,
};

export function JobCriteriaPage() {
  const { jobId = "" } = useParams();
  const queryClient = useQueryClient();
  const [form, setForm] = useState(emptyForm);
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const job = useQuery({ queryKey: ["job", jobId], queryFn: () => api<Job>(`/jobs/${jobId}`) });
  const config = useQuery({
    queryKey: ["criteria", jobId],
    queryFn: () => api<CriteriaConfiguration | null>(`/jobs/${jobId}/criteria`),
  });
  const save = useMutation({
    mutationFn: () => api<CriteriaConfiguration>(editingId ? `/jobs/${jobId}/criteria/${editingId}` : `/jobs/${jobId}/criteria`, {
      method: editingId ? "PATCH" : "POST",
      body: JSON.stringify({
        name: form.name,
        description: form.description,
        category: form.category,
        weight: Number(form.weight),
        is_required: form.required,
        terms: form.terms.split(",").map((term) => term.trim()).filter(Boolean),
        related_terms: form.relatedTerms.split(",").map((term) => term.trim()).filter(Boolean),
        minimum_years: form.category === "experience" && form.minimumYears ? Number(form.minimumYears) : null,
      }),
    }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["criteria", jobId] });
      setForm(emptyForm);
      setShowForm(false);
      setEditingId(null);
    },
  });
  const remove = useMutation({
    mutationFn: (id: string) => api<CriteriaConfiguration>(`/jobs/${jobId}/criteria/${id}`, { method: "DELETE" }),
    onSuccess: (next) => queryClient.setQueryData(["criteria", jobId], next),
  });
  function submit(event: FormEvent) { event.preventDefault(); save.mutate(); }
  function edit(criterion: Criterion) {
    setEditingId(criterion.id);
    setForm({ name: criterion.name, description: criterion.description, category: criterion.category, weight: String(criterion.weight), terms: criterion.terms.join(", "), relatedTerms: criterion.related_terms.join(", "), minimumYears: criterion.minimum_years == null ? "" : String(criterion.minimum_years), required: criterion.is_required });
    setShowForm(true);
  }

  if (job.isLoading || config.isLoading) {
    return (
      <div className="page criteria-page">
        <div className="detail-nav"><Link to="/jobs"><ArrowLeft size={16} />Back to jobs</Link></div>
        <div className="skeleton-list large" aria-busy="true" />
      </div>
    );
  }

  if (job.isError || config.isError) {
    const message = job.error instanceof ApiError
      ? job.error.message
      : config.error instanceof ApiError
        ? config.error.message
        : "Unable to load job criteria.";
    return (
      <div className="page criteria-page">
        <div className="detail-nav"><Link to="/jobs"><ArrowLeft size={16} />Back to jobs</Link></div>
        <div className="panel form-error" role="alert">
          <span>{message}</span>
          <button
            type="button"
            className="secondary-button"
            onClick={() => {
              if (job.isError) void job.refetch();
              if (config.isError) void config.refetch();
            }}
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  return <div className="page criteria-page">
    <div className="detail-nav"><Link to="/jobs"><ArrowLeft size={16} />Back to jobs</Link></div>
    <div className="page-heading"><div><p className="eyebrow">Versioned evaluation policy</p><h1>{job.data?.title ?? "Job criteria"}</h1><p>Define only job-related evidence. Every change creates an immutable configuration version.</p></div><button className="primary-button compact" onClick={() => { setEditingId(null); setForm(emptyForm); setShowForm(true); }}><Plus size={16} />Add criterion</button></div>
    <div className="criteria-summary panel"><div><strong>Version {config.data?.version ?? 0}</strong><span>{config.data?.criteria.length ?? 0} criteria</span></div><div><strong>{config.data?.total_weight ?? 0}%</strong><span>configured weight</span></div><p>Weights are normalized for display. The configured total cannot exceed 100%.</p></div>
    {remove.isError && <div className="form-error" role="alert">{remove.error instanceof ApiError ? remove.error.message : "Unable to remove criterion."}</div>}
    {showForm && <form className="panel criterion-form" onSubmit={submit}>
      <div className="field-grid"><label>Name<input required minLength={2} value={form.name} onChange={(e) => setForm({...form, name: e.target.value})} /></label><label>Category<select value={form.category} onChange={(e) => setForm({...form, category: e.target.value as Criterion["category"]})}>{["skill","experience","education","project","technical","domain"].map((value) => <option key={value}>{value}</option>)}</select></label></div>
      <label>Description<textarea required minLength={10} rows={3} value={form.description} onChange={(e) => setForm({...form, description: e.target.value})} /></label>
      <div className="field-grid"><label>Weight<input required type="number" min="0.1" max="100" step="0.1" value={form.weight} onChange={(e) => setForm({...form, weight: e.target.value})} /></label>{form.category === "experience" && <label>Minimum years<input type="number" min="0" max="60" step="0.5" value={form.minimumYears} onChange={(e) => setForm({...form, minimumYears: e.target.value})} /></label>}</div>
      <label>Evidence terms <small>Comma separated; these are explicit matching terms.</small><input required value={form.terms} onChange={(e) => setForm({...form, terms: e.target.value})} placeholder="Python, FastAPI" /></label>
      <label>Related terms <small>Optional recruiter-approved synonyms; these can only produce partial evidence.</small><input value={form.relatedTerms} onChange={(e) => setForm({...form, relatedTerms: e.target.value})} /></label>
      <label className="checkbox-label"><input type="checkbox" checked={form.required} onChange={(e) => setForm({...form, required: e.target.checked})} />Required criterion</label>
      {save.isError && <div className="form-error" role="alert">{save.error.message}</div>}
      <div className="dialog-actions"><button type="button" className="secondary-button" onClick={() => { setShowForm(false); setEditingId(null); }}>Cancel</button><button className="primary-button" disabled={save.isPending}>{editingId ? "Save new version" : "Add criterion"}</button></div>
    </form>}
    <div className="criteria-list">{config.data?.criteria.map((criterion) => <article className="panel" key={criterion.id}><div><span className="criterion-category">{criterion.category}</span>{criterion.is_required && <span className="required-chip">Required</span>}<h2>{criterion.name}</h2><p>{criterion.description}</p><div className="term-list">{criterion.terms.map((term) => <span key={term}>{term}</span>)}</div></div><div className="criterion-weight"><strong>{criterion.normalized_weight.toFixed(1)}%</strong><span>{criterion.weight} configured</span><div className="criterion-actions"><button onClick={() => edit(criterion)} aria-label={`Edit ${criterion.name}`}><Pencil size={15} /></button><button disabled={remove.isPending} onClick={() => remove.mutate(criterion.id)} aria-label={`Delete ${criterion.name}`}><Trash2 size={16} /></button></div></div></article>)}</div>
    {(!config.data || config.data.criteria.length === 0) && <div className="panel empty-state"><h2>No criteria configured</h2><p>Add the first job-relevant criterion before evaluating candidates.</p></div>}
  </div>;
}
