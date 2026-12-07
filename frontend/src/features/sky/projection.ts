/** Zenith-centred stereographic projection for the sky map (ADR-009).
 *
 * Alt/az is treated as a lon/lat sphere (lon = azimuth, lat = altitude). The view is
 * centred on the zenith, north at the top and east on the left, as a planisphere held
 * overhead; the horizon (altitude 0) is the clip circle. d3-geo clips great-circle
 * segments that cross the horizon. */
import { geoStereographic, type GeoProjection } from "d3-geo";

export interface View {
  width: number;
  height: number;
  zoom: number; // 1 = whole sky fits
  panX: number; // pixels
  panY: number;
}

export function makeProjection(view: View): GeoProjection {
  const radius = (Math.min(view.width, view.height) / 2) * 0.96;
  // In d3's stereographic the horizon (90 deg from the centre) lands at radius = scale.
  // rotate([0, -90, 180]) puts the zenith in the centre with north up and east on the
  // left (checked in projection.test.ts); no reflection is needed.
  return geoStereographic()
    .rotate([0, -90, 180])
    .clipAngle(90)
    .scale(radius * view.zoom)
    .translate([view.width / 2 + view.panX, view.height / 2 + view.panY])
    .precision(0.5);
}

/** Screen point of (az, alt), or null below the horizon. */
export function project(p: GeoProjection, azDeg: number, altDeg: number): [number, number] | null {
  if (altDeg < 0) return null;
  const xy = p([azDeg, altDeg]);
  return xy ? [xy[0], xy[1]] : null;
}

/** Zoom about a screen point (keeps the sky under the cursor fixed). */
export function zoomAt(view: View, factor: number, x: number, y: number): View {
  const zoom = Math.min(16, Math.max(1, view.zoom * factor));
  const k = zoom / view.zoom;
  const cx = view.width / 2 + view.panX;
  const cy = view.height / 2 + view.panY;
  return {
    ...view,
    zoom,
    panX: view.panX + (x - cx) * (1 - k),
    panY: view.panY + (y - cy) * (1 - k),
  };
}
