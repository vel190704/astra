import { describe, expect, it } from "vitest";
import { EMPTY_FORM, isValidTimeZone, validateLocationForm } from "./locationForm";

const valid = { ...EMPTY_FORM, name: "Pune", lat_deg: "18.52", lon_deg: "73.86" };

describe("validateLocationForm", () => {
  it("parses a valid form, leaving optional fields null", () => {
    expect(validateLocationForm(valid)).toEqual({
      ok: true,
      data: {
        name: "Pune",
        lat_deg: 18.52,
        lon_deg: 73.86,
        elevation_m: 0,
        tz: "Asia/Kolkata",
        bortle: null,
        nelm: null,
      },
    });
  });

  it.each([
    [{ name: "  " }, "name", "Name is required"],
    [{ lat_deg: "" }, "lat_deg", "Required"],
    [{ lat_deg: "90.5" }, "lat_deg", "Must be between -90 and 90"],
    [{ lon_deg: "east" }, "lon_deg", "Must be a number"],
    [{ lon_deg: "-180.01" }, "lon_deg", "Must be between -180 and 180"],
    [{ bortle: "4.5" }, "bortle", "Must be a whole number"],
    [{ bortle: "10" }, "bortle", "Must be between 1 and 9"],
    [{ nelm: "9" }, "nelm", "Must be between 0 and 8"],
    [{ tz: "Mars/Olympus_Mons" }, "tz", "Unknown IANA time zone"],
  ])("rejects %o", (patch, field, message) => {
    const result = validateLocationForm({ ...valid, ...patch });
    expect(result.ok).toBe(false);
    if (!result.ok) expect(result.errors[field as keyof typeof result.errors]).toBe(message);
  });

  it("accepts boundary values", () => {
    const r = validateLocationForm({ ...valid, lat_deg: "-90", lon_deg: "180", bortle: "9" });
    expect(r.ok).toBe(true);
  });
});

describe("isValidTimeZone", () => {
  it("knows IANA zones", () => {
    expect(isValidTimeZone("Asia/Kolkata")).toBe(true);
    expect(isValidTimeZone("")).toBe(false);
  });
});
