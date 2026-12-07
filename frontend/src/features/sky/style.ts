/** Presentation only: star size and colour, DSO symbol class. Not a photometric model. */

/** Disc radius in CSS pixels: brighter stars bigger; grows gently with zoom. */
export function starRadius(mag: number, magLimit: number, zoom: number): number {
  const r = 0.45 + 0.55 * Math.max(0, magLimit + 0.5 - mag);
  return Math.min(5.5, r) * Math.sqrt(zoom);
}

/** Approximate display colour from Johnson B-V (blue-white hot stars to orange-red cool). */
export function starColour(bv: number | null): string {
  if (bv === null) return "#e8ecf4";
  const stops: [number, [number, number, number]][] = [
    [-0.3, [155, 176, 255]],
    [0.0, [202, 215, 255]],
    [0.3, [248, 247, 255]],
    [0.6, [255, 244, 234]],
    [1.0, [255, 210, 161]],
    [1.5, [255, 180, 120]],
    [2.0, [255, 150, 100]],
  ];
  const x = Math.min(2.0, Math.max(-0.3, bv));
  let i = 0;
  while (i < stops.length - 2 && x > (stops[i + 1] as [number, unknown])[0]) i++;
  const [x0, c0] = stops[i] as [number, [number, number, number]];
  const [x1, c1] = stops[i + 1] as [number, [number, number, number]];
  const f = (x - x0) / (x1 - x0);
  const c = c0.map((v, k) => Math.round(v + f * ((c1[k] as number) - v)));
  return `rgb(${c[0]}, ${c[1]}, ${c[2]})`;
}

export type DsoSymbol = "galaxy" | "open_cluster" | "globular" | "nebula" | "planetary" | "other";

export function dsoSymbol(type: string): DsoSymbol {
  if (type.startsWith("galaxy")) return "galaxy";
  if (type === "open_cluster" || type === "star_association") return "open_cluster";
  if (type === "globular_cluster") return "globular";
  if (type === "planetary_nebula") return "planetary";
  if (type.includes("nebula") || type === "hii_region" || type === "supernova_remnant")
    return "nebula";
  return "other";
}
