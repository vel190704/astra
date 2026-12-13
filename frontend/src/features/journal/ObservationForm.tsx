import { useState, type FormEvent } from "react";
import type { ObservationRead, SearchHit, SolarBody } from "../../api/client";
import { SearchBox } from "../../components/SearchBox";
import { useEquipmentList } from "../settings/useEquipment";
import { BUTTON, Field, FIELD, Segmented } from "./controls";
import { BODIES, zonedLocalToUtc } from "./journal";
import { useCreateObservation, useUpdateObservation } from "./useJournal";

type Target = { object_id: string; name: string } | { body: SolarBody; name: string };

/** Log an observation: a new one, or a planned one (target fixed). Notes and conclusions are
 * separate fields (PLAN.md). Without a time it is logged "now". */
export function ObservationForm({
  sessionId,
  timeZone,
  planned,
  onDone,
}: {
  sessionId: string;
  timeZone: string;
  planned?: ObservationRead;
  onDone: () => void;
}) {
  const [target, setTarget] = useState<Target | null>(null);
  const [kind, setKind] = useState<"visual" | "imaging">(planned?.kind ?? "visual");
  const [gear, setGear] = useState<Record<string, string>>({});
  const [time, setTime] = useState("");
  const [description, setDescription] = useState("");
  const [conclusions, setConclusions] = useState("");
  const [error, setError] = useState<string | null>(null);
  const create = useCreateObservation();
  const update = useUpdateObservation();
  const lists = {
    telescope_id: useEquipmentList("telescopes"),
    eyepiece_id: useEquipmentList("eyepieces"),
    barlow_id: useEquipmentList("barlows"),
    camera_id: useEquipmentList("cameras"),
    filter_id: useEquipmentList("filters"),
  };
  const shown =
    kind === "visual"
      ? (["telescope_id", "eyepiece_id", "barlow_id"] as const)
      : (["telescope_id", "camera_id", "filter_id"] as const);
  const labels = { telescope_id: "Telescope", eyepiece_id: "Eyepiece", barlow_id: "Barlow",
    camera_id: "Camera", filter_id: "Filter" }; // prettier-ignore

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const at = time ? zonedLocalToUtc(time, timeZone) : null;
    if (time && !at) return setError("time: use the date and time picker");
    const equipment = Object.fromEntries(shown.map((k) => [k, gear[k] || null]));
    const fields = { status: "logged" as const, kind, observed_at_utc: at, description, conclusions,
      ...equipment }; // prettier-ignore
    const opts = { onSuccess: onDone, onError: (err: Error) => setError(err.message) };
    if (planned) update.mutate({ id: planned.id, body: fields }, opts);
    else if (!target) setError("choose a target");
    else {
      const t = "body" in target ? { body: target.body } : { object_id: target.object_id };
      create.mutate({ session_id: sessionId, ...t, ...fields }, opts);
    }
  };

  return (
    <form
      onSubmit={submit}
      aria-label="Log observation"
      className="flex flex-col gap-4 rounded-lg border border-accent/60 bg-panel p-4"
    >
      {planned ? (
        <h3 className="text-lg font-semibold">Log {planned.target.name}</h3>
      ) : (
        <Field label="Target">
          {target ? (
            <span className="flex items-center gap-3 text-lg font-semibold">
              {target.name}
              <button type="button" className={BUTTON} onClick={() => setTarget(null)}>
                Change
              </button>
            </span>
          ) : (
            <div className="flex flex-col gap-2">
              <SearchBox
                label="Find a catalogue object"
                className="relative"
                onSelect={(h: SearchHit) => setTarget({ object_id: h.id, name: h.primary_name })}
              />
              <div role="group" aria-label="Solar System" className="flex flex-wrap gap-2">
                {BODIES.map((b) => (
                  <button
                    key={b.body}
                    type="button"
                    className={BUTTON}
                    onClick={() => setTarget({ body: b.body, name: b.label })}
                  >
                    {b.label}
                  </button>
                ))}
              </div>
            </div>
          )}
        </Field>
      )}
      <Segmented
        label="Kind"
        options={[
          { value: "visual", text: "Visual" },
          { value: "imaging", text: "Imaging" },
        ]}
        value={kind}
        onChange={(v) => v && setKind(v)}
      />
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        {shown.map((k) => (
          <Field key={k} label={labels[k]}>
            <select
              value={gear[k] ?? ""}
              onChange={(e) => setGear({ ...gear, [k]: e.target.value })}
              className={FIELD}
            >
              <option value="">none</option>
              {lists[k].data?.map((i) => (
                <option key={i.id} value={i.id}>
                  {i.name}
                </option>
              ))}
            </select>
          </Field>
        ))}
      </div>
      <Field label={`Time (${timeZone}); empty = now`}>
        <input
          type="datetime-local"
          value={time}
          onChange={(e) => setTime(e.target.value)}
          className={FIELD}
        />
      </Field>
      <Field label="What I saw (personal visual notes)">
        <textarea
          rows={4}
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          className={`${FIELD} py-2`}
        />
      </Field>
      <Field label="Conclusions">
        <textarea
          rows={2}
          value={conclusions}
          onChange={(e) => setConclusions(e.target.value)}
          className={`${FIELD} py-2`}
        />
      </Field>
      {error && (
        <p role="alert" className="text-sm text-red-400">
          {error}
        </p>
      )}
      <div className="flex gap-3">
        <button
          type="submit"
          className={`${BUTTON} border-accent font-semibold`}
          disabled={create.isPending || update.isPending}
        >
          Save as logged
        </button>
        <button type="button" className={BUTTON} onClick={onDone}>
          Cancel
        </button>
      </div>
    </form>
  );
}
