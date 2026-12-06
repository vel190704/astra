import type { PlanetRow } from "../../api/client";

/** NELM used when the location has none recorded (naked-eye limiting magnitude). */
export const DEFAULT_NELM = 6.0;

export interface AfterDarkBadge {
  faint: boolean; // fainter than the site's NELM: up, but not a naked-eye object here
  title: string;
}

/** The "up after dark" badge for a planet, or null when it does not reach 10 deg during
 * astronomical darkness. Greyed when its magnitude is fainter than the site's NELM. */
export function afterDarkBadge(
  row: PlanetRow,
  nelm: number | null | undefined,
): AfterDarkBadge | null {
  if (!row.up_after_dark) return null;
  const limit = nelm ?? DEFAULT_NELM;
  const source =
    nelm == null ? `default ${DEFAULT_NELM.toFixed(1)}; set it in Settings` : "this site";
  const peak = `Reaches ${row.max_alt_dark_deg?.toFixed(0)}° during astronomical darkness (Sun below −18°).`;
  const mag = row.magnitude.v_mag;
  if (mag !== null && mag > limit) {
    return {
      faint: true,
      title: `${peak} At mag ${mag.toFixed(1)} it is fainter than the naked-eye limit (NELM ${limit.toFixed(1)}, ${source}): use binoculars or a telescope.`,
    };
  }
  const magNote = mag === null ? " Magnitude unknown." : "";
  return { faint: false, title: `${peak}${magNote} Geometry only; ignores clouds.` };
}
