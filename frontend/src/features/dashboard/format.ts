/** Display formatting for angles and times. The API speaks UTC and degrees; the UI converts
 * to the location's IANA zone and to sexagesimal or decimal on request (PLAN.md, ADR-004). */

export type AngleFormat = "sex" | "dec";

const pad = (n: number, width = 2) => String(n).padStart(width, "0");

/** Split a non-negative value into base-60 parts, rounding the last part to `digits`
 * decimals and carrying (so 59.96 s never prints as "60.0s"). */
function sexagesimal(value: number, digits: number): [number, number, number] {
  const scale = 10 ** digits;
  const total = Math.round(value * 3600 * scale); // in units of 1/scale of the last part
  const per1 = 3600 * scale;
  const whole = Math.floor(total / per1);
  const rest = total - whole * per1;
  const minutes = Math.floor(rest / (60 * scale));
  const last = (rest - minutes * 60 * scale) / scale;
  return [whole, minutes, last];
}

const lastPart = (x: number, digits: number) =>
  digits === 0 ? pad(x) : x.toFixed(digits).padStart(3 + digits, "0");

/** Right ascension: "05h 55m 10.3s" or "88.7929°". Input in degrees. */
export function formatRa(deg: number, fmt: AngleFormat): string {
  const d = ((deg % 360) + 360) % 360;
  if (fmt === "dec") return `${d.toFixed(4)}°`;
  const [hours, m, s] = sexagesimal(d / 15, 1);
  const h = hours === 24 ? 0 : hours;
  return `${pad(h)}h ${pad(m)}m ${lastPart(s, 1)}s`;
}

/** Degrees and whole arcminutes, rounded (59.6′ carries into the next degree). */
function degMin(value: number): [number, number] {
  const total = Math.round(value * 60);
  return [Math.floor(total / 60), total % 60];
}

/** Signed angle such as declination or altitude: "+07° 24′ 25″" (or "+07° 24′" without
 * seconds) or "+7.4069°". */
export function formatSigned(deg: number, fmt: AngleFormat, seconds = true): string {
  const sign = deg < 0 ? "−" : "+";
  if (fmt === "dec") return `${sign}${Math.abs(deg).toFixed(seconds ? 4 : 2)}°`;
  if (!seconds) {
    const [d, m] = degMin(Math.abs(deg));
    return `${sign}${pad(d)}° ${pad(m)}′`;
  }
  const [d, m, s] = sexagesimal(Math.abs(deg), 0);
  return `${sign}${pad(d)}° ${pad(m)}′ ${pad(s)}″`;
}

/** Azimuth 0–360: "123° 45′" or "123.75°". */
export function formatAz(deg: number, fmt: AngleFormat): string {
  const norm = ((deg % 360) + 360) % 360;
  if (fmt === "dec") return `${norm.toFixed(2)}°`;
  const [d, m] = degMin(norm);
  return `${pad(d % 360, 3)}° ${pad(m)}′`;
}

/** "18:01" in the given IANA zone (24 h). */
export function formatTime(iso: string | null | undefined, timeZone: string): string {
  if (!iso) return "—";
  return new Intl.DateTimeFormat("en-GB", {
    timeZone,
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).format(new Date(iso));
}

/** "Wed 9 Dec, 06:21" in the given IANA zone. */
export function formatDateTime(iso: string, timeZone: string): string {
  const parts = new Intl.DateTimeFormat("en-GB", {
    timeZone,
    weekday: "short",
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).formatToParts(new Date(iso));
  const get = (t: string) => parts.find((p) => p.type === t)?.value ?? "";
  return `${get("weekday")} ${get("day")} ${get("month")}, ${get("hour")}:${get("minute")}`;
}

/** A live clock string "HH:MM:SS" in a zone. */
export function formatClock(date: Date, timeZone: string): string {
  return new Intl.DateTimeFormat("en-GB", {
    timeZone,
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hourCycle: "h23",
  }).format(date);
}

/** "10 h 05 min" between two ISO instants. */
export function formatDuration(startIso: string, endIso: string): string {
  const minutes = Math.round((Date.parse(endIso) - Date.parse(startIso)) / 60000);
  return `${Math.floor(minutes / 60)} h ${pad(minutes % 60)} min`;
}

/** Local calendar date "YYYY-MM-DD" of an instant in a zone. */
export function localDate(iso: string, timeZone: string): string {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date(iso));
}

/** A date chip such as "Mon 7 Dec" when the instant's local date is not the night's
 * evening date (`nightDate`, "YYYY-MM-DD"); null when it is. */
export function nightDateChip(
  iso: string | null | undefined,
  timeZone: string,
  nightDate: string,
): string | null {
  if (!iso || localDate(iso, timeZone) === nightDate) return null;
  const parts = new Intl.DateTimeFormat("en-GB", {
    timeZone,
    weekday: "short",
    day: "numeric",
    month: "short",
  }).formatToParts(new Date(iso));
  const get = (t: string) => parts.find((p) => p.type === t)?.value ?? "";
  return `${get("weekday")} ${get("day")} ${get("month")}`;
}
