import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertCircle, ArrowLeft, Clock3, FileText, Plus, RefreshCw, Search, UploadCloud, UserRound, X } from "lucide-react";
import { useRef, useState, type DragEvent } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { CandidateProfileView } from "../components/CandidateProfileView";
import { ApiError, api, type CandidateDetail, type CandidateSummary } from "../lib/api";

type UploadResponse = { candidate_id: string; resume_version_id: string; version_number: number; status: string };

function StatusBadge({ status }: { status: string }) {
  return <span className={`status resume-${status}`}>{status}</span>;
}

const MAX_RESUME_BYTES = 10 * 1024 * 1024;
const ALLOWED_MIME_TYPES = new Set([
  "application/pdf",
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
]);

function validateSelectedFile(selected: File): string | null {
  const lower = selected.name.toLowerCase();
  const validExt = lower.endsWith(".pdf") || lower.endsWith(".docx");
  const validMime = !selected.type || ALLOWED_MIME_TYPES.has(selected.type);
  if (!validExt || !validMime) {
    return "Only PDF or DOCX files are supported.";
  }
  if (selected.size <= 0) {
    return "The selected file is empty.";
  }
  if (selected.size > MAX_RESUME_BYTES) {
    return "File exceeds the 10 MB size limit.";
  }
  return null;
}

function UploadDialog({ onClose, candidateId }: { onClose: () => void; candidateId?: string }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [dragging, setDragging] = useState(false);
  const [fileError, setFileError] = useState<string | null>(null);
  const upload = useMutation({
    mutationFn: async () => {
      if (!file) throw new Error("Choose a resume first");
      const body = new FormData();
      body.append("file", file);
      if (candidateId) body.append("candidate_id", candidateId);
      return api<UploadResponse>("/candidates/resumes", { method: "POST", body });
    },
    onSuccess: async (result) => {
      await queryClient.invalidateQueries({ queryKey: ["candidates"] });
      navigate(`/candidates/${result.candidate_id}`);
    },
  });

  function selectFile(next: File | null) {
    upload.reset();
    if (!next) {
      setFile(null);
      setFileError(null);
      return;
    }
    const validationError = validateSelectedFile(next);
    if (validationError) {
      setFile(null);
      setFileError(validationError);
      return;
    }
    setFileError(null);
    setFile(next);
  }

  function handleDrop(event: DragEvent<HTMLButtonElement>) {
    event.preventDefault();
    setDragging(false);
    selectFile(event.dataTransfer.files?.[0] ?? null);
  }

  return <div className="dialog-backdrop" role="presentation"><section className="dialog upload-dialog" role="dialog" aria-modal="true" aria-labelledby="upload-title"><button className="dialog-close" onClick={onClose} aria-label="Close"><X size={20} /></button><p className="eyebrow">Resume intelligence</p><h2 id="upload-title">{candidateId ? "Upload a new version" : "Upload a candidate resume"}</h2><p>PDF or DOCX, up to 10 MB. Files are stored privately and treated as untrusted data.</p><button type="button" className={`drop-zone ${file ? "has-file" : ""} ${dragging ? "dragging" : ""}`} onClick={() => inputRef.current?.click()} onDragOver={(e) => { e.preventDefault(); setDragging(true); }} onDragLeave={() => setDragging(false)} onDrop={handleDrop}><UploadCloud size={27} /><strong>{file ? file.name : "Choose or drop a resume"}</strong><span>{file ? `${(file.size / 1024).toFixed(1)} KB` : "PDF or DOCX"}</span></button><input ref={inputRef} className="sr-only" type="file" accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document" onChange={(event) => selectFile(event.target.files?.[0] ?? null)} />{(fileError || upload.isError) && <div className="form-error" role="alert"><AlertCircle size={16} />{fileError ?? (upload.error instanceof ApiError ? upload.error.message : (upload.error?.message ?? "Unable to upload resume."))}</div>}<div className="upload-privacy"><FileText size={15} />The original file has no public URL. Only authorized members can view extracted results.</div><div className="dialog-actions"><button type="button" className="secondary-button" onClick={onClose}>Cancel</button><button className="primary-button" disabled={!file || upload.isPending} onClick={() => upload.mutate()}>{upload.isPending ? "Uploading…" : "Upload and process"}</button></div></section></div>;
}

