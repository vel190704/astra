/** Canvas renderer for the sky map. The server gives alt/az; here we only project & draw.
 *
 * GeoJSON objects (lon = az, lat = alt) are built once per map response; each frame
 * projects them with d3-geo, which clips at the horizon. Returns the hit targets drawn. */
import { geoArea, geoPath, type GeoProjection } from "d3-geo";
import type { SkyMapData } from "../../api/client";
import { moonLitPath } from "../dashboard/geometry";
import type { Hit } from "./hitTest";
import { project } from "./projection";
import { dsoSymbol, starColour, starRadius } from "./style";

export interface Layers {
  grid: boolean;
  lines: boolean;
  borders: boolean;
  milkyWay: boolean;
  dsos: boolean;
  labels: boolean;
}

export const DEFAULT_LAYERS: Layers = {
  grid: true,
  lines: true,
  borders: false,
  milkyWay: true,
  dsos: true,
  labels: true,
};

type Coords = [number, number][];
interface Prepared {
  lines: GeoJSON.MultiLineString;
  borders: GeoJSON.MultiLineString;
  milkyWay: { level: number; shape: GeoJSON.Polygon }[];
  grid: GeoJSON.MultiLineString;
}

const pairs = (flat: number[]): Coords => {
  const out: Coords = [];
  for (let i = 0; i + 1 < flat.length; i += 2) out.push([flat[i] as number, flat[i + 1] as number]);
  return out;
};

const GRID: GeoJSON.MultiLineString = {
  type: "MultiLineString",
  coordinates: [
    ...[30, 60].map((alt) => Array.from({ length: 73 }, (_, i): [number, number] => [i * 5, alt])),
    ...[0, 45, 90, 135, 180, 225, 270, 315].map((az) =>
      Array.from({ length: 19 }, (_, i): [number, number] => [az, i * 5]),
    ),
  ],
};

/** Build GeoJSON once per response (rings oriented so d3 fills the small side). */
export function prepare(data: SkyMapData): Prepared {
  return {
    lines: {
      type: "MultiLineString",
      coordinates: data.constellation_lines.flatMap((l) => l.polylines.map(pairs)),
    },
    borders: { type: "MultiLineString", coordinates: data.constellation_borders.map(pairs) },
    milkyWay: data.milky_way.flatMap((m) =>
      m.rings.map((r) => {
        const ring = pairs(r);
        const shape: GeoJSON.Polygon = { type: "Polygon", coordinates: [ring] };
        // d3 treats rings by winding; a ring covering > half the sky is the inverse.
        if (geoArea(shape) > 2 * Math.PI) shape.coordinates = [[...ring].reverse()];
        return { level: m.level, shape };
      }),
    ),
    grid: GRID,
  };
}

export interface DrawOptions {
  layers: Layers;
  magLimit: number;
  zoom: number;
  selected?: Hit;
}

const PLANET_COLOUR: Record<string, string> = {
  mercury: "#c9b79c", venus: "#fff4c2", mars: "#ff8a5c", jupiter: "#f2d7a6",
  saturn: "#e8d18c", uranus: "#a7e3e8", neptune: "#8fb3ff",
}; // prettier-ignore

