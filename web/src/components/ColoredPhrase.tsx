import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { LetterResult } from "../api/types";

const COLORS: Record<string, string> = {
  correct: "text-emerald-600",
  uncertain: "text-amber-500 underline decoration-amber-300 decoration-2 underline-offset-8",
  error: "text-red-600 underline decoration-red-300 decoration-2 underline-offset-8",
};

/** The phrase with each letter coloured by verdict; tap a yellow/red letter for a hint. */
export function ColoredPhrase({ phrase, letters }: { phrase: string; letters: LetterResult[] }) {
  const { t } = useTranslation();
  const byIndex = new Map(letters.map((l) => [l.index, l]));
  const [active, setActive] = useState<LetterResult | null>(
    () => letters.find((l) => l.verdict === "error") ?? null,
  );

  return (
    <div>
      <p className="select-none break-words text-center text-3xl font-semibold leading-relaxed tracking-wide sm:text-4xl" lang="ky">
        {Array.from(phrase).map((ch, i) => {
          const l = byIndex.get(i);
          if (!l) return <span key={i} className="text-slate-400">{ch}</span>;
          const clickable = l.verdict !== "correct";
          return (
            <span
              key={i}
              role={clickable ? "button" : undefined}
              tabIndex={clickable ? 0 : undefined}
              onClick={() => clickable && setActive(l)}
              onKeyDown={(e) => clickable && e.key === "Enter" && setActive(l)}
              className={`${COLORS[l.verdict]} ${clickable ? "cursor-pointer" : ""} ${active?.index === i ? "rounded bg-slate-100" : ""}`}
              title={`${l.score}/100`}
            >
              {ch}
            </span>
          );
        })}
      </p>
      <div className="mt-3 flex justify-center gap-4 text-xs text-slate-500">
        <Legend color="bg-emerald-500" label={t("speak.correct")} />
        <Legend color="bg-amber-400" label={t("speak.uncertain")} />
        <Legend color="bg-red-500" label={t("speak.error")} />
      </div>
      {active ? (
        <div className="mt-4 rounded-xl bg-amber-50 p-4 text-sm ring-1 ring-amber-200">
          <div className="mb-1 font-semibold">
            «{active.char}» — {active.score}/100
            {active.likely_said ? <span className="ml-2 chip">[{active.likely_said}] → [{active.char}]</span> : null}
          </div>
          <div>{active.hint}</div>
        </div>
      ) : (
        letters.some((l) => l.verdict !== "correct") && <p className="mt-4 text-center text-sm text-slate-500">{t("speak.tapLetter")}</p>
      )}
    </div>
  );
}

function Legend({ color, label }: { color: string; label: string }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <span className={`h-2.5 w-2.5 rounded-full ${color}`} /> {label}
    </span>
  );
}
