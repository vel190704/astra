/** Night-mode-safe controls: 48 px touch targets, and the selected state shown by a check mark
 * and a heavier border, never by colour alone (night mode turns everything red). */
import type { ReactNode } from "react";

export const TOUCH = "min-h-12 min-w-12";
export const BUTTON = `${TOUCH} rounded border border-panel-edge px-4 text-sm hover:border-accent disabled:opacity-50`;
export const FIELD = `${TOUCH} w-full rounded border border-panel-edge bg-night px-3 text-base`;

export function Segmented<T extends string | number>({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: readonly { value: T; text: string; title?: string }[];
  value: T | null | undefined;
  onChange: (v: T | null) => void;
}) {
  return (
    <div role="group" aria-label={label} className="flex flex-wrap gap-2">
      {options.map((o) => {
        const on = o.value === value;
        return (
          <button
            key={String(o.value)}
            type="button"
            title={o.title}
            aria-pressed={on}
            onClick={() => onChange(on ? null : o.value)}
            className={`${TOUCH} rounded px-3 text-base ${on ? "border-4 border-ink font-bold underline" : "border border-panel-edge"}`}
          >
            {on ? "✓ " : ""}
            {o.text}
          </button>
        );
      })}
    </div>
  );
}

export function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="flex flex-col gap-1 text-sm">
      <span className="text-ink-dim">{label}</span>
      {children}
    </label>
  );
}
