import { Fragment, useState } from "react";
import { useTranslation } from "react-i18next";
import type { GrammarErrorItem } from "../api/types";

const TYPE_LABELS: Record<string, { ru: string; ky: string }> = {
  vowel_harmony: { ru: "Сингармонизм", ky: "Үндүүлөрдүн үндөштүгү" },
  consonant_assimilation: { ru: "Согласный аффикса", ky: "Үнсүздөрдүн үндөштүгү" },
  affix_order: { ru: "Порядок аффиксов", ky: "Мүчөлөрдүн тартиби" },
  case: { ru: "Падеж", ky: "Жөндөмө" },
  orthography: { ru: "Орфография ө/ү/ң", ky: "Орфография ө/ү/ң" },
  other: { ru: "Форма слова", ky: "Сөздүн формасы" },
};

/** Learner text with underlined errors; tap or hover an error to see the explanation. */
export function GrammarHighlight({ text, errors }: { text: string; errors: GrammarErrorItem[] }) {
  const { t, i18n } = useTranslation();
  const lang = i18n.language === "ky" ? "ky" : "ru";
  const [active, setActive] = useState<number>(errors.length ? 0 : -1);
  const parts: JSX.Element[] = [];
  let pos = 0;
  errors.forEach((e, i) => {
    if (e.start > pos) parts.push(<Fragment key={`t${i}`}>{text.slice(pos, e.start)}</Fragment>);
    parts.push(
      <button
        key={`e${i}`}
        type="button"
        onClick={() => setActive(i)}
        onMouseEnter={() => setActive(i)}
        className={`rounded px-0.5 underline decoration-red-500 decoration-wavy decoration-2 underline-offset-4 ${active === i ? "bg-red-50" : ""}`}
      >
        {text.slice(e.start, e.end) || "⁁"}
      </button>,
    );
    pos = Math.max(pos, e.end);
  });
  if (pos < text.length) parts.push(<Fragment key="tail">{text.slice(pos)}</Fragment>);
  const e = errors[active];

  return (
    <div>
      <p className="break-words text-2xl leading-relaxed" lang="ky">{parts}</p>
      {e && (
        <div className="mt-4 rounded-xl bg-red-50 p-4 text-sm ring-1 ring-red-200">
          <div className="mb-2 flex flex-wrap items-center gap-2">
            <span className="text-base">
              <s className="text-red-600">{e.original}</s> → <b className="text-emerald-700">{e.suggestion}</b>
            </span>
            <span className="chip">{TYPE_LABELS[e.type]?.[lang] ?? e.type}</span>
            <span className="chip bg-slate-50 text-slate-500">{e.source === "rules" ? t("write.sourceRules") : t("write.sourceNeural")}</span>
          </div>
          <div>{lang === "ky" && e.explanation_ky ? e.explanation_ky : e.explanation}</div>
        </div>
      )}
      {errors.length > 1 && <p className="mt-2 text-xs text-slate-500">{t("write.tapError")}</p>}
    </div>
  );
}
