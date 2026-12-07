import { describe, expect, it } from "vitest";
import { buildIndex, pick, type Hit } from "./hitTest";
import { dsoSymbol, starColour, starRadius } from "./style";
import { gridBase, isoMinute, offsetLabel, stepInstant } from "./timeSteps";

describe("style", () => {
  it("makes brighter stars bigger, capped, and growing with zoom", () => {
    expect(starRadius(0, 6, 1)).toBeGreaterThan(starRadius(5, 6, 1));
    expect(starRadius(-5, 6, 1)).toBe(5.5); // capped (Venus-like)
    expect(starRadius(6.5, 6, 1)).toBeCloseTo(0.45);
    expect(starRadius(3, 6, 4)).toBeCloseTo(starRadius(3, 6, 1) * 2);
  });
  it("colours by B-V from blue to orange", () => {
    expect(starColour(-0.3)).toBe("rgb(155, 176, 255)");
    expect(starColour(2.5)).toBe("rgb(255, 150, 100)");
    expect(starColour(null)).toBe("#e8ecf4");
    expect(starColour(1.85)).toMatch(/^rgb\(255, 1[5-8]\d, 1\d\d\)$/); // Betelgeuse-like
  });
  it("maps catalogue types to symbols", () => {
    expect(dsoSymbol("galaxy_pair")).toBe("galaxy");
    expect(dsoSymbol("globular_cluster")).toBe("globular");
    expect(dsoSymbol("cluster_nebula")).toBe("nebula");
    expect(dsoSymbol("hii_region")).toBe("nebula");
    expect(dsoSymbol("planetary_nebula")).toBe("planetary");
    expect(dsoSymbol("double_star")).toBe("other");
  });
});

describe("hit testing", () => {
  const h = (x: number, y: number, kind: Hit["kind"], priority: number): Hit => ({
    x, y, kind, label: kind, index: 0, priority,
  }); // prettier-ignore
  const index = buildIndex([
    h(100, 100, "star", 3),
    h(101, 100, "planet", 1),
    h(300, 300, "dso", 2),
  ]);
  it("returns the nearest within the radius", () => {
    expect(pick(index, 298, 303)?.kind).toBe("dso");
    expect(pick(index, 200, 200)).toBeUndefined();
  });
  it("prefers the higher-priority object when nearly equidistant", () => {
    expect(pick(index, 100, 100)?.kind).toBe("planet");
  });
});

describe("time steps", () => {
  it("rounds the base down to 10 minutes and clamps steps to +/-12 h", () => {
    const base = gridBase(new Date("2026-12-06T18:07:42Z"));
    expect(isoMinute(base)).toBe("2026-12-06T18:00:00Z");
    expect(isoMinute(stepInstant(base, 3))).toBe("2026-12-06T18:30:00Z");
    expect(isoMinute(stepInstant(base, 500))).toBe("2026-12-07T06:00:00Z");
  });
  it("labels offsets", () => {
    expect(offsetLabel(0)).toBe("now");
    expect(offsetLabel(9)).toBe("+1 h 30 min");
    expect(offsetLabel(-6)).toBe("−1 h");
    expect(offsetLabel(2)).toBe("+20 min");
  });
});