export function CandidatesPage() {
  const { candidateId } = useParams();
  const [params, setParams] = useSearchParams();
  const [search, setSearch] = useState("");
  const candidates = useQuery({ queryKey: ["candidates"], queryFn: () => api<CandidateSummary[]>("/candidates"), refetchInterval: (query) => query.state.data?.some((item) => ["queued", "processing"].includes(item.status)) ? 2500 : false });
  const detail = useQuery({ queryKey: ["candidate", candidateId], queryFn: () => api<CandidateDetail>(`/candidates/${candidateId}`), enabled: Boolean(candidateId), refetchInterval: (query) => query.state.data?.resume_history.some((item) => ["queued", "processing"].includes(item.status)) ? 2000 : false });
  const uploadOpen = params.get("upload") === "true";

  if (candidateId) {
    const candidate = detail.data;
    const latest = candidate?.resume_history[0];
    return <div className="page candidate-detail-page"><div className="detail-nav"><Link to="/candidates"><ArrowLeft size={16} />All candidates</Link><button className="secondary-button" onClick={() => setParams({ upload: "true" })}><Plus size={16} />New resume version</button></div>{detail.isLoading ? <div className="skeleton-list large" /> : detail.isError || !candidate ? <div className="panel empty-state large"><AlertCircle size={30} /><h2>Candidate unavailable</h2><p>The candidate could not be loaded or is outside this organization.</p></div> : <><header className="candidate-hero"><div className="candidate-avatar"><UserRound size={25} /></div><div><div className="candidate-name-row"><h1>{candidate.display_name}</h1>{latest && <StatusBadge status={latest.status} />}</div><p>{candidate.profile?.email?.value || "No email evidenced"}{candidate.profile?.phone?.value ? ` · ${candidate.profile.phone.value}` : ""}</p></div></header>{latest?.status === "failed" && <div className="processing-error"><AlertCircle size={19} /><div><strong>Resume processing failed</strong><p>{latest.last_error}</p></div></div>}{["queued", "processing"].includes(latest?.status ?? "") && <div className="processing-banner"><RefreshCw className="spin" size={18} /><div><strong>Building candidate profile</strong><p>Extraction is running in the background. This page refreshes automatically.</p></div></div>}{candidate.profile && <CandidateProfileView profile={candidate.profile} />}<section className="panel history-panel"><div className="section-title"><Clock3 size={17} /><h2>Processing history</h2></div>{candidate.resume_history.map((version) => <article className="history-version" key={version.id}><div><strong>Version {version.version_number} · {version.original_filename}</strong><span>{(version.size_bytes / 1024).toFixed(1)} KB · {version.page_count ? `${version.page_count} pages` : "Page count unavailable"}</span></div><StatusBadge status={version.status} /><div className="event-list">{version.events.map((event, index) => <div key={`${event.created_at}-${index}`}><i className={event.status} /><span>{event.message}</span><time>{new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(event.created_at))}</time></div>)}</div></article>)}</section></>}</div>;
  }

  const visible = candidates.data?.filter((candidate) =>
    `${candidate.display_name} ${candidate.status}`.toLowerCase().includes(search.toLowerCase()),
  );

  return <div className="page candidates-page"><div className="page-heading"><div><p className="eyebrow">Resume intelligence</p><h1>Candidates</h1><p>Upload resumes and inspect structured claims beside their source evidence.</p></div><button className="primary-button compact" onClick={() => setParams({ upload: "true" })}><Plus size={17} />Upload resume</button></div><div className="toolbar"><label className="search-box"><Search size={17} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search candidates" /></label><span>{visible?.length ?? 0} candidates</span></div>{candidates.isError ? <div className="form-error" role="alert"><span>{candidates.error instanceof ApiError ? candidates.error.message : "Unable to load candidates."}</span><button type="button" className="secondary-button" onClick={() => void candidates.refetch()}>Retry</button></div> : candidates.isLoading ? <div className="skeleton-list large" /> : visible?.length ? <div className="candidate-cards">{visible.map((candidate) => <Link to={`/candidates/${candidate.id}`} key={candidate.id}><div className="candidate-avatar small"><UserRound size={18} /></div><div><h2>{candidate.display_name}</h2><p>Resume version {candidate.resume_version}</p></div><StatusBadge status={candidate.status} /></Link>)}</div> : <div className="panel empty-state large"><UploadCloud size={34} /><h2>{candidates.data?.length ? "No matching candidates" : "No candidates yet"}</h2><p>{candidates.data?.length ? "Try a different search term." : "Upload a synthetic PDF or DOCX resume to create a traceable candidate profile."}</p>{!candidates.data?.length && <button onClick={() => setParams({ upload: "true" })}>Upload your first resume</button>}</div>}{uploadOpen && <UploadDialog onClose={() => setParams({})} />}</div>;
}

