/** Pure helpers for the journal UI (tested in journal.test.ts). */
import type { ObservationRead, PlanRequest, SolarBody, TargetRow } from "../../api/client";

/** Antoniadi seeing scale (Antoniadi 1909), stored as 1-5 for I-V. */
export const ANTONIADI = [
  { value: 1, roman: "I", label: "Perfect: no quiver" },
  { value: 2, roman: "II", label: "Slight undulations, calm moments of several seconds" },
  { value: 3, roman: "III", label: "Moderate: larger air tremors" },
  { value: 4, roman: "IV", label: "Poor: constant troublesome undulations" },
  { value: 5, roman: "V", label: "Very bad: scarcely a rough sketch" },
] as const;

export type Method = "visual_estimate" | "sqm_meter" | "instrument";
export const METHODS: { value: Method; label: string }[] = [
  { value: "visual_estimate", label: "visual estimate" },
  { value: "sqm_meter", label: "SQM meter" },
  { value: "instrument", label: "instrument" },
];

export const TRANSPARENCY = [
  { value: 1, label: "Poor" },
  { value: 2, label: "Below average" },
  { value: 3, label: "Average" },
  { value: 4, label: "Above average" },
  { value: 5, label: "Excellent" },
] as const;

export const BODIES: { body: SolarBody; label: string }[] = [
  { body: "moon", label: "Moon" },
  { body: "mercury", label: "Mercury" },
  { body: "venus", label: "Venus" },
  { body: "mars", label: "Mars" },
  { body: "jupiter", label: "Jupiter" },
  { body: "saturn", label: "Saturn" },
  { body: "uranus", label: "Uranus" },
  { body: "neptune", label: "Neptune" },
  { body: "sun", label: "Sun (filtered)" },
];

const BODY_NAMES = new Set<string>(BODIES.map((b) => b.body));

/** The plan request for a targets-card row: a catalogue object, or a Solar System body. */
export function planRequestFor(row: Pick<TargetRow, "object_id" | "name">): PlanRequest | null {
  if (row.object_id) return { object_id: row.object_id };
  const body = row.name.toLowerCase();
  return BODY_NAMES.has(body) ? { body: body as SolarBody } : null;
}

function zoneOffsetMs(utcMs: number, timeZone: string): number {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone,
    hourCycle: "h23",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  }).formatToParts(new Date(utcMs));
  const get = (t: string) => Number(parts.find((p) => p.type === t)?.value);
  const asUtc = Date.UTC(
    get("year"),
    get("month") - 1,
    get("day"),
    get("hour"),
    get("minute"),
    get("second"),
  );
  return asUtc - utcMs;
}

/** "2026-12-06T21:30" read as wall-clock time in ``timeZone`` -> UTC ISO string. */
export function zonedLocalToUtc(local: string, timeZone: string): string | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})$/.exec(local);
  if (!m) return null;
  const [y, mo, d, h, mi] = m.slice(1).map(Number) as [number, number, number, number, number];
  const naive = Date.UTC(y, mo - 1, d, h, mi);
  // Two passes settle the offset across a DST change.
  let utc = naive - zoneOffsetMs(naive, timeZone);
  utc = naive - zoneOffsetMs(utc, timeZone);
  return new Date(utc).toISOString().replace(".000Z", "Z");
}

/** UTC ISO -> "YYYY-MM-DDTHH:MM" wall-clock in ``timeZone`` (for datetime-local inputs). */
export function utcToZonedLocal(iso: string, timeZone: string): string {
  const ms = Date.parse(iso);
  return new Date(ms + zoneOffsetMs(ms, timeZone)).toISOString().slice(0, 16);
}

/** Night label from the session's night_date (the local evening's date). */
export function nightLabel(nightDate: string): string {
  return new Date(`${nightDate}T12:00:00Z`).toLocaleDateString("en-GB", {
    weekday: "short", day: "numeric", month: "short", year: "numeric", timeZone: "UTC",
  }); // prettier-ignore
}

/** Photos to show: display copies, plus raw uploads a browser can show (not HEIC). */
export function gallery(o: ObservationRead) {
  const copies = new Set(o.media.map((m) => m.blob.derived_from_sha256).filter(Boolean));
  return o.media.filter((m) =>
    m.role === "display" ? true : !copies.has(m.blob.sha256) && m.blob.mime !== "image/heic",
  );
}