export function draw(
  ctx: CanvasRenderingContext2D,
  data: SkyMapData,
  prep: Prepared,
  p: GeoProjection,
  width: number,
  height: number,
  o: DrawOptions,
): Hit[] {
  const hits: Hit[] = [];
  const path = geoPath(p, ctx);
  const [cx, cy] = p([0, 90]) ?? [width / 2, height / 2];
  const rim = Math.abs((p([0, 0]) ?? [cx, cy - 1])[1] - cy);

  ctx.clearRect(0, 0, width, height);
  ctx.fillStyle = "#0b1220";
  ctx.fillRect(0, 0, width, height);
  // Sky disc
  ctx.beginPath();
  ctx.arc(cx, cy, rim, 0, 2 * Math.PI);
  ctx.fillStyle = "#050913";
  ctx.fill();
  ctx.save();
  ctx.clip();

  if (o.layers.milkyWay) {
    for (const { level, shape } of prep.milkyWay) {
      ctx.beginPath();
      path(shape);
      ctx.fillStyle = `rgba(160, 175, 210, ${0.025 + 0.02 * level})`;
      ctx.fill();
    }
  }
  if (o.layers.grid) stroke(ctx, path, prep.grid, "rgba(122, 162, 255, 0.18)", 1);
  if (o.layers.borders) stroke(ctx, path, prep.borders, "rgba(160, 120, 200, 0.35)", 0.8, [3, 4]);
  if (o.layers.lines) stroke(ctx, path, prep.lines, "rgba(122, 162, 255, 0.45)", 1);

  // Stars, faintest first so bright ones sit on top.
  const s = data.stars;
  for (let i = s.hip.length - 1; i >= 0; i--) {
    const xy = project(p, s.az_deg[i] as number, s.alt_deg[i] as number);
    if (!xy) continue;
    const mag = s.mag[i] as number;
    ctx.beginPath();
    ctx.arc(xy[0], xy[1], starRadius(mag, o.magLimit, o.zoom), 0, 2 * Math.PI);
    ctx.fillStyle = starColour(s.bv[i] ?? null);
    ctx.fill();
    const name = s.names[String(s.hip[i])];
    hits.push({
      x: xy[0],
      y: xy[1],
      kind: "star",
      label: name ?? `HIP ${s.hip[i]}`,
      index: i,
      priority: 3,
    });
    if (name && o.layers.labels) label(ctx, name, xy, "rgba(215, 222, 234, 0.75)");
  }

  if (o.layers.dsos) {
    const d = data.dsos;
    for (let i = 0; i < d.name.length; i++) {
      const xy = project(p, d.az_deg[i] as number, d.alt_deg[i] as number);
      if (!xy) continue;
      dsoMark(ctx, xy, dsoSymbol(d.type[i] as string), 3.5 * Math.sqrt(o.zoom));
      hits.push({
        x: xy[0],
        y: xy[1],
        kind: "dso",
        label: d.name[i] as string,
        index: i,
        priority: 2,
      });
      if (o.layers.labels && (o.zoom >= 2 || /^M\d+$/.test(d.name[i] as string))) {
        label(ctx, d.name[i] as string, xy, "rgba(150, 200, 170, 0.8)");
      }
    }
  }

  data.planets.forEach((pl, i) => {
    const xy = project(p, pl.az_deg, pl.alt_deg);
    if (!xy) return;
    ctx.beginPath();
    ctx.arc(xy[0], xy[1], 3.5 * Math.sqrt(o.zoom), 0, 2 * Math.PI);
    ctx.fillStyle = PLANET_COLOUR[pl.name] ?? "#fff";
    ctx.fill();
    hits.push({ x: xy[0], y: xy[1], kind: "planet", label: pl.name, index: i, priority: 1 });
    if (o.layers.labels) label(ctx, cap(pl.name), xy, "rgba(255, 230, 170, 0.9)");
  });

  drawMoon(ctx, data, p, o.zoom, hits);

  if (o.layers.labels) {
    ctx.font = "11px Inter, system-ui, sans-serif";
    ctx.fillStyle = "rgba(138, 150, 170, 0.6)";
    ctx.textAlign = "center";
    for (const l of data.constellation_labels) {
      const xy = project(p, l.az_deg, l.alt_deg);
      if (xy) ctx.fillText(l.name.toUpperCase(), xy[0], xy[1]);
    }
  }
  if (o.selected) {
    ctx.beginPath();
    ctx.arc(o.selected.x, o.selected.y, 9, 0, 2 * Math.PI);
    ctx.strokeStyle = "#7aa2ff";
    ctx.lineWidth = 1.5;
    ctx.stroke();
  }
  ctx.restore();

  // Horizon and cardinal points
  ctx.beginPath();
  ctx.arc(cx, cy, rim, 0, 2 * Math.PI);
  ctx.strokeStyle = "rgba(122, 162, 255, 0.6)";
  ctx.lineWidth = 1.5;
  ctx.stroke();
  ctx.font = "bold 13px Inter, system-ui, sans-serif";
  ctx.fillStyle = "#d7deea";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  for (const [az, t] of [
    [0, "N"],
    [90, "E"],
    [180, "S"],
    [270, "W"],
  ] as const) {
    const xy = p([az, 3]);
    if (xy) ctx.fillText(t, xy[0], xy[1]);
  }
  ctx.textBaseline = "alphabetic";
  return hits;
}

