import { describe, expect, it } from "vitest";
import { bandSegments, moonLitPath, skyBand } from "./geometry";

describe("moonLitPath", () => {
  it("half Moon has a straight terminator", () => {
    expect(moonLitPath(0.5, 10)).toBe("M 0 -10 A 10 10 0 0 1 0 10 A 0 10 0 0 1 0 -10 Z");
  });
  it("crescent bulges toward the lit limb, gibbous away from it", () => {
    expect(moonLitPath(0.25, 10)).toContain("A 5 10 0 0 0 0 -10");
    expect(moonLitPath(0.75, 10)).toContain("A 5 10 0 0 1 0 -10");
  });
  it("full and new are the whole disc and nothing", () => {
    expect(moonLitPath(1, 10)).toContain("A 10 10 0 0 1 0 -10");
    expect(moonLitPath(0, 10)).toContain("A 10 10 0 0 0 0 -10");
    expect(moonLitPath(1.2, 10)).toBe(moonLitPath(1, 10));
  });
});

describe("skyBand", () => {
  it("uses the twilight thresholds", () => {
    expect(skyBand(5)).toBe("day");
    expect(skyBand(-0.8)).toBe("day");
    expect(skyBand(-0.9)).toBe("civil");
    expect(skyBand(-6.1)).toBe("nautical");
    expect(skyBand(-12.1)).toBe("astronomical");
    expect(skyBand(-18.1)).toBe("night");
  });
});

describe("bandSegments", () => {
  it("merges consecutive samples of the same band", () => {
    const t = (m: number) => new Date(Date.UTC(2026, 11, 6, 12, m)).toISOString();
    const segs = bandSegments([
      { utc: t(0), alt_deg: 3 },
      { utc: t(5), alt_deg: 1 },
      { utc: t(10), alt_deg: -2 },
      { utc: t(15), alt_deg: -4 },
      { utc: t(20), alt_deg: -10 }, // midpoints: 2, -0.5, -3, -7
    ]);
    expect(segs.map((s) => s.band)).toEqual(["day", "civil", "nautical"]);
    expect(segs[0]?.end ?? 0).toBe(Date.parse(t(10)));
    expect(segs[2]?.start ?? 0).toBe(Date.parse(t(15)));
  });
});
