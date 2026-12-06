import { describe, expect, it } from "vitest";
import type { PlanetRow } from "../../api/client";
import { afterDarkBadge } from "./badges";

const row = (p: Partial<PlanetRow>): PlanetRow =>
  ({
    up_after_dark: true,
    max_alt_dark_deg: 66.9,
    magnitude: { v_mag: 0.6, model: "", reason: null, phase_angle_deg: 1 },
    ...p,
  }) as PlanetRow;
const mag = (v: number | null) => ({ v_mag: v, model: "", reason: null, phase_angle_deg: 1 });

describe("afterDarkBadge", () => {
  it("is absent when the planet is not up after dark", () => {
    expect(afterDarkBadge(row({ up_after_dark: false }), 6)).toBeNull();
  });
  it("is normal for planets brighter than the NELM", () => {
    expect(afterDarkBadge(row({}), 4.5)?.faint).toBe(false);
  });
  it("greys out planets fainter than the NELM, defaulting to 6.0", () => {
    const neptune = afterDarkBadge(row({ magnitude: mag(7.7) }), null);
    expect(neptune?.faint).toBe(true);
    expect(neptune?.title).toContain("NELM 6.0, default 6.0");
    expect(afterDarkBadge(row({ magnitude: mag(5.6) }), null)?.faint).toBe(false); // Uranus
    expect(afterDarkBadge(row({ magnitude: mag(5.6) }), 4.0)?.faint).toBe(true); // Bortle 8
  });
  it("does not grey out an unknown magnitude", () => {
    const b = afterDarkBadge(row({ magnitude: mag(null) }), 6);
    expect(b?.faint).toBe(false);
    expect(b?.title).toContain("Magnitude unknown");
  });
});
