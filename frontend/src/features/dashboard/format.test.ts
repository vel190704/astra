import { describe, expect, it } from "vitest";
import {
  formatAz,
  formatDateTime,
  formatDuration,
  formatRa,
  formatSigned,
  formatTime,
  nightDateChip,
} from "./format";

describe("formatRa", () => {
  it("formats hours, minutes, seconds", () => {
    // Betelgeuse, RA 88.7929375° = 5h 55m 10.305s
    expect(formatRa(88.7929375, "sex")).toBe("05h 55m 10.3s");
    expect(formatRa(88.7929375, "dec")).toBe("88.7929°");
  });
  it("carries rounding into minutes and wraps 24h to 0h", () => {
    expect(formatRa(15 * (1 + 59 / 60 + 59.97 / 3600), "sex")).toBe("02h 00m 00.0s");
    expect(formatRa(359.99999, "sex")).toBe("00h 00m 00.0s");
    expect(formatRa(-15, "sex")).toBe("23h 00m 00.0s");
  });
});

describe("formatSigned", () => {
  it("formats signed degrees with arcminutes and arcseconds", () => {
    expect(formatSigned(7.407064, "sex")).toBe("+07° 24′ 25″");
    expect(formatSigned(-16.716116, "sex")).toBe("−16° 42′ 58″");
    expect(formatSigned(-16.716116, "dec")).toBe("−16.7161°");
  });
  it("rounds to whole arcminutes when seconds are off, with carry", () => {
    expect(formatSigned(45.2, "sex", false)).toBe("+45° 12′");
    expect(formatSigned(44.9999, "sex", false)).toBe("+45° 00′");
    expect(formatSigned(-0.25, "dec", false)).toBe("−0.25°");
  });
});

describe("formatAz", () => {
  it("formats 0–360 with three-digit degrees", () => {
    expect(formatAz(123.75, "sex")).toBe("123° 45′");
    expect(formatAz(5.5, "sex")).toBe("005° 30′");
    expect(formatAz(359.9999, "sex")).toBe("000° 00′");
    expect(formatAz(-90, "dec")).toBe("270.00°");
  });
});

describe("times", () => {
  it("converts UTC to the location's zone", () => {
    // Chennai is UTC+05:30 all year (no DST).
    expect(formatTime("2026-12-06T12:11:31Z", "Asia/Kolkata")).toBe("17:41");
    expect(formatTime("2026-12-06T12:11:31Z", "UTC")).toBe("12:11");
    expect(formatTime(null, "UTC")).toBe("—");
  });
  it("formats a date and time and a duration", () => {
    expect(formatDateTime("2026-12-09T00:51:51Z", "Asia/Kolkata")).toBe("Wed 9 Dec, 06:21");
    expect(formatDuration("2026-12-06T13:27:09Z", "2026-12-06T23:32:57Z")).toBe("10 h 06 min");
  });
});

describe("nightDateChip", () => {
  it("marks times not on the evening's local date", () => {
    // Night of 2026-12-06 in Chennai: 17:41 IST is that evening, 05:18 IST is next morning.
    expect(nightDateChip("2026-12-06T12:11:31Z", "Asia/Kolkata", "2026-12-06")).toBeNull();
    expect(nightDateChip("2026-12-06T23:48:16Z", "Asia/Kolkata", "2026-12-06")).toBe("Mon 7 Dec");
    // 23:00 UTC is already the 7th in IST but still the 6th in UTC.
    expect(nightDateChip("2026-12-06T23:00:00Z", "UTC", "2026-12-06")).toBeNull();
    expect(nightDateChip(null, "UTC", "2026-12-06")).toBeNull();
  });
});
