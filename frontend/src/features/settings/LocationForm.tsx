import { useId, useState, type FormEvent } from "react";
import type { LocationCreate } from "../../api/client";
import { validateLocationForm, type FieldErrors, type LocationFormValues } from "./locationForm";

const TIME_ZONES: string[] =
  typeof Intl.supportedValuesOf === "function" ? Intl.supportedValuesOf("timeZone") : [];

interface Props {
  initial: LocationFormValues;
  submitLabel: string;
  busy: boolean;
  onSubmit: (data: Omit<LocationCreate, "is_default">) => void;
  onCancel: () => void;
}

const FIELDS: { key: keyof LocationFormValues; label: string; hint?: string }[] = [
  { key: "name", label: "Name" },
  { key: "lat_deg", label: "Latitude (°)", hint: "north positive" },
  { key: "lon_deg", label: "Longitude (°)", hint: "east positive" },
  { key: "elevation_m", label: "Elevation (m)" },
  { key: "tz", label: "Time zone", hint: "IANA, e.g. Asia/Kolkata" },
  { key: "bortle", label: "Bortle class", hint: "1–9, optional" },
  { key: "nelm", label: "NELM", hint: "naked-eye limiting mag, optional" },
];

export function LocationForm({ initial, submitLabel, busy, onSubmit, onCancel }: Props) {
  const [values, setValues] = useState(initial);
  const [errors, setErrors] = useState<FieldErrors>({});
  const id = useId();

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const result = validateLocationForm(values);
    if (result.ok) {
      setErrors({});
      onSubmit(result.data);
    } else {
      setErrors(result.errors);
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      noValidate
      aria-label="Location"
      className="grid max-w-2xl grid-cols-2 gap-4 rounded-lg border border-panel-edge bg-panel p-5"
    >
      {FIELDS.map(({ key, label, hint }) => (
        <label key={key} className="flex flex-col gap-1 text-sm">
          <span className="text-ink-dim">
            {label}
            {hint && <span className="ml-1 text-xs opacity-70">({hint})</span>}
          </span>
          <input
            name={key}
            value={values[key]}
            list={key === "tz" ? `${id}-tz` : undefined}
            onChange={(e) => setValues({ ...values, [key]: e.target.value })}
            aria-invalid={errors[key] ? true : undefined}
            className="num rounded border border-panel-edge bg-night px-2 py-1.5 text-ink outline-none focus:border-accent"
          />
          {errors[key] && <span className="text-xs text-red-400">{errors[key]}</span>}
        </label>
      ))}
      <datalist id={`${id}-tz`}>
        {TIME_ZONES.map((tz) => (
          <option key={tz} value={tz} />
        ))}
      </datalist>
      <div className="col-span-2 flex gap-2">
        <button
          type="submit"
          disabled={busy}
          className="rounded bg-accent px-4 py-1.5 text-sm font-medium text-night disabled:opacity-50"
        >
          {submitLabel}
        </button>
        <button
          type="button"
          onClick={onCancel}
          className="rounded border border-panel-edge px-4 py-1.5 text-sm text-ink-dim hover:text-ink"
        >
          Cancel
        </button>
      </div>
    </form>
  );
}
