import { describe, expect, it } from "vitest";
import { planRequestFor, utcToZonedLocal, zonedLocalToUtc } from "./journal";

describe("journal helpers", () => {
  it("converts Chennai wall-clock time to UTC and back (UTC+05:30, no DST)", () => {
    expect(zonedLocalToUtc("2026-12-06T21:30", "Asia/Kolkata")).toBe("2026-12-06T16:00:00Z");
    expect(utcToZonedLocal("2026-12-06T16:00:00Z", "Asia/Kolkata")).toBe("2026-12-06T21:30");
    expect(zonedLocalToUtc("2026-12-07T00:15", "Asia/Kolkata")).toBe("2026-12-06T18:45:00Z");
  });
  it("handles a zone with DST", () => {
    expect(zonedLocalToUtc("2026-07-01T22:00", "Europe/London")).toBe("2026-07-01T21:00:00Z");
    expect(zonedLocalToUtc("2026-12-01T22:00", "Europe/London")).toBe("2026-12-01T22:00:00Z");
  });
  it("rejects malformed input", () => {
    expect(zonedLocalToUtc("21:30", "Asia/Kolkata")).toBeNull();
  });
  it("plans catalogue objects by id and planets by body", () => {
    expect(planRequestFor({ object_id: "abc", name: "M42" })).toEqual({ object_id: "abc" });
    expect(planRequestFor({ object_id: null, name: "Jupiter" })).toEqual({ body: "jupiter" });
    expect(planRequestFor({ object_id: null, name: "Pluto" })).toBeNull();
  });
});
