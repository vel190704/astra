import { describe, expect, it } from "vitest";
import { makeProjection, project, zoomAt, type View } from "./projection";

const view: View = { width: 800, height: 800, zoom: 1, panX: 0, panY: 0 };

describe("zenith projection", () => {
  const p = makeProjection(view);
  const at = (az: number, alt: number) => project(p, az, alt) as [number, number];

  it("puts the zenith in the centre and the horizon on the rim", () => {
    const [x, y] = at(123, 90);
    expect(x).toBeCloseTo(400, 6);
    expect(y).toBeCloseTo(400, 6);
    const [hx, hy] = at(0, 0);
    expect(Math.hypot(hx - 400, hy - 400)).toBeCloseTo(384, 0);
  });

  it("has north up, south down, east LEFT, west right", () => {
    expect(at(0, 30)[1]).toBeLessThan(400); // north: above centre
    expect(at(180, 30)[1]).toBeGreaterThan(400); // south: below
    expect(at(90, 30)[0]).toBeLessThan(400); // east: left
    expect(at(270, 30)[0]).toBeGreaterThan(400); // west: right
    expect(Math.abs(at(0, 30)[0] - 400)).toBeLessThan(1e-6);
  });

  it("hides points below the horizon", () => {
    expect(project(p, 45, -1)).toBeNull();
  });

  it("zooms about the cursor", () => {
    const z = zoomAt(view, 2, 600, 400);
    const before = at(270, 45);
    expect(z.zoom).toBe(2);
    const after = project(makeProjection(z), 270, 45) as [number, number];
    // The point under the cursor (600, 400) stays put; others move away from it.
    expect(Math.abs(after[0] - 600)).toBeCloseTo(Math.abs(before[0] - 600) * 2, 3);
    expect(zoomAt(view, 0.1, 0, 0).zoom).toBe(1);
  });
});
