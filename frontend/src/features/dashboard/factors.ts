/** Wording for the target-score factors (presentation only). */
import type { FactorRead } from "../../api/client";

export const FACTOR_LABELS: Record<string, string> = {
  alt: "Peak altitude",
  dark: "Time high in darkness",
  mag: "Bright enough",
  moon: "Moonlight",
  cloud: "Cloud",
};

const fmt = (v: unknown, unit = "", digits = 1) =>
  typeof v === "number" ? `${v.toFixed(digits)}${unit}` : "—";

/** A short human summary of a factor's inputs. */
export function factorDetail(name: string, f: FactorRead): string {
  const i = f.inputs;
  switch (name) {
    case "alt":
      return `peaks at ${fmt(i.max_alt_deg, "°", 0)}`;
    case "dark":
      return `${fmt(i.minutes_above, " min", 0)} above ${fmt(i.alt_deg, "°", 0)}`;
    case "mag":
      if (i.mag === null || i.mag === undefined) return f.note;
      return `V ${fmt(i.mag)} vs limit ${fmt(i.m_lim)}${"sb_margin" in i ? `, SB margin ${fmt(i.sb_margin)}` : ""}${"size_penalty_mag" in i ? `, size −${fmt(i.size_penalty_mag)}` : ""}`;
    case "moon":
      if (i.sensitivity === 0) return "not affected by moonlight";
      return `Moon ${fmt(Number(i.illumination) * 100, "%", 0)} lit, up ${fmt(Number(i.up_fraction) * 100, "%", 0)} of darkness${i.separation_deg !== null ? `, ${fmt(i.separation_deg, "°", 0)} away` : ""}`;
    case "cloud":
      return i.forecast
        ? `${fmt(i.mean_cloud_pct, "%", 0)} cloud in darkness`
        : "no forecast: not counted";
    default:
      return f.note;
  }
}
