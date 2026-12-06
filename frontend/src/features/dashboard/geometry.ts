/** Pure helpers for the dashboard drawings (tested in geometry.test.ts). */
import type { AltitudePoint } from "../../api/client";

/** SVG path of the Moon's lit part on a disc of radius r centred at (0, 0).
 *
 * The lit limb is a semicircle on the Sun's side; the terminator is a half-ellipse with
 * x-radius r·|1 − 2k| (k = illuminated fraction), bulging toward the lit limb for a
 * crescent and away from it for a gibbous Moon. Waxing = lit on the right, as seen from
 * the northern hemisphere with the Moon high in the south; the caller mirrors for waning. */
export function moonLitPath(fraction: number, r: number): string {
  const k = Math.min(1, Math.max(0, fraction));
  const rx = Math.abs(1 - 2 * k) * r;
  const terminatorSweep = k < 0.5 ? 0 : 1;
  return [
    `M 0 ${-r}`,
    `A ${r} ${r} 0 0 1 0 ${r}`, // lit limb, right side, top -> bottom
    `A ${rx} ${r} 0 0 ${terminatorSweep} 0 ${-r}`, // terminator, bottom -> top
    "Z",
  ].join(" ");
}

export type SkyBand = "day" | "civil" | "nautical" | "astronomical" | "night";

/** Sun altitude band; day uses the -0.8333 deg sunrise/sunset horizon. */
export function skyBand(sunAltDeg: number): SkyBand {
  if (sunAltDeg >= -50 / 60) return "day";
  if (sunAltDeg >= -6) return "civil";
  if (sunAltDeg >= -12) return "nautical";
  if (sunAltDeg >= -18) return "astronomical";
  return "night";
}

export interface BandSegment {
  band: SkyBand;
  start: number; // ms since epoch
  end: number;
}

/** Merge consecutive altitude samples into runs of the same band (band of each interval's
 * midpoint, linearly interpolated). */
export function bandSegments(curve: AltitudePoint[]): BandSegment[] {
  const out: BandSegment[] = [];
  curve.slice(1).forEach((b, i) => {
    const a = curve[i] as AltitudePoint;
    const band = skyBand((a.alt_deg + b.alt_deg) / 2);
    const start = Date.parse(a.utc);
    const end = Date.parse(b.utc);
    const last = out[out.length - 1];
    if (last && last.band === band && last.end === start) last.end = end;
    else out.push({ band, start, end });
  });
  return out;
}
