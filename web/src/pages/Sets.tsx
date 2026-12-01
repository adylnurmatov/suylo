import { Link, useParams, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";
import type { Phrase, PhraseSet } from "../api/types";
import { ErrorBox, Loading, PageTitle } from "../components/ui";

export function SetsPage() {
  const { t } = useTranslation();
  const [params, setParams] = useSearchParams();
  const type = params.get("type") ?? "";
  const q = useQuery({ queryKey: ["sets"], queryFn: () => api<PhraseSet[]>("/phrase-sets") });
  const sets = (q.data ?? []).filter((s) => !type || s.type === type);

  return (
    <div>
      <PageTitle>{t("sets.title")}</PageTitle>
      <div className="mb-4 flex gap-2">
        {[["", "—"], ["speaking", t("sets.speaking")], ["writing", t("sets.writing")]].map(([v, label]) => (
          <button key={v} onClick={() => setParams(v ? { type: v } : {})}
            className={`rounded-full px-3 py-1.5 text-sm ${type === v ? "bg-brand-500 text-white" : "bg-white ring-1 ring-slate-200"}`}>
            {v ? label : "Все"}
          </button>
        ))}
      </div>
      {q.isLoading && <Loading />}
      <ErrorBox error={q.error} />
      {q.data && sets.length === 0 && <p className="text-slate-500">{t("sets.empty")}</p>}
      <div className="grid gap-4 sm:grid-cols-2">
        {sets.map((s) => (
          <Link key={s.id} to={`/sets/${s.id}`} className="card transition hover:shadow-md">
            <div className="mb-2 flex items-center gap-2">
              <span className="chip">{s.type === "speaking" ? "🎙️ " + t("sets.speaking") : "✍️ " + t("sets.writing")}</span>
              <span className="chip">{s.level}</span>
            </div>
            <div className="text-lg font-semibold">{s.title}</div>
            {s.description && <p className="mt-1 text-sm text-slate-600">{s.description}</p>}
            <div className="mt-3">
              <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                <div className="h-full bg-emerald-500" style={{ width: `${s.phrase_count ? (100 * s.done_count) / s.phrase_count : 0}%` }} />
              </div>
              <div className="mt-1 text-xs text-slate-500">{t("sets.progress", { done: s.done_count, total: s.phrase_count })}</div>
            </div>
          </Link>
        ))}
      </div>
    </div>
  );
}

export function SetPage() {
  const { t } = useTranslation();
  const { setId } = useParams();
  const sets = useQuery({ queryKey: ["sets"], queryFn: () => api<PhraseSet[]>("/phrase-sets") });
  const phrases = useQuery({ queryKey: ["set-phrases", setId], queryFn: () => api<Phrase[]>(`/phrase-sets/${setId}/phrases`) });
  const set = sets.data?.find((s) => String(s.id) === setId);
  const route = set?.type === "writing" ? "write" : "speak";

  return (
    <div>
      <PageTitle right={<Link to="/sets" className="text-sm text-brand-600">← {t("common.back")}</Link>}>{set?.title ?? "…"}</PageTitle>
      {phrases.isLoading && <Loading />}
      <ErrorBox error={phrases.error} />
      <ul className="space-y-2">
        {phrases.data?.map((p, i) => (
          <li key={p.id}>
            <Link to={`/${route}/${p.id}`} className="card flex items-center gap-4 !p-4 hover:shadow-md">
              <span className="w-6 text-right text-sm text-slate-400">{i + 1}</span>
              <span className="flex-1">
                <span className="block font-medium" lang="ky">{set?.type === "writing" ? p.prompt ?? p.translation_ru : p.text_ky}</span>
                {set?.type !== "writing" && p.translation_ru && <span className="text-sm text-slate-500">{p.translation_ru}</span>}
              </span>
              <span className="flex gap-1">
                {(set?.type === "writing" ? p.target_grammar : p.target_sounds).slice(0, 3).map((x) => (
                  <span key={x} className="chip">{x}</span>
                ))}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
