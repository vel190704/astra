import { quadtree, type Quadtree } from "d3-quadtree";

export interface Hit {
  x: number;
  y: number;
  kind: "star" | "planet" | "moon" | "sun" | "dso";
  label: string;
  index: number; // index into the layer's arrays
  priority: number; // lower wins when two are equally close (e.g. a planet over a star)
}

export function buildIndex(hits: Hit[]): Quadtree<Hit> {
  return quadtree<Hit>()
    .x((h) => h.x)
    .y((h) => h.y)
    .addAll(hits);
}

/** Nearest hit within `radius` px of (x, y); ties within 2 px go to the lower priority. */
export function pick(index: Quadtree<Hit>, x: number, y: number, radius = 10): Hit | undefined {
  const near: Hit[] = [];
  index.visit((node, x0, y0, x1, y1) => {
    if (!node.length) {
      let leaf: typeof node | undefined = node;
      while (leaf && !leaf.length) {
        const d = (leaf as { data: Hit }).data;
        if (Math.hypot(d.x - x, d.y - y) <= radius) near.push(d);
        leaf = (leaf as { next?: typeof node }).next;
      }
    }
    return x0 > x + radius || x1 < x - radius || y0 > y + radius || y1 < y - radius;
  });
  near.sort((a, b) => {
    const da = Math.hypot(a.x - x, a.y - y);
    const db = Math.hypot(b.x - x, b.y - y);
    return Math.abs(da - db) <= 2 ? a.priority - b.priority : da - db;
  });
  return near[0];
}
