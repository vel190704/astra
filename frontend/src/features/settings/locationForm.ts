import type { Location, LocationCreate } from "../../api/client";

/** Raw form state: every field is the string the user typed. */
export interface LocationFormValues {
  name: string;
  lat_deg: string;
  lon_deg: string;
  elevation_m: string;
  tz: string;
  bortle: string;
  nelm: string;
}

export type FieldErrors = Partial<Record<keyof LocationFormValues, string>>;

export type ValidationResult =
  { ok: true; data: Omit<LocationCreate, "is_default"> } | { ok: false; errors: FieldErrors };

export const EMPTY_FORM: LocationFormValues = {
  name: "",
  lat_deg: "",
  lon_deg: "",
  elevation_m: "0",
  tz: "Asia/Kolkata",
  bortle: "",
  nelm: "",
};

export function toFormValues(loc: Location): LocationFormValues {
  return {
    name: loc.name,
    lat_deg: String(loc.lat_deg),
    lon_deg: String(loc.lon_deg),
    elevation_m: String(loc.elevation_m),
    tz: loc.tz,
    bortle: loc.bortle == null ? "" : String(loc.bortle),
    nelm: loc.nelm == null ? "" : String(loc.nelm),
  };
}

export function isValidTimeZone(tz: string): boolean {
  if (!tz) return false;
  try {
    new Intl.DateTimeFormat("en", { timeZone: tz });
    return true;
  } catch {
    return false;
  }
}

function parseNumber(raw: string): number | null {
  const s = raw.trim();
  if (s === "") return null;
  const n = Number(s);
  return Number.isFinite(n) ? n : NaN;
}

/** Mirrors the API's rules so most mistakes are caught before a request (the API is authoritative). */
export function validateLocationForm(v: LocationFormValues): ValidationResult {
  const errors: FieldErrors = {};
  const name = v.name.trim();
  if (!name) errors.name = "Name is required";
  else if (name.length > 100) errors.name = "At most 100 characters";

  const range = (key: keyof LocationFormValues, min: number, max: number, required: boolean) => {
    const n = parseNumber(v[key]);
    if (n === null) {
      if (required) errors[key] = "Required";
      return null;
    }
    if (Number.isNaN(n)) errors[key] = "Must be a number";
    else if (n < min || n > max) errors[key] = `Must be between ${min} and ${max}`;
    return n;
  };

  const lat = range("lat_deg", -90, 90, true);
  const lon = range("lon_deg", -180, 180, true);
  const elevation = range("elevation_m", -500, 9000, true);
  const bortle = range("bortle", 1, 9, false);
  if (bortle !== null && !errors.bortle && !Number.isInteger(bortle)) {
    errors.bortle = "Must be a whole number";
  }
  const nelm = range("nelm", 0, 8, false);
  if (!isValidTimeZone(v.tz.trim())) errors.tz = "Unknown IANA time zone";

  if (Object.keys(errors).length > 0) return { ok: false, errors };
  return {
    ok: true,
    data: {
      name,
      lat_deg: lat as number,
      lon_deg: lon as number,
      elevation_m: elevation as number,
      tz: v.tz.trim(),
      bortle,
      nelm,
    },
  };
}
