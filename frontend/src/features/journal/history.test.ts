import { describe, expect, it } from "vitest";
import {
  exportHref,
  filterFromParams,
  filterToParams,
  measuredText,
  togglePick,
  typeLabel,
} from "./history";

describe("history filters", () => {
  it("reads known, non-empty keys from the URL", () => {
    const f = filterFromParams(
      new URLSearchParams("status=all&object_type=galaxy&night_from=&bogus=1&telescope_id=t1"),
    );
    expect(f).toEqual({ status: "all", object_type: "galaxy", telescope_id: "t1" });
  });

  it("drops an unknown status (the API default, logged, applies)", () => {
    expect(filterFromParams(new URLSearchParams("status=deleted"))).toEqual({});
  });

  it("round-trips through query parameters in a stable order", () => {
    const f = { night_to: "2026-12-31", status: "planned" as const, night_from: "2026-12-01" };
    const p = filterToParams(f);
    expect(p.toString()).toBe("status=planned&night_from=2026-12-01&night_to=2026-12-31");
    expect(filterFromParams(p)).toEqual(f);
  });

  it("builds export links with the same filters", () => {
    expect(exportHref({ object_type: "planet" }, "pdf")).toBe(
      "/api/v1/observations/export?object_type=planet&format=pdf",
    );
    expect(exportHref({}, "csv")).toBe("/api/v1/observations/export?format=csv");
  });
});

describe("compare picks", () => {
  it("keeps at most two, dropping the oldest", () => {
    expect(togglePick([], "a")).toEqual(["a"]);
    expect(togglePick(["a", "b"], "c")).toEqual(["b", "c"]);
    expect(togglePick(["a", "b"], "a")).toEqual(["b"]);
  });
});

describe("labels", () => {
  it("formats types and measured values with their method", () => {
    expect(typeLabel("open_cluster")).toBe("open cluster");
    expect(measuredText("nelm", null)).toBeNull();
    expect(measuredText("nelm", { value: 4.4, method: "visual_estimate" })).toBe(
      "4.4 · visual estimate",
    );
    expect(measuredText("seeing_antoniadi", { value: 3, method: "visual_estimate" })).toBe(
      "III (Moderate: larger air tremors) · visual estimate",
    );
    expect(measuredText("sqm_mag_arcsec2", { value: 18.5, method: "sqm_meter" })).toBe(
      "18.50 mag/arcsec² · SQM meter",
    );
  });
});
