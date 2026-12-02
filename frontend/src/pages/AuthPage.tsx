import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowRight, Check, ShieldCheck, Sparkles } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { z } from "zod";
import { ApiError, api } from "../lib/api";
import { useAuth } from "../lib/auth";

const authSchema = z.object({
  email: z.email(),
  password: z.string().min(1),
  full_name: z.string().optional(),
  organization_name: z.string().optional(),
});
type FormValues = z.infer<typeof authSchema>;

export function AuthPage({ mode }: { mode: "login" | "register" }) {
  const { authenticated, setToken } = useAuth();
  const navigate = useNavigate();
  const [error, setError] = useState("");
  const schema = authSchema.superRefine((values, context) => {
    if (mode !== "register") return;
    if (!values.full_name || values.full_name.length < 2) {
      context.addIssue({ code: "custom", path: ["full_name"], message: "Enter your name" });
    }
    if (!values.organization_name || values.organization_name.length < 2) {
      context.addIssue({ code: "custom", path: ["organization_name"], message: "Enter your organization" });
    }
    if (values.password.length < 12) {
      context.addIssue({ code: "custom", path: ["password"], message: "Use at least 12 characters" });
    }
  });
  const { register, handleSubmit, formState } = useForm<FormValues>({ resolver: zodResolver(schema) });
  if (authenticated) return <Navigate to="/" replace />;

  async function submit(values: FormValues) {
    setError("");
    try {
      const result = await api<{ access_token: string }>(`/auth/${mode}`, {
        method: "POST",
        body: JSON.stringify(values),
      });
      setToken(result.access_token);
      navigate("/", { replace: true });
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "Unable to continue");
    }
  }

  return (
    <div className="auth-page">
      <section className="auth-story">
        <div className="story-brand"><div className="brand-mark"><Sparkles size={18} /></div><strong>HireFlow AI</strong></div>
        <div className="story-content">
          <p className="eyebrow">Recruitment intelligence, with receipts</p>
          <h1>Better hiring signals.<br /><em>Clearer human decisions.</em></h1>
          <p>Turn candidate evidence into reviewable insight without handing final hiring decisions to a black box.</p>
          <ul>
            <li><Check size={17} />Every finding mapped to source evidence</li>
            <li><Check size={17} />Human approval at every consequential step</li>
            <li><Check size={17} />Built-in tenant isolation and audit trails</li>
          </ul>
        </div>
        <div className="trust-line"><ShieldCheck size={18} />Responsible AI by design</div>
      </section>
      <main className="auth-form-wrap">
        <form className="auth-card" onSubmit={handleSubmit(submit)}>
          <div className="mobile-brand"><Sparkles size={17} />HireFlow AI</div>
          <p className="eyebrow">{mode === "login" ? "Welcome back" : "Create your workspace"}</p>
          <h2>{mode === "login" ? "Sign in to HireFlow" : "Start building better hiring workflows"}</h2>
          <p className="form-intro">{mode === "login" ? "Continue to your recruitment intelligence workspace." : "Your first account becomes the organization owner."}</p>
          {mode === "register" && (
            <div className="field-grid">
              <label>
                Full name
                <input {...register("full_name")} placeholder="Avery Morgan" autoComplete="name" />
                {formState.errors.full_name?.message && (
                  <span className="form-error" role="alert">{formState.errors.full_name.message}</span>
                )}
              </label>
              <label>
                Organization
                <input {...register("organization_name")} placeholder="Northstar Labs" autoComplete="organization" />
                {formState.errors.organization_name?.message && (
                  <span className="form-error" role="alert">{formState.errors.organization_name.message}</span>
                )}
              </label>
            </div>
          )}
          <label>
            Work email
            <input {...register("email")} type="email" placeholder="you@company.com" autoComplete="email" />
            {formState.errors.email?.message && (
              <span className="form-error" role="alert">{formState.errors.email.message}</span>
            )}
          </label>
          <label>
            Password
            <input {...register("password")} type="password" placeholder={mode === "register" ? "12 characters minimum" : "Your password"} autoComplete={mode === "login" ? "current-password" : "new-password"} />
            {formState.errors.password?.message && (
              <span className="form-error" role="alert">{formState.errors.password.message}</span>
            )}
          </label>
          {error && <div className="form-error" role="alert">{error}</div>}
          <button className="primary-button" disabled={formState.isSubmitting}>
            {formState.isSubmitting ? "Please wait…" : mode === "login" ? "Sign in" : "Create workspace"}<ArrowRight size={17} />
          </button>
          <p className="auth-switch">{mode === "login" ? "New to HireFlow?" : "Already have an account?"} <Link to={mode === "login" ? "/register" : "/login"}>{mode === "login" ? "Create an account" : "Sign in"}</Link></p>
        </form>
      </main>
    </div>
  );
}

