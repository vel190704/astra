import { useState, type ReactNode } from "react";
import type { SessionDetail, SessionUpdate } from "../../api/client";
import { DataClassBadge } from "../../components/DataClassBadge";
import { Field, FIELD, Segmented, TOUCH } from "./controls";
import { ANTONIADI, METHODS, TRANSPARENCY, type Method } from "./journal";
import { useUpdateSession } from "./useJournal";

type Key = "seeing_antoniadi" | "transparency" | "nelm" | "sqm_mag_arcsec2";

/** Seeing, transparency, NELM and SQM: observed values (data class measured), each with how
 * it was obtained. Each change is saved at once. */
export function ConditionsForm({ session }: { session: SessionDetail }) {
  const update = useUpdateSession(session.id);
  const c = session.conditions;
  const [nelm, setNelm] = useState(c.nelm?.value.toString() ?? "");
  const [sqm, setSqm] = useState(c.sqm_mag_arcsec2?.value.toString() ?? "");
  const [notes, setNotes] = useState(session.notes);

  const saveNumber = (key: "nelm" | "sqm_mag_arcsec2", raw: string) => {
    const value = raw.trim() === "" ? null : Number(raw);
    if (value === null || Number.isFinite(value)) update.mutate({ [key]: value });
  };

  /** The label, the M badge and the method of one measurement. */
  const label = (key: Key, text: string): ReactNode => (
    <span className="flex flex-wrap items-center gap-2">
      {text}
      <DataClassBadge dataClass="measured" />
      {c[key] ? (
        <select
          aria-label={`${text} method`}
          value={c[key].method}
          onChange={(e) =>
            update.mutate({ [`${key}_method`]: e.target.value as Method } as SessionUpdate)
          }
          className={`${TOUCH} rounded border border-panel-edge bg-night px-2 text-sm`}
        >
          {METHODS.map((m) => (
            <option key={m.value} value={m.value}>
              {m.label}
            </option>
          ))}
        </select>
      ) : (
        <span className="text-xs">not recorded</span>
      )}
    </span>
  );

  return (
    <section
      aria-label="Conditions"
      className="flex flex-col gap-4 rounded-lg border border-panel-edge bg-panel p-4"
    >
      <h3 className="text-sm font-semibold text-ink-dim uppercase">Conditions</h3>
      <div className="flex flex-col gap-1 text-sm">
        {label("seeing_antoniadi", "Seeing (Antoniadi)")}
        <Segmented
          label="Seeing (Antoniadi)"
          options={ANTONIADI.map((a) => ({ value: a.value, text: a.roman, title: a.label }))}
          value={c.seeing_antoniadi?.value}
          onChange={(v) => update.mutate({ seeing_antoniadi: v })}
        />
      </div>
      <div className="flex flex-col gap-1 text-sm">
        {label("transparency", "Transparency")}
        <Segmented
          label="Transparency"
          options={TRANSPARENCY.map((t) => ({
            value: t.value,
            text: `${t.value}`,
            title: t.label,
          }))}
          value={c.transparency?.value}
          onChange={(v) => update.mutate({ transparency: v })}
        />
      </div>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <div className="flex flex-col gap-1 text-sm">
          {label("nelm", "NELM")}
          <input
            aria-label="NELM (naked-eye limit)"
            inputMode="decimal"
            value={nelm}
            onChange={(e) => setNelm(e.target.value)}
            onBlur={() => saveNumber("nelm", nelm)}
            className={FIELD}
          />
        </div>
        <div className="flex flex-col gap-1 text-sm">
          {label("sqm_mag_arcsec2", "SQM")}
          <input
            aria-label="SQM (mag/arcsec²)"
            inputMode="decimal"
            value={sqm}
            onChange={(e) => setSqm(e.target.value)}
            onBlur={() => saveNumber("sqm_mag_arcsec2", sqm)}
            className={FIELD}
          />
        </div>
      </div>
      <Field label="Session notes">
        <textarea
          rows={2}
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          onBlur={() => notes !== session.notes && update.mutate({ notes })}
          className={`${FIELD} py-2`}
        />
      </Field>
      {update.isError && (
        <p role="alert" className="text-sm text-red-400">
          {update.error.message}
        </p>
      )}
    </section>
  );
}
