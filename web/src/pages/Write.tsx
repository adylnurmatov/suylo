import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";
import type { GrammarMode, GrammarResult } from "../api/types";
import { GrammarHighlight } from "../components/GrammarHighlight";
import { KyInput } from "../components/KyInput";
import { ErrorBox, Loading, Spinner } from "../components/ui";
import { useAuth } from "../auth";
import { usePhraseNav } from "./Speak";

export function WritePage() {
  const { t } = useTranslation();
  const { phraseId } = useParams();
  const { user } = useAuth();
  const nav = useNavigate();
  const qc = useQueryClient();
  const { phrase, next, position } = usePhraseNav(phraseId);
  const [text, setText] = useState("");
  const [mode, setMode] = useState<GrammarMode>("hybrid");
  const [result, setResult] = useState<GrammarResult | null>(null);
  const [err, setErr] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const check = async () => {
    if (!text.trim() || busy) return;
    setBusy(true);
    setErr(null);
    try {
      setResult(await api<GrammarResult>("/grammar/check", { body: { text, mode, phrase_id: Number(phraseId) } }));
      void qc.invalidateQueries({ queryKey: ["error-profile"] });
      void qc.invalidateQueries({ queryKey: ["sets"] });
    } catch (e) {
      setErr(e);
    } finally {
      setBusy(false);
    }
  };

  if (phrase.isLoading) return <Loading />;
  if (phrase.error || !phrase.data) return <ErrorBox error={phrase.error} />;
  const p = phrase.data;
  const reset = () => { setResult(null); setText(""); setErr(null); };

  return (
    <div className="mx-auto max-w-2xl">
      <div className="mb-4 flex items-center justify-between text-sm text-slate-500">
        <Link to={`/sets/${p.set_id}`} className="text-brand-600">← {t("common.back")}</Link>
        <span>{position}</span>
      </div>

      <div className="card">
        <p className="mb-4 text-xl font-semibold">{p.prompt ?? p.translation_ru}</p>
        {!result ? (
          <>
            <KyInput value={text} onChange={setText} onSubmit={check} placeholder={t("write.placeholder")} disabled={busy} />
            <div className="mt-4 flex flex-wrap items-center gap-3">
              <button className="btn-primary" onClick={check} disabled={busy || !text.trim()}>
                {busy && <Spinner />} {busy ? t("write.checking") : t("write.check")}
              </button>
              {user?.role === "admin" && (
                <label className="ml-auto flex items-center gap-2 text-sm text-slate-500">
                  {t("write.mode")}
                  <select className="rounded-lg border border-slate-200 px-2 py-1" value={mode} onChange={(e) => setMode(e.target.value as GrammarMode)}>
                    {(["hybrid", "rules", "neural"] as const).map((m) => <option key={m} value={m}>{t(`write.modes.${m}`)}</option>)}
                  </select>
                </label>
              )}
            </div>
          </>
        ) : (
          <div className="space-y-4">
            {result.errors.length === 0 ? (
              <div className="rounded-xl bg-emerald-50 px-4 py-3 text-emerald-800 ring-1 ring-emerald-200">
                ✓ {t("write.noErrors")} <span className="ml-1 text-lg" lang="ky">{result.text}</span>
              </div>
            ) : (
              <>
                <GrammarHighlight text={result.text} errors={result.errors} />
                <div className="rounded-xl bg-emerald-50 px-4 py-3 ring-1 ring-emerald-200">
                  <div className="text-xs font-medium uppercase text-emerald-700">{t("write.corrected")}</div>
                  <div className="text-lg" lang="ky">{result.corrected}</div>
                </div>
              </>
            )}
            {result.reference_answer && !result.matches_reference && (
              <div className="rounded-xl bg-slate-50 px-4 py-3 ring-1 ring-slate-200">
                <div className="text-xs font-medium uppercase text-slate-500">{t("write.reference")}</div>
                <div className="text-lg" lang="ky">{result.reference_answer}</div>
              </div>
            )}
          </div>
        )}
        <div className="mt-4"><ErrorBox error={err} /></div>
      </div>

      {result && (
        <div className="mt-6 flex justify-center gap-3">
          <button className="btn-secondary" onClick={reset}>↻ {t("speak.again")}</button>
          {next && <button className="btn-primary" onClick={() => { reset(); nav(`/write/${next.id}`); }}>{t("speak.next")} →</button>}
        </div>
      )}
    </div>
  );
}