function stroke(
  ctx: CanvasRenderingContext2D,
  path: ReturnType<typeof geoPath>,
  geo: GeoJSON.Geometry,
  colour: string,
  width: number,
  dash: number[] = [],
) {
  ctx.beginPath();
  path(geo);
  ctx.setLineDash(dash);
  ctx.strokeStyle = colour;
  ctx.lineWidth = width;
  ctx.stroke();
  ctx.setLineDash([]);
}

function label(ctx: CanvasRenderingContext2D, text: string, xy: [number, number], colour: string) {
  ctx.font = "11px Inter, system-ui, sans-serif";
  ctx.fillStyle = colour;
  ctx.textAlign = "left";
  ctx.fillText(text, xy[0] + 6, xy[1] - 5);
}

function dsoMark(ctx: CanvasRenderingContext2D, [x, y]: [number, number], kind: string, r: number) {
  ctx.strokeStyle = "rgba(150, 200, 170, 0.85)";
  ctx.lineWidth = 1;
  ctx.beginPath();
  if (kind === "galaxy") ctx.ellipse(x, y, r * 1.4, r * 0.7, -0.5, 0, 2 * Math.PI);
  else if (kind === "nebula") ctx.rect(x - r, y - r, 2 * r, 2 * r);
  else ctx.arc(x, y, r, 0, 2 * Math.PI);
  if (kind === "open_cluster") ctx.setLineDash([2, 2]);
  ctx.stroke();
  ctx.setLineDash([]);
  if (kind === "globular" || kind === "planetary") {
    ctx.beginPath();
    ctx.moveTo(x - r, y);
    ctx.lineTo(x + r, y);
    if (kind === "globular") {
      ctx.moveTo(x, y - r);
      ctx.lineTo(x, y + r);
    }
    ctx.stroke();
  }
}

function drawMoon(
  ctx: CanvasRenderingContext2D,
  data: SkyMapData,
  p: GeoProjection,
  zoom: number,
  hits: Hit[],
) {
  const m = data.moon;
  const xy = project(p, m.az_deg, m.alt_deg);
  if (!xy) return;
  const limb = p([m.limb_az_deg, m.limb_alt_deg]);
  const r = Math.max(6, 7 * Math.sqrt(zoom));
  // Lit side toward the limb point (toward the Sun), in screen space.
  const angle = limb ? Math.atan2(limb[1] - xy[1], limb[0] - xy[0]) : 0;
  ctx.save();
  ctx.translate(xy[0], xy[1]);
  ctx.beginPath();
  ctx.arc(0, 0, r, 0, 2 * Math.PI);
  ctx.fillStyle = "#1d2433";
  ctx.fill();
  ctx.rotate(angle);
  ctx.fillStyle = "#e8e4d4";
  ctx.fill(new Path2D(moonLitPath(m.illumination_pct / 100, r)));
  ctx.restore();
  hits.push({ x: xy[0], y: xy[1], kind: "moon", label: "Moon", index: 0, priority: 0 });
  label(ctx, "Moon", xy, "rgba(232, 228, 212, 0.9)");
}

const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);
