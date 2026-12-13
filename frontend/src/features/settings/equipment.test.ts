import { describe, expect, it } from "vitest";
import { emptyValues, toBody } from "./equipment";

describe("equipment forms", () => {
  it("builds a telescope body with numbers", () => {
    const v = {
      ...emptyValues("telescopes"),
      name: " 150/1200 ",
      aperture_mm: "150",
      focal_length_mm: "1200",
    };
    expect(toBody("telescopes", v)).toEqual({
      body: { name: "150/1200", kind: "refractor", aperture_mm: 150, focal_length_mm: 1200 },
      errors: {},
    });
  });
  it("reports required, positivity, range and integer errors", () => {
    const { errors } = toBody("eyepieces", { name: "", focal_length_mm: "0", afov_deg: "130" });
    expect(errors).toEqual({
      name: "required",
      focal_length_mm: "must be more than 0",
      afov_deg: "at most 120",
    });
    expect(
      toBody("cameras", { name: "c", pixel_um: "3.76", width_px: "62.5", height_px: "x" }).errors,
    ).toEqual({
      width_px: "whole number",
      height_px: "whole number",
    });
  });
});
