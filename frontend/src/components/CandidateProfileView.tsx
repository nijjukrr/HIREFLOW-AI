import { AlertTriangle, BookOpen, BriefcaseBusiness, Code2, Quote, ShieldCheck } from "lucide-react";
import type { CandidateProfile, EvidenceReference } from "../lib/api";

function Evidence({ reference, uncertainty }: { reference: EvidenceReference; uncertainty: number }) {
  const confidence = uncertainty <= 0.15 ? "High" : uncertainty <= 0.35 ? "Medium" : "Low";
  return (
    <details className="evidence-detail">
      <summary><Quote size={13} />Evidence · {reference.source_kind === "pdf_page" ? `page ${reference.page_number}` : `logical page ${reference.page_number}`}<span className={`confidence ${confidence.toLowerCase()}`}>{confidence} confidence</span></summary>
      <blockquote>{reference.snippet}</blockquote>
    </details>
  );
}

export function CandidateProfileView({ profile }: { profile: CandidateProfile }) {
  const identity = [
    ["Name", profile.full_name],
    ["Email", profile.email],
    ["Phone", profile.phone],
  ] as const;
  return (
    <div className="profile-sections">
      {profile.safety_flags.length > 0 && <div className="safety-notice"><ShieldCheck size={18} /><div><strong>Untrusted instruction-like text detected</strong><p>The content was treated as resume data only and was excluded from structured claims.</p></div></div>}
      <section className="profile-section identity-evidence"><div className="section-title"><ShieldCheck size={17} /><h2>Profile evidence</h2></div><div className="identity-grid">{identity.map(([label, field]) => <article key={label}><span>{label}</span>{field ? <><strong>{field.value}</strong><Evidence reference={field.evidence} uncertainty={field.uncertainty} /></> : <p>Not evidenced</p>}</article>)}</div></section>
      <section className="profile-section"><div className="section-title"><Code2 size={17} /><h2>Skills</h2><span>{profile.skills.length}</span></div>{profile.skills.length ? <div className="skill-grid">{profile.skills.map((skill) => <article key={`${skill.name}-${skill.evidence.page_number}`}><strong>{skill.name}</strong><Evidence reference={skill.evidence} uncertainty={skill.uncertainty} /></article>)}</div> : <div className="not-evidenced"><AlertTriangle size={16} />No explicit skill evidence was extracted. This is not evidence that the candidate lacks skills.</div>}</section>
      <section className="profile-section"><div className="section-title"><BriefcaseBusiness size={17} /><h2>Experience</h2><span>{profile.experience.length}</span></div>{profile.experience.length ? <div className="timeline">{profile.experience.map((item, index) => <article key={`${item.summary}-${index}`}><i /><div><h3>{item.title || "Experience entry"}</h3><p className="timeline-meta">{[item.organization, item.period].filter(Boolean).join(" · ")}</p><p>{item.summary}</p><Evidence reference={item.evidence} uncertainty={item.uncertainty} /></div></article>)}</div> : <div className="not-evidenced"><AlertTriangle size={16} />No structured experience entry was evidenced in this resume.</div>}</section>
      <section className="profile-section"><div className="section-title"><BookOpen size={17} /><h2>Education</h2><span>{profile.education.length}</span></div>{profile.education.length ? <div className="simple-evidence-list">{profile.education.map((item, index) => <article key={`${item.qualification}-${index}`}><strong>{item.qualification}</strong><Evidence reference={item.evidence} uncertainty={item.uncertainty} /></article>)}</div> : <div className="not-evidenced"><AlertTriangle size={16} />No education entry was evidenced in this resume.</div>}</section>
      <section className="profile-section"><div className="section-title"><Code2 size={17} /><h2>Projects</h2><span>{profile.projects.length}</span></div>{profile.projects.length ? <div className="simple-evidence-list">{profile.projects.map((item, index) => <article key={`${item.name}-${index}`}><strong>{item.name}</strong><p>{item.summary}</p><Evidence reference={item.evidence} uncertainty={item.uncertainty} /></article>)}</div> : <div className="not-evidenced"><AlertTriangle size={16} />No project entry was evidenced in this resume.</div>}</section>
    </div>
  );
}

