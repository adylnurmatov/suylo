import { useRef } from "react";

const SPECIAL = ["ө", "ү", "ң"];

/** Text input with virtual ө / ү / ң buttons (absent from the Russian keyboard layout). */
export function KyInput({
  value,
  onChange,
  onSubmit,
  placeholder,
  maxLength = 300,
  disabled,
}: {
  value: string;
  onChange: (v: string) => void;
  onSubmit?: () => void;
  placeholder?: string;
  maxLength?: number;
  disabled?: boolean;
}) {
  const ref = useRef<HTMLTextAreaElement>(null);

  const insert = (ch: string, upper: boolean) => {
    const el = ref.current;
    const c = upper ? ch.toUpperCase() : ch;
    if (!el) return onChange(value + c);
    const start = el.selectionStart ?? value.length;
    const end = el.selectionEnd ?? value.length;
    const next = (value.slice(0, start) + c + value.slice(end)).slice(0, maxLength);
    onChange(next);
    requestAnimationFrame(() => {
      el.focus();
      el.setSelectionRange(start + c.length, start + c.length);
    });
  };

  return (
    <div>
      <textarea
        ref={ref}
        className="input min-h-[96px] resize-y text-lg"
        value={value}
        maxLength={maxLength}
        placeholder={placeholder}
        disabled={disabled}
        lang="ky"
        autoCapitalize="sentences"
        spellCheck={false}
        onChange={(e) => onChange(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey && onSubmit) {
            e.preventDefault();
            onSubmit();
          }
        }}
      />
      <div className="mt-2 flex items-center gap-2">
        {SPECIAL.map((ch) => (
          <button
            key={ch}
            type="button"
            disabled={disabled}
            className="h-11 w-11 rounded-xl bg-white text-xl font-semibold ring-1 ring-slate-300 hover:bg-brand-50 active:scale-95"
            onMouseDown={(e) => e.preventDefault()}
            onClick={(e) => insert(ch, e.shiftKey)}
            title="Shift — заглавная"
          >
            {ch}
          </button>
        ))}
        <span className="ml-auto text-xs text-slate-400">
          {value.length}/{maxLength}
        </span>
      </div>
    </div>
  );
}
