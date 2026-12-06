import { describe, expect, it } from "vitest";
import type { SkyEvent } from "../../api/client";
import { describeEvent } from "./eventText";

const ev = (e: Partial<SkyEvent>): SkyEvent => ({
  kind: "moon_phase",
  utc: "2026-12-09T00:51:51Z",
  bodies: ["moon"],
  value_deg: null,
  detail: null,
  ...e,
});

describe("describeEvent", () => {
  it("names each kind of event", () => {
    expect(describeEvent(ev({ detail: "full_moon" }))).toBe("Full moon");
    expect(describeEvent(ev({ kind: "opposition", bodies: ["mars"] }))).toBe("Mars at opposition");
    expect(
      describeEvent(
        ev({ kind: "greatest_elongation", bodies: ["venus"], detail: "west", value_deg: 46.95 }),
      ),
    ).toBe("Venus greatest elongation west (47.0°)");
    expect(
      describeEvent(ev({ kind: "conjunction", bodies: ["moon", "jupiter"], value_deg: 1.3806 })),
    ).toBe("Moon–Jupiter conjunction (1.38°)");
  });
});
