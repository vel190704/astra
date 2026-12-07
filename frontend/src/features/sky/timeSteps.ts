/** The time slider: +/-12 h around a base instant in 10-minute steps. */
export const STEP_MIN = 10;
export const MAX_STEPS = 72; // 12 h

/** `date` rounded down to the 10-minute grid (UTC), so requests share caches. */
export function gridBase(date: Date): Date {
  const ms = STEP_MIN * 60_000;
  return new Date(Math.floor(date.getTime() / ms) * ms);
}

export function stepInstant(base: Date, step: number): Date {
  const s = Math.max(-MAX_STEPS, Math.min(MAX_STEPS, Math.round(step)));
  return new Date(base.getTime() + s * STEP_MIN * 60_000);
}

/** ISO-8601 UTC without milliseconds, as the API expects. */
export function isoMinute(date: Date): string {
  return date.toISOString().replace(/\.\d{3}Z$/, "Z");
}

export function offsetLabel(step: number): string {
  if (step === 0) return "now";
  const minutes = Math.abs(step) * STEP_MIN;
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  return `${step > 0 ? "+" : "−"}${h ? `${h} h` : ""}${h && m ? " " : ""}${m ? `${m} min` : ""}`;
}
