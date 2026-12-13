import { describe, expect, it } from "vitest";
import { factorDetail } from "./factors";

const f = (inputs: Record<string, unknown>, note = "n") => ({ value: 0.5, note, inputs }) as never;

describe("factorDetail", () => {
  it("summarises each factor", () => {
    expect(factorDetail("alt", f({ max_alt_deg: 84.3 }))).toBe("peaks at 84°");
    expect(factorDetail("dark", f({ minutes_above: 290, alt_deg: 30 }))).toBe("290 min above 30°");
    expect(factorDetail("mag", f({ mag: 4, m_lim: 6, size_penalty_mag: 4.89 }))).toBe(
      "V 4.0 vs limit 6.0, size −4.9",
    );
    expect(factorDetail("moon", f({ sensitivity: 0 }))).toBe("not affected by moonlight");
    expect(
      factorDetail(
        "moon",
        f({ sensitivity: 1, illumination: 0.18, up_fraction: 0.25, separation_deg: 64 }),
      ),
    ).toBe("Moon 18% lit, up 25% of darkness, 64° away");
    expect(factorDetail("cloud", f({ forecast: false }))).toBe("no forecast: not counted");
    expect(factorDetail("cloud", f({ forecast: true, mean_cloud_pct: 25 }))).toBe(
      "25% cloud in darkness",
    );
    expect(factorDetail("mag", f({ mag: null }, "no catalogue magnitude"))).toBe(
      "no catalogue magnitude",
    );
  });
});
