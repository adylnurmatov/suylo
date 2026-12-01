import { useState, type FormEvent } from "react";
import { NavLink, Outlet, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { api, apiUrl } from "../../api/client";
import type { AdminStats, ApiKey, Phrase, PhraseSet } from "../../api/types";
import { ErrorBox, Loading, PageTitle } from "../../components/ui";

const splitList = (s: string) => s.split(",").map((x) => x.trim()).filter(Boolean);

export function AdminLayout() {
  const { t } = useTranslation();
  const tab = ({ isActive }: { isActive: boolean }) =>
    `rounded-lg px-3 py-2 text-sm font-medium ${isActive ? "bg-slate-900 text-white" : "bg-white ring-1 ring-slate-200"}`;
  return (
    <div>
      <PageTitle>{t("admin.title")}</PageTitle>
      <div className="mb-5 flex flex-wrap gap-2">
        <NavLink to="/admin" end className={tab}>{t("admin.sets")}</NavLink>
        <NavLink to="/admin/stats" className={tab}>{t("admin.stats")}</NavLink>
        <NavLink to="/admin/keys" className={tab}>{t("admin.keys")}</NavLink>
      </div>
      <Outlet />
    </div>
  );
}

// ------------------------------------------------------------------ phrase sets
export function AdminSetsPage() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const sets = useQuery({ queryKey: ["sets"], queryFn: () => api<PhraseSet[]>("/phrase-sets") });
  const [form, setForm] = useState({ title: "", type: "speaking", level: "A1", description: "" });
  const create = useMutation({
    mutationFn: () => api<PhraseSet>("/admin/phrase-sets", { body: form }),
    onSuccess: () => { setForm({ ...form, title: "", description: "" }); void qc.invalidateQueries({ queryKey: ["sets"] }); },
  });
  const remove = useMutation({
    mutationFn: (id: number) => api(`/admin/phrase-sets/${id}`, { method: "DELETE" }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["sets"] }),
  });

  return (
    <div className="space-y-5">
      <form className="card grid gap-3 sm:grid-cols-4" onSubmit={(e: FormEvent) => { e.preventDefault(); create.mutate(); }}>
        <input className="input sm:col-span-2" placeholder={t("admin.title_")} required value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
        <select className="input" value={form.type} onChange={(e) => setForm({ ...form, type: e.target.value })}>
          <option value="speaking">speaking</option>
          <option value="writing">writing</option>
        </select>
        <select className="input" value={form.level} onChange={(e) => setForm({ ...form, level: e.target.value })}>
          {["A1", "A2", "B1"].map((l) => <option key={l}>{l}</option>)}
        </select>
        <input className="input sm:col-span-3" placeholder={t("admin.description")} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
        <button className="btn-primary" disabled={create.isPending}>{t("admin.newSet")}</button>
        <div className="sm:col-span-4"><ErrorBox error={create.error} /></div>
      </form>
      {sets.isLoading && <Loading />}
      <ul className="space-y-2">
        {sets.data?.map((s) => (
          <li key={s.id} className="card flex items-center gap-3 !p-4">
            <span className="chip">{s.type}</span>
            <span className="chip">{s.level}</span>
            <NavLink to={`/admin/sets/${s.id}`} className="flex-1 font-medium text-brand-700">{s.title}</NavLink>
            <span className="text-sm text-slate-500">{s.phrase_count}</span>
            <button className="text-sm text-red-600" onClick={() => window.confirm(t("admin.confirmDelete")) && remove.mutate(s.id)}>
              {t("admin.delete")}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

// ------------------------------------------------------------------ phrases of a set
type PhraseForm = { text_ky: string; translation_ru: string; prompt: string; target_sounds: string; target_grammar: string };
const emptyForm: PhraseForm = { text_ky: "", translation_ru: "", prompt: "", target_sounds: "", target_grammar: "" };

export function AdminSetPage() {
  const { t } = useTranslation();
  const { setId } = useParams();
  const qc = useQueryClient();
  const key = ["set-phrases", setId];
  const phrases = useQuery({ queryKey: key, queryFn: () => api<Phrase[]>(`/phrase-sets/${setId}/phrases`) });
  const sets = useQuery({ queryKey: ["sets"], queryFn: () => api<PhraseSet[]>("/phrase-sets") });
  const set = sets.data?.find((s) => String(s.id) === setId);
  const [editing, setEditing] = useState<number | "new" | null>(null);
  const [form, setForm] = useState<PhraseForm>(emptyForm);
  const refresh = () => { void qc.invalidateQueries({ queryKey: key }); void qc.invalidateQueries({ queryKey: ["sets"] }); };

  const save = useMutation({
    mutationFn: () => {
      const body = {
        text_ky: form.text_ky, translation_ru: form.translation_ru || null, prompt: form.prompt || null,
        target_sounds: splitList(form.target_sounds), target_grammar: splitList(form.target_grammar),
      };
      return editing === "new"
        ? api<Phrase>("/admin/phrases", { body: { ...body, set_id: Number(setId) } })
        : api<Phrase>(`/admin/phrases/${editing}`, { method: "PUT", body });
    },
    onSuccess: () => { setEditing(null); setForm(emptyForm); refresh(); },
  });
  const remove = useMutation({ mutationFn: (id: number) => api(`/admin/phrases/${id}`, { method: "DELETE" }), onSuccess: refresh });
  const upload = useMutation({
    mutationFn: ({ id, file }: { id: number; file: File }) => {
      const fd = new FormData();
      fd.append("audio", file);
      return api<Phrase>(`/admin/phrases/${id}/reference-audio`, { body: fd });
    },
    onSuccess: refresh,
  });

  const startEdit = (p: Phrase) => {
    setEditing(p.id);
    setForm({ text_ky: p.text_ky, translation_ru: p.translation_ru ?? "", prompt: p.prompt ?? "",
      target_sounds: p.target_sounds.join(", "), target_grammar: p.target_grammar.join(", ") });
  };

  const editor = (
    <form className="card grid gap-3" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
      <input className="input" lang="ky" required placeholder={t("admin.text")} value={form.text_ky} onChange={(e) => setForm({ ...form, text_ky: e.target.value })} />
      <input className="input" placeholder={t("admin.translation")} value={form.translation_ru} onChange={(e) => setForm({ ...form, translation_ru: e.target.value })} />
      {set?.type === "writing" && (
        <input className="input" placeholder={t("admin.prompt")} value={form.prompt} onChange={(e) => setForm({ ...form, prompt: e.target.value })} />
      )}
      <div className="grid gap-3 sm:grid-cols-2">
        <input className="input" placeholder={t("admin.targetSounds")} value={form.target_sounds} onChange={(e) => setForm({ ...form, target_sounds: e.target.value })} />
        <input className="input" placeholder={t("admin.targetGrammar")} value={form.target_grammar} onChange={(e) => setForm({ ...form, target_grammar: e.target.value })} />
      </div>
      <ErrorBox error={save.error} />
      <div className="flex gap-2">
        <button className="btn-primary" disabled={save.isPending}>{t("admin.save")}</button>
        <button type="button" className="btn-secondary" onClick={() => { setEditing(null); setForm(emptyForm); }}>{t("admin.cancel")}</button>
      </div>
    </form>
  );

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold">{set?.title}</h2>
        {editing === null && <button className="btn-primary" onClick={() => { setForm(emptyForm); setEditing("new"); }}>+ {t("admin.newPhrase")}</button>}
      </div>
      {editing === "new" && editor}
      {phrases.isLoading && <Loading />}
      <ErrorBox error={upload.error || remove.error} />
      <ul className="space-y-2">
        {phrases.data?.map((p) =>
          editing === p.id ? <li key={p.id}>{editor}</li> : (
            <li key={p.id} className="card !p-4">
              <div className="flex flex-wrap items-start gap-3">
                <div className="min-w-0 flex-1">
                  <div className="font-medium" lang="ky">{p.text_ky}</div>
                  <div className="text-sm text-slate-500">{p.prompt ?? p.translation_ru}</div>
                  <div className="mt-1 flex flex-wrap gap-1">
                    {[...p.target_sounds, ...p.target_grammar].map((x) => <span key={x} className="chip">{x}</span>)}
                  </div>
                </div>
                <div className="flex items-center gap-3 text-sm">
                  {p.reference_audio_url && <audio controls preload="none" src={apiUrl(p.reference_audio_url)} className="h-8 w-40" />}
                  <label className="cursor-pointer text-brand-600">
                    {t("admin.upload")}
                    <input type="file" accept="audio/*" className="hidden"
                      onChange={(e) => { const f = e.target.files?.[0]; if (f) upload.mutate({ id: p.id, file: f }); e.target.value = ""; }} />
                  </label>
                  <button className="text-slate-600" onClick={() => startEdit(p)}>{t("admin.edit")}</button>
                  <button className="text-red-600" onClick={() => window.confirm(t("admin.confirmDelete")) && remove.mutate(p.id)}>{t("admin.delete")}</button>
                </div>
              </div>
            </li>
          ),
        )}
      </ul>
    </div>
  );
}

// ------------------------------------------------------------------ stats
export function AdminStatsPage() {
  const { t } = useTranslation();
  const q = useQuery({ queryKey: ["admin-stats"], queryFn: () => api<AdminStats>("/admin/stats") });
  if (q.isLoading) return <Loading />;
  if (!q.data) return <ErrorBox error={q.error} />;
  const s = q.data;
  const max = Math.max(1, ...s.top_errors.map((e) => e.count));
  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Tile label={t("admin.users")} value={s.users} />
        <Tile label={t("profile.speaking")} value={s.attempts.speaking} sub={s.avg_score.speaking != null ? `⌀ ${s.avg_score.speaking}` : undefined} />
        <Tile label={t("profile.writing")} value={s.attempts.writing} />
        <Tile label={t("admin.sets")} value={`${s.phrase_sets} / ${s.phrases}`} />
      </div>
      <div className="grid gap-5 sm:grid-cols-2">
        <section className="card">
          <h3 className="mb-3 font-semibold">{t("profile.topErrors")}</h3>
          <ul className="space-y-2 text-sm">
            {s.top_errors.map((e) => (
              <li key={e.category + e.code}>
                <div className="flex justify-between"><span>{e.category === "sound" ? "🔊" : "✏️"} {e.label}</span><span>{e.count}</span></div>
                <div className="mt-1 h-2 rounded-full bg-slate-100"><div className="h-full rounded-full bg-brand-500" style={{ width: `${(100 * e.count) / max}%` }} /></div>
              </li>
            ))}
          </ul>
        </section>
        <section className="card space-y-4">
          <div>
            <h3 className="mb-2 font-semibold">{t("admin.latency")}</h3>
            {Object.entries(s.latency_ms).map(([k, v]) => (
              <div key={k} className="flex justify-between text-sm"><span>{k}</span><span>{v.p50} / {v.p95} ms</span></div>
            ))}
          </div>
          <div>
            <h3 className="mb-2 font-semibold">{t("admin.hardest")}</h3>
            <ul className="space-y-1 text-sm">
              {s.hardest_phrases.map((p) => (
                <li key={p.id} className="flex justify-between gap-2"><span lang="ky">{p.text}</span><span className="text-slate-500">{p.avg_score} ({p.attempts})</span></li>
              ))}
            </ul>
          </div>
        </section>
      </div>
    </div>
  );
}

function Tile({ label, value, sub }: { label: string; value: string | number; sub?: string }) {
  return (
    <div className="card !p-4">
      <div className="text-2xl font-bold">{value}</div>
      <div className="text-xs text-slate-500">{label} {sub && <span className="ml-1">{sub}</span>}</div>
    </div>
  );
}

// ------------------------------------------------------------------ API keys
export function AdminKeysPage() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const keys = useQuery({ queryKey: ["api-keys"], queryFn: () => api<ApiKey[]>("/admin/api-keys") });
  const [owner, setOwner] = useState("");
  const [limit, setLimit] = useState(60);
  const [created, setCreated] = useState<string | null>(null);
  const create = useMutation({
    mutationFn: () => api<ApiKey>("/admin/api-keys", { body: { owner, rate_limit: limit } }),
    onSuccess: (k) => { setCreated(k.key ?? null); setOwner(""); void qc.invalidateQueries({ queryKey: ["api-keys"] }); },
  });
  const revoke = useMutation({
    mutationFn: (id: number) => api(`/admin/api-keys/${id}`, { method: "DELETE" }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["api-keys"] }),
  });
  return (
    <div className="space-y-4">
      <form className="card flex flex-wrap items-end gap-3" onSubmit={(e) => { e.preventDefault(); create.mutate(); }}>
        <label className="flex-1"><span className="label">{t("admin.owner")}</span>
          <input className="input" required value={owner} onChange={(e) => setOwner(e.target.value)} /></label>
        <label className="w-40"><span className="label">{t("admin.rateLimit")}</span>
          <input className="input" type="number" min={1} value={limit} onChange={(e) => setLimit(Number(e.target.value))} /></label>
        <button className="btn-primary">{t("admin.create")}</button>
      </form>
      {created && (
        <div className="rounded-xl bg-amber-50 p-4 text-sm ring-1 ring-amber-200">
          {t("admin.keyOnce")} <code className="break-all font-mono">{created}</code>
        </div>
      )}
      <ul className="space-y-2">
        {keys.data?.map((k) => (
          <li key={k.id} className="card flex items-center gap-3 !p-4 text-sm">
            <code className="font-mono">{k.key_prefix}…</code>
            <span className="flex-1">{k.owner}</span>
            <span>{k.rate_limit}/min</span>
            <span className={`chip ${k.active ? "bg-emerald-50 text-emerald-700" : ""}`}>{k.active ? t("admin.active") : t("admin.revoked")}</span>
            {k.active && <button className="text-red-600" onClick={() => revoke.mutate(k.id)}>{t("admin.revoke")}</button>}
          </li>
        ))}
      </ul>
    </div>
  );
}
