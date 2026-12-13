import { useState } from "react";
import type { SessionDetail } from "../../api/client";
import { DataClassBadge } from "../../components/DataClassBadge";
import { Field, FIELD, Segmented } from "./controls";
import { ANTONIADI, TRANSPARENCY } from "./journal";
import { useUpdateSession } from "./useJournal";

/** Seeing, transparency, NELM and SQM as judged or read by the observer (data class measured).
 * Each change is saved at once. */
export function ConditionsForm({ session }: { session: SessionDetail }) {
  const update = useUpdateSession(session.id);
  const c = session.conditions;
  const [nelm, setNelm] = useState(c.nelm?.toString() ?? "");
  const [sqm, setSqm] = useState(c.sqm_mag_arcsec2?.toString() ?? "");
  const [notes, setNotes] = useState(session.notes);

  const saveNumber = (key: "nelm" | "sqm_mag_arcsec2", raw: string) => {
    const value = raw.trim() === "" ? null : Number(raw);
    if (value === null || Number.isFinite(value)) update.mutate({ [key]: value });
  };

  return (
    <section
      aria-label="Conditions"
      className="flex flex-col gap-4 rounded-lg border border-panel-edge bg-panel p-4"
    >
      <h3 className="flex items-center gap-2 text-sm font-semibold text-ink-dim uppercase">
        Conditions <DataClassBadge dataClass="measured" />
      </h3>
      <Field label="Seeing (Antoniadi)">
        <Segmented
          label="Seeing (Antoniadi)"
          options={ANTONIADI.map((a) => ({ value: a.value, text: a.roman, title: a.label }))}
          value={c.seeing_antoniadi}
          onChange={(v) => update.mutate({ seeing_antoniadi: v })}
        />
      </Field>
      <Field label="Transparency">
        <Segmented
          label="Transparency"
          options={TRANSPARENCY.map((t) => ({
            value: t.value,
            text: `${t.value}`,
            title: t.label,
          }))}
          value={c.transparency}
          onChange={(v) => update.mutate({ transparency: v })}
        />
      </Field>
      <div className="grid grid-cols-2 gap-3">
        <Field label="NELM (naked-eye limit)">
          <input
            inputMode="decimal"
            value={nelm}
            onChange={(e) => setNelm(e.target.value)}
            onBlur={() => saveNumber("nelm", nelm)}
            className={FIELD}
          />
        </Field>
        <Field label="SQM (mag/arcsec²)">
          <input
            inputMode="decimal"
            value={sqm}
            onChange={(e) => setSqm(e.target.value)}
            onBlur={() => saveNumber("sqm_mag_arcsec2", sqm)}
            className={FIELD}
          />
        </Field>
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
