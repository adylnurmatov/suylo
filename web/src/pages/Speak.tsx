import { useCallback, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { api, apiUrl } from "../api/client";
import type { Phrase, PronunciationResult } from "../api/types";
import { useAuth } from "../auth";
import { ColoredPhrase } from "../components/ColoredPhrase";
import { ErrorBox, Loading, ScoreRing, Spinner } from "../components/ui";
import { extForMime, useRecorder } from "../hooks/useRecorder";

export function usePhraseNav(phraseId: string | undefined) {
  const phrase = useQuery({ queryKey: ["phrase", phraseId], queryFn: () => api<Phrase>(`/phrases/${phraseId}`) });
  const siblings = useQuery({
    queryKey: ["set-phrases", String(phrase.data?.set_id)],
    queryFn: () => api<Phrase[]>(`/phrase-sets/${phrase.data!.set_id}/phrases`),
    enabled: !!phrase.data,
  });
  const list = siblings.data ?? [];
  const idx = list.findIndex((p) => String(p.id) === phraseId);
  const next = idx >= 0 && idx < list.length - 1 ? list[idx + 1] : null;
  return { phrase, next, position: idx >= 0 ? `${idx + 1} / ${list.length}` : "" };
}

export function SpeakPage() {
  const { t } = useTranslation();
  const { phraseId } = useParams();
  const { user } = useAuth();
  const nav = useNavigate();
  const qc = useQueryClient();
  const { phrase, next, position } = usePhraseNav(phraseId);
  const [result, setResult] = useState<PronunciationResult | null>(null);
  const [err, setErr] = useState<unknown>(null);
  const [sending, setSending] = useState(false);

  const send = useCallback(
    async (blob: Blob) => {
      setSending(true);
      setErr(null);
      const fd = new FormData();
      fd.append("audio", blob, `recording.${extForMime(blob.type)}`);
      fd.append("phrase_id", String(phraseId));
      try {
        setResult(await api<PronunciationResult>("/pronunciation/assess", { body: fd }));
        void qc.invalidateQueries({ queryKey: ["error-profile"] });
        void qc.invalidateQueries({ queryKey: ["sets"] });
      } catch (e) {
        setErr(e);
      } finally {
        setSending(false);
      }
    },
    [phraseId, qc],
  );
  const rec = useRecorder(send);

  if (phrase.isLoading) return <Loading />;
  if (phrase.error || !phrase.data) return <ErrorBox error={phrase.error} />;
  const p = phrase.data;
  const again = () => { setResult(null); setErr(null); rec.reset(); };

  return (
    <div className="mx-auto max-w-2xl">
      <div className="mb-4 flex items-center justify-between text-sm text-slate-500">
        <Link to={`/sets/${p.set_id}`} className="text-brand-600">← {t("common.back")}</Link>
        <span>{position}</span>
      </div>

      <div className="card text-center">
        {!result || result.status !== "ok" ? (
          <>
            <p className="text-3xl font-semibold leading-relaxed sm:text-4xl" lang="ky">{p.text_ky}</p>
            {p.translation_ru && <p className="mt-2 text-slate-500">{p.translation_ru}</p>}
          </>
        ) : (
          <>
            <div className="mb-4 flex items-center justify-center gap-4">
              <ScoreRing score={result.overall_score} />
              <div className="text-left text-sm text-slate-500">
                <div className="font-medium text-slate-700">{t("speak.score")}</div>
                {p.translation_ru}
              </div>
            </div>
            <ColoredPhrase key={result.attempt_id ?? result.latency_ms} phrase={result.phrase} letters={result.letters} />
          </>
        )}

        {p.reference_audio_url && (
          <div className="mt-5 flex justify-center">
            <audio controls preload="none" src={apiUrl(p.reference_audio_url)} className="h-10 w-full max-w-xs">
              {t("speak.listen")}
            </audio>
          </div>
        )}
      </div>

      {result?.status === "wrong_phrase" && (
        <div className="mt-4 rounded-xl bg-amber-50 px-4 py-3 text-sm text-amber-800 ring-1 ring-amber-200">
          {t("speak.wrongPhrase")}
          {result.recognized && <div className="mt-1 text-xs">{t("speak.recognized")}: «{result.recognized}»</div>}
        </div>
      )}
      <div className="mt-4"><ErrorBox error={err} /></div>
      {rec.error && (
        <div className="mt-4 rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700 ring-1 ring-red-200">
          {t(
            rec.error === "denied" ? "speak.micDenied" : rec.error === "missing" ? "speak.micMissing"
              : rec.error === "insecure" ? "speak.insecure" : rec.error === "unsupported" ? "speak.unsupported" : "errors.generic",
          )}
        </div>
      )}

      <div className="mt-6 flex flex-col items-center gap-4">
        {result ? (
          <div className="flex gap-3">
            <button className="btn-secondary" onClick={again}>↻ {t("speak.again")}</button>
            {next && <button className="btn-primary" onClick={() => { again(); nav(`/speak/${next.id}`); }}>{t("speak.next")} →</button>}
          </div>
        ) : sending ? (
          <div className="flex items-center gap-2 text-slate-600"><Spinner /> {t("speak.sending")}</div>
        ) : (
          <>
            <button
              onClick={rec.state === "recording" ? rec.stop : rec.start}
              className={`relative flex h-24 w-24 items-center justify-center rounded-full text-white shadow-lg transition active:scale-95 ${rec.state === "recording" ? "bg-red-600" : "bg-brand-500 hover:bg-brand-600"}`}
              aria-label={rec.state === "recording" ? t("speak.stop") : t("speak.record")}
            >
              {rec.state === "recording" && (
                <span className="absolute inset-0 rounded-full bg-red-400 opacity-60" style={{ transform: `scale(${1 + rec.level * 0.5})` }} />
              )}
              <span className="relative text-3xl">{rec.state === "recording" ? "■" : "🎙️"}</span>
            </button>
            <div className="text-sm text-slate-500">
              {rec.state === "recording" ? (
                <span className="font-medium text-red-600">{t("speak.stop")} · {(rec.elapsed / 1000).toFixed(1)} / 10 с</span>
              ) : (
                t("speak.record")
              )}
            </div>
            {rec.state === "recording" && (
              <div className="h-2 w-48 overflow-hidden rounded-full bg-slate-200">
                <div className="h-full bg-emerald-500 transition-[width] duration-75" style={{ width: `${Math.round(rec.level * 100)}%` }} />
              </div>
            )}
            <p className="text-xs text-slate-400">{t("speak.autoStop")}</p>
          </>
        )}
        {user && !user.consent_voice && <p className="text-xs text-slate-400">{t("speak.noConsent")}</p>}
      </div>
    </div>
  );
}
