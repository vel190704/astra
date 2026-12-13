/** History filters live in the URL (shareable, survive reload); pure helpers, tested in
 * history.test.ts. Keys match the API query parameters of listObservations and the exports. */
import type { operations } from "../../api/schema";
import { ANTONIADI, METHODS, TRANSPARENCY } from "./journal";

export type HistoryFilter = NonNullable<operations["listObservations"]["parameters"]["query"]>;
export type Status = NonNullable<HistoryFilter["status"]>;

export const FILTER_KEYS = [
  "status",
  "object_type",
  "night_from",
  "night_to",
  "location_id",
  "telescope_id",
  "eyepiece_id",
  "camera_id",
] as const satisfies readonly (keyof HistoryFilter)[];

const STATUSES: readonly Status[] = ["logged", "planned", "all"];

/** URL search params -> API filter; unknown keys and empty values are dropped. */
export function filterFromParams(params: URLSearchParams): HistoryFilter {
  const f: HistoryFilter = {};
  for (const key of FILTER_KEYS) {
    const v = params.get(key);
    if (!v) continue;
    if (key === "status") {
      if ((STATUSES as readonly string[]).includes(v)) f.status = v as Status;
    } else f[key] = v;
  }
  return f;
}

/** The filter as query parameters, in a stable order, without empty values. */
export function filterToParams(f: HistoryFilter): URLSearchParams {
  const p = new URLSearchParams();
  for (const key of FILTER_KEYS) {
    const v = f[key];
    if (v) p.set(key, v);
  }
  return p;
}

/** Download link for the filtered history (same filters as the list). */
export function exportHref(f: HistoryFilter, format: "csv" | "pdf"): string {
  const p = filterToParams(f);
  p.set("format", format);
  return `/api/v1/observations/export?${p.toString()}`;
}

/** Selecting rows to compare: keeps at most two, dropping the oldest pick. */
export function togglePick(picked: readonly string[], id: string): string[] {
  if (picked.includes(id)) return picked.filter((x) => x !== id);
  return [...picked, id].slice(-2);
}

/** Human label for a catalogue type key ("open_cluster" -> "open cluster"). */
export function typeLabel(t: string): string {
  return t.replaceAll("_", " ");
}

type Measured = { value: number; method: string } | null | undefined;

/** One conditions value as text, with how it was obtained; null when not recorded. */
export function measuredText(
  key: "seeing_antoniadi" | "transparency" | "nelm" | "sqm_mag_arcsec2",
  m: Measured,
): string | null {
  if (!m) return null;
  const method = METHODS.find((x) => x.value === m.method)?.label ?? m.method;
  let value: string;
  if (key === "seeing_antoniadi") {
    const a = ANTONIADI.find((x) => x.value === m.value);
    value = a ? `${a.roman} (${a.label})` : String(m.value);
  } else if (key === "transparency") {
    value = TRANSPARENCY.find((x) => x.value === m.value)?.label ?? String(m.value);
  } else if (key === "nelm") value = m.value.toFixed(1);
  else value = `${m.value.toFixed(2)} mag/arcsec²`;
  return `${value} · ${method}`;
}
