import { useState, type FormEvent, type ReactNode } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useAuth } from "../auth";
import { ErrorBox, Spinner } from "../components/ui";
import type { Lang } from "../api/types";

export function LoginPage() {
  const { t } = useTranslation();
  const { login } = useAuth();
  const nav = useNavigate();
  const loc = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErr(null);
    try {
      await login(email, password);
      nav((loc.state as { from?: string } | null)?.from ?? "/", { replace: true });
    } catch (x) {
      setErr(x);
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthCard title={t("auth.login")}>
      <form onSubmit={submit} className="space-y-4">
        <Field label={t("auth.email")}>
          <input className="input" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </Field>
        <Field label={t("auth.password")}>
          <input className="input" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
        <ErrorBox error={err} />
        <button className="btn-primary w-full" disabled={busy}>{busy && <Spinner />} {t("auth.submit")}</button>
      </form>
      <p className="mt-4 text-center text-sm text-slate-600">
        {t("auth.noAccount")} <Link className="text-brand-600" to="/register">{t("auth.createAccount")}</Link>
      </p>
    </AuthCard>
  );
}

export function RegisterPage() {
  const { t, i18n } = useTranslation();
  const { register } = useAuth();
  const nav = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [lang, setLang] = useState<Lang>(i18n.language === "ky" ? "ky" : "ru");
  const [consentVoice, setConsentVoice] = useState(false);
  const [consentResearch, setConsentResearch] = useState(false);
  const [err, setErr] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErr(null);
    try {
      await register({ email, password, ui_language: lang, consent_voice: consentVoice, consent_research: consentResearch });
      nav("/", { replace: true });
    } catch (x) {
      setErr(x);
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthCard title={t("auth.register")}>
      <form onSubmit={submit} className="space-y-4">
        <Field label={t("auth.email")}>
          <input className="input" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </Field>
        <Field label={t("auth.password")} hint={t("auth.passwordHint")}>
          <input className="input" type="password" autoComplete="new-password" minLength={8} required value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
        <Field label={t("auth.uiLanguage")}>
          <select className="input" value={lang} onChange={(e) => { const v = e.target.value as Lang; setLang(v); void i18n.changeLanguage(v); }}>
            <option value="ru">Русский</option>
            <option value="ky">Кыргызча</option>
          </select>
        </Field>
        <Check checked={consentVoice} onChange={setConsentVoice} label={t("auth.consentVoice")} />
        <Check checked={consentResearch} onChange={setConsentResearch} label={t("auth.consentResearch")} />
        <ErrorBox error={err} />
        <button className="btn-primary w-full" disabled={busy}>{busy && <Spinner />} {t("auth.createAccount")}</button>
      </form>
      <p className="mt-4 text-center text-sm text-slate-600">
        {t("auth.haveAccount")} <Link className="text-brand-600" to="/login">{t("auth.login")}</Link>
      </p>
    </AuthCard>
  );
}

function AuthCard({ title, children }: { title: string; children: ReactNode }) {
  const { t } = useTranslation();
  return (
    <div className="mx-auto max-w-md">
      <p className="mb-6 text-center text-slate-500">{t("app.tagline")}</p>
      <div className="card">
        <h1 className="mb-5 text-xl font-bold">{title}</h1>
        {children}
      </div>
    </div>
  );
}

function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    <label className="block">
      <span className="label">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-slate-500">{hint}</span>}
    </label>
  );
}

export function Check({ checked, onChange, label }: { checked: boolean; onChange: (v: boolean) => void; label: string }) {
  return (
    <label className="flex cursor-pointer items-start gap-3 text-sm text-slate-700">
      <input type="checkbox" className="mt-0.5 h-4 w-4 shrink-0 accent-brand-500" checked={checked} onChange={(e) => onChange(e.target.checked)} />
      <span>{label}</span>
    </label>
  );
}
