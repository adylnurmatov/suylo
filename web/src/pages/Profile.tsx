import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";
import type { AttemptPage, ErrorProfile, Lang, Phrase, User } from "../api/types";
import { useAuth } from "../auth";
import { ErrorBox, Loading, PageTitle, scoreColor } from "../components/ui";
import { Check } from "./Auth";

export function ProfilePage() {
  const { t, i18n } = useTranslation();
  const { user, setUser, logout } = useAuth();
  const qc = useQueryClient();
  const nav = useNavigate();
  const [msg, setMsg] = useState<string | null>(null);
  const profile = useQuery({ queryKey: ["error-profile", "full"], queryFn: () => api<ErrorProfile>("/users/me/error-profile?limit=20") });
  const history = useInfiniteQuery({
    queryKey: ["attempts"],
    initialPageParam: 0,
    queryFn: ({ pageParam }) => api<AttemptPage>(`/attempts?limit=20&offset=${pageParam}`),
    getNextPageParam: (last, all) => {
      const loaded = all.reduce((n, p) => n + p.items.length, 0);
      return loaded < last.total ? loaded : undefined;
    },
  });
  const update = useMutation({
    mutationFn: (body: Partial<User>) => api<User>("/users/me", { method: "PATCH", body }),
    onSuccess: setUser,
  });
  const del = useMutation({
    mutationFn: (account: boolean) =>
      api<{ deleted_attempts: number }>(`/users/me/data?delete_account=${account}`, { method: "DELETE" }),
    onSuccess: (r, account) => {
      if (account) {
        logout();
        nav("/register");
        return;
      }
      setMsg(t("profile.deleted", { count: r.deleted_attempts }));
      void qc.invalidateQueries();
    },
  });

  if (!user) return null;
  const p = profile.data;
  const sounds = p?.items.filter((i) => i.category === "sound") ?? [];
  const grammar = p?.items.filter((i) => i.category === "grammar") ?? [];
  const items = history.data?.pages.flatMap((pg) => pg.items) ?? [];

  return (
    <div className="space-y-6">
      <PageTitle right={<span className="text-sm text-slate-500">{user.email}</span>}>{t("profile.title")}</PageTitle>

      {profile.isLoading ? <Loading /> : p && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Stat label={t("profile.attempts")} value={p.total_attempts} />
          <Stat label={t("profile.speaking")} value={p.speaking_attempts} />
          <Stat label={t("profile.writing")} value={p.writing_attempts} />
          <Stat label={t("profile.avgScore")} value={p.avg_speaking_score ?? "—"} />
        </div>
      )}

      <section className="card">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-lg font-semibold">{t("profile.topErrors")}</h2>
          {!!p?.items.length && <Link to="/train" className="btn-primary">{t("home.train")}</Link>}
        </div>
        <div className="grid gap-6 sm:grid-cols-2">
          <ErrorBars title={`🔊 ${t("profile.speaking")}`} items={sounds} />
          <ErrorBars title={`✏️ ${t("profile.writing")}`} items={grammar} />
        </div>
      </section>

      <section className="card">
        <h2 className="mb-3 text-lg font-semibold">{t("profile.history")}</h2>
        {items.length === 0 && !history.isLoading && <p className="text-slate-500">{t("profile.empty")}</p>}
        <ul className="divide-y divide-slate-100">
          {items.map((a) => (
            <li key={a.id} className="flex items-center gap-3 py-2.5 text-sm">
              <span>{a.kind === "speaking" ? "🎙️" : "✍️"}</span>
              <span className="flex-1 truncate" lang="ky">{a.kind === "writing" ? a.input_text : a.phrase_text}</span>
              {a.error_count > 0 && <span className="chip bg-red-50 text-red-700">{a.error_count}</span>}
              {a.overall_score !== null && <span className={`w-10 text-right font-semibold ${scoreColor(a.overall_score)}`}>{Math.round(a.overall_score)}</span>}
              <span className="hidden w-28 text-right text-slate-400 sm:block">{new Date(a.created_at).toLocaleDateString(i18n.language)}</span>
            </li>
          ))}
        </ul>
        {history.hasNextPage && (
          <button className="btn-secondary mt-3" onClick={() => void history.fetchNextPage()}>{t("profile.loadMore")}</button>
        )}
      </section>

      <section className="card space-y-4">
        <label className="flex items-center gap-3 text-sm">
          <span className="w-40 text-slate-600">{t("profile.language")}</span>
          <select className="input max-w-[200px]" value={user.ui_language}
            onChange={(e) => { const v = e.target.value as Lang; void i18n.changeLanguage(v); update.mutate({ ui_language: v }); }}>
            <option value="ru">Русский</option>
            <option value="ky">Кыргызча</option>
          </select>
        </label>
        <Check checked={user.consent_voice} onChange={(v) => update.mutate({ consent_voice: v })} label={t("profile.consent")} />
        <Check checked={user.consent_research} onChange={(v) => update.mutate({ consent_research: v })} label={t("auth.consentResearch")} />
        <ErrorBox error={update.error || del.error} />
        {msg && <div className="rounded-xl bg-emerald-50 px-4 py-2 text-sm text-emerald-800">{msg}</div>}
        <div className="flex flex-wrap gap-3 border-t border-slate-100 pt-4">
          <button className="btn-secondary text-red-600" disabled={del.isPending}
            onClick={() => window.confirm(t("profile.deleteConfirm")) && del.mutate(false)}>{t("profile.delete")}</button>
          <button className="btn-danger" disabled={del.isPending}
            onClick={() => window.confirm(t("profile.deleteConfirm")) && del.mutate(true)}>{t("profile.deleteAccount")}</button>
        </div>
      </section>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="card !p-4">
      <div className="text-2xl font-bold">{value}</div>
      <div className="text-xs text-slate-500">{label}</div>
    </div>
  );
}

function ErrorBars({ title, items }: { title: string; items: ErrorProfile["items"] }) {
  const max = Math.max(1, ...items.map((i) => i.count));
  return (
    <div>
      <h3 className="mb-2 text-sm font-medium text-slate-600">{title}</h3>
      {items.length === 0 && <p className="text-sm text-slate-400">—</p>}
      <ul className="space-y-2">
        {items.slice(0, 6).map((i) => (
          <li key={i.code} className="text-sm">
            <div className="flex justify-between"><span>{i.label}</span><span className="text-slate-500">{i.count}</span></div>
            <div className="mt-1 h-2 rounded-full bg-slate-100">
              <div className="h-full rounded-full bg-red-400" style={{ width: `${(100 * i.count) / max}%` }} />
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function TrainPage() {
  const { t } = useTranslation();
  const q = useQuery({ queryKey: ["next"], queryFn: () => api<Phrase[]>("/exercises/next?limit=8"), staleTime: 0 });
  return (
    <div>
      <PageTitle>{t("train.title")}</PageTitle>
      {q.isLoading && <Loading />}
      <ErrorBox error={q.error} />
      {q.data?.length === 0 && <p className="text-slate-500">{t("train.empty")}</p>}
      <ul className="space-y-2">
        {q.data?.map((p) => (
          <li key={p.id}>
            <Link to={`/${p.kind === "writing" ? "write" : "speak"}/${p.id}`} className="card flex items-center gap-3 !p-4 hover:shadow-md">
              <span>{p.kind === "writing" ? "✍️" : "🎙️"}</span>
              <span className="flex-1 font-medium" lang="ky">{p.kind === "writing" ? p.prompt : p.text_ky}</span>
              {(p.kind === "writing" ? p.target_grammar : p.target_sounds).slice(0, 3).map((x) => <span key={x} className="chip">{x}</span>)}
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
