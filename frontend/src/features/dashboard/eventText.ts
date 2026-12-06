import type { SkyEvent } from "../../api/client";

const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

export function describeEvent(e: SkyEvent): string {
  const bodies = e.bodies.map(cap);
  switch (e.kind) {
    case "moon_phase":
      return cap((e.detail ?? "").replace("_", " "));
    case "opposition":
      return `${bodies[0]} at opposition`;
    case "greatest_elongation":
      return `${bodies[0]} greatest elongation ${e.detail} (${e.value_deg?.toFixed(1)}°)`;
    case "conjunction":
      return `${bodies.join("–")} conjunction (${e.value_deg?.toFixed(2)}°)`;
  }
}
