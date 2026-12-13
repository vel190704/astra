/** Equipment kinds: fields, units and validation for the Settings forms (pure, tested). */

export type EquipmentKind = "telescopes" | "eyepieces" | "barlows" | "cameras" | "filters";

export interface FieldSpec {
  key: string;
  label: string;
  type: "text" | "number" | "integer" | "select";
  required: boolean;
  options?: readonly string[];
  min?: number; // exclusive lower bound
  max?: number; // inclusive upper bound
}

const name: FieldSpec = { key: "name", label: "Name", type: "text", required: true };

export const KINDS: Record<EquipmentKind, { title: string; fields: FieldSpec[] }> = {
  telescopes: {
    title: "Telescopes",
    fields: [
      name,
      {
        key: "kind",
        label: "Type",
        type: "select",
        required: true,
        options: ["refractor", "reflector", "catadioptric", "binoculars", "other"],
      },
      { key: "aperture_mm", label: "Aperture (mm)", type: "number", required: true, min: 0 },
      {
        key: "focal_length_mm",
        label: "Focal length (mm)",
        type: "number",
        required: true,
        min: 0,
      },
      { key: "mount", label: "Mount", type: "text", required: false },
    ],
  },
  eyepieces: {
    title: "Eyepieces",
    fields: [
      name,
      {
        key: "focal_length_mm",
        label: "Focal length (mm)",
        type: "number",
        required: true,
        min: 0,
      },
      {
        key: "afov_deg",
        label: "Apparent field (°)",
        type: "number",
        required: true,
        min: 0,
        max: 120,
      },
    ],
  },
  barlows: {
    title: "Barlows",
    fields: [name, { key: "factor", label: "Factor (×)", type: "number", required: true, min: 0 }],
  },
  cameras: {
    title: "Cameras",
    fields: [
      name,
      { key: "pixel_um", label: "Pixel (µm)", type: "number", required: true, min: 0 },
      { key: "width_px", label: "Width (px)", type: "integer", required: true, min: 0 },
      { key: "height_px", label: "Height (px)", type: "integer", required: true, min: 0 },
    ],
  },
  filters: {
    title: "Filters",
    fields: [name, { key: "band", label: "Band", type: "text", required: true }],
  },
};

export type FormValues = Record<string, string>;
export type Errors = Record<string, string>;

export function emptyValues(kind: EquipmentKind): FormValues {
  return Object.fromEntries(
    KINDS[kind].fields.map((f) => [f.key, f.type === "select" ? (f.options?.[0] ?? "") : ""]),
  );
}

/** Form strings to a request body, or field errors. */
export function toBody(
  kind: EquipmentKind,
  values: FormValues,
): { body: Record<string, string | number>; errors: Errors } {
  const body: Record<string, string | number> = {};
  const errors: Errors = {};
  for (const f of KINDS[kind].fields) {
    const raw = (values[f.key] ?? "").trim();
    if (raw === "") {
      if (f.required) errors[f.key] = "required";
      continue;
    }
    if (f.type === "number" || f.type === "integer") {
      const n = Number(raw);
      if (!Number.isFinite(n) || (f.type === "integer" && !Number.isInteger(n))) {
        errors[f.key] = f.type === "integer" ? "whole number" : "number";
      } else if (f.min !== undefined && n <= f.min) {
        errors[f.key] = `must be more than ${f.min}`;
      } else if (f.max !== undefined && n > f.max) {
        errors[f.key] = `at most ${f.max}`;
      } else {
        body[f.key] = n;
      }
    } else {
      body[f.key] = raw;
    }
  }
  return { body, errors };
}
