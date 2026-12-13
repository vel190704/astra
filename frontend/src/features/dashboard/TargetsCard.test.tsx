import { QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { SkyWeatherResponse, TargetsTonightResponse } from "../../api/client";
import { makeQueryClient } from "../../app/queryClient";
import { TargetsCard } from "./TargetsCard";
import { WeatherCard } from "./WeatherCard";

const meta = {
  data_class: "derived" as const,
  computed_at: "2026-12-06T12:00:00Z",
  location: { id: "loc", name: "Chennai", lat_deg: 13.08, lon_deg: 80.27, elevation_m: 6 },
  ephemeris: "DE440s",
  frame: "topocentric",
  refraction: "standard(10C,1010mbar)",
  ut1_source: "iers-predicted" as const,
  iers_data_date: "2026-11-12",
  iers_predicted_until: "2027-11-19",
  software: {},
};
const factor = (value: number, inputs: Record<string, unknown>) =>
  ({ value, note: "n", inputs }) as never;
const noForecast = {
  data_class: "catalogue" as const,
  available: false,
  reason: "offline mode (ASTRA_OFFLINE=1)",
  source: "Weather data by Open-Meteo.com (CC BY 4.0)",
  retrieved_at: null,
  mean_cloud_dark_pct: null,
  hours_in_dark: 0,
};
const targets = (aperture: number): TargetsTonightResponse => ({
  meta,
  data: {
    night_date: "2026-12-06",
    dark_window: [{ start_utc: "2026-12-06T13:27:09Z", end_utc: "2026-12-06T23:32:57Z" }],
    aperture_mm: aperture,
    nelm: 6,
    nelm_is_default: true,
    limiting_mag: aperture === 50 ? 10.27 : 6,
    sb_limit: 21,
    moon_illumination_pct: 18,
    moon_up_fraction: 0.25,
    weather: noForecast,
    candidates: 23,
    targets: [
      {
        object_id: "aaaaaaaa-0000-0000-0000-000000000001",
        name: "M42",
        kind: "cluster_nebula",
        mag: 4,
        score: 0.42,
        geometry: {
          max_alt_deg: 71.5,
          best_utc: "2026-12-06T19:30:00Z",
          minutes_above: 290,
          factors: { alt: factor(1, { max_alt_deg: 71.5 }), dark: factor(1, { minutes_above: 290, alt_deg: 30 }) },
        },
        conditions: {
          moon_separation_deg: 64,
          factors: {
            mag: factor(0.42, { mag: 4, m_lim: 6, size_penalty_mag: 4.89 }),
            moon: factor(0.98, { sensitivity: 1, illumination: 0.18, up_fraction: 0.25, separation_deg: 64 }),
            cloud: factor(1, { forecast: false }),
          },
        },
      },
    ],
    constants: {},
  },
}); // prettier-ignore
const weather: SkyWeatherResponse = {
  meta,
  data: {
    night_date: "2026-12-06",
    dark_window: [{ start_utc: "2026-12-06T13:27:09Z", end_utc: "2026-12-06T23:32:57Z" }],
    summary: { ...noForecast, available: true, reason: null, mean_cloud_dark_pct: 25, hours_in_dark: 11 },
    hours: [12, 13, 14].map((h) => ({
      utc: `2026-12-06T${h}:00:00Z`, cloud_pct: 25, low_pct: 20, mid_pct: 5, high_pct: 0,
      humidity_pct: 70, wind_kmh: 8,
    })),
  },
}; // prettier-ignore

let apertures: string[];
beforeEach(() => {
  apertures = [];
  vi.stubGlobal("fetch", (req: Request) => {
    const url = new URL(req.url);
    const ap = Number(url.searchParams.get("aperture_mm") ?? 7);
    if (url.pathname.endsWith("/targets/tonight")) apertures.push(String(ap));
    const body = url.pathname.endsWith("/weather") ? weather : targets(ap);
    return Promise.resolve(
      new Response(JSON.stringify(body), { headers: { "Content-Type": "application/json" } }),
    );
  });
});
afterEach(() => vi.unstubAllGlobals());

function renderCards(path = "/") {
  const router = createMemoryRouter(
    [{ path: "/", element: <><WeatherCard locationId={undefined} timeZone="Asia/Kolkata" /><TargetsCard locationId={undefined} timeZone="Asia/Kolkata" /></> }],
    { initialEntries: [path] },
  ); // prettier-ignore
  render(
    <QueryClientProvider client={makeQueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return router;
}

describe("TargetsCard", () => {
  it("ranks targets and explains each factor, geometry apart from conditions", async () => {
    renderCards();
    const card = await screen.findByRole("region", { name: "Tonight's targets" });
    const row = await within(card).findByRole("button", { name: /M42/ });
    expect(row).toHaveTextContent("best 01:00");
    fireEvent.click(row);
    expect(within(card).getByText("Geometry (where it is)")).toBeInTheDocument();
    expect(within(card).getByText("Observing conditions")).toBeInTheDocument();
    expect(within(card).getByText("V 4.0 vs limit 6.0, size −4.9")).toBeInTheDocument();
    expect(
      within(card).getByText("Moon 18% lit, up 25% of darkness, 64° away"),
    ).toBeInTheDocument();
    expect(within(card).getByText("no forecast: not counted")).toBeInTheDocument();
    expect(within(card).getByRole("link", { name: "Object page →" })).toBeInTheDocument();
  });

  it("warns when NELM is the default and shows the no-forecast badge", async () => {
    renderCards();
    const card = await screen.findByRole("region", { name: "Tonight's targets" });
    expect(await within(card).findByText(/No NELM recorded/)).toBeInTheDocument();
    expect(within(card).getByText("no forecast")).toHaveAttribute(
      "title",
      "offline mode (ASTRA_OFFLINE=1)",
    );
  });

  it("switches aperture and keeps it in the URL", async () => {
    const router = renderCards();
    const card = await screen.findByRole("region", { name: "Tonight's targets" });
    await within(card).findByText(/Limiting magnitude 6.0/);
    fireEvent.click(within(card).getByRole("radio", { name: "Binoculars (50 mm)" }));
    expect(await within(card).findByText(/Limiting magnitude 10.3/)).toBeInTheDocument();
    expect(router.state.location.search).toBe("?aperture=50");
    fireEvent.click(within(card).getByRole("radio", { name: /Custom/ }));
    fireEvent.change(within(card).getByRole("spinbutton", { name: "Custom aperture in mm" }), {
      target: { value: "80" },
    });
    await waitFor(() => expect(apertures).toContain("80"));
  });
});

describe("WeatherCard", () => {
  it("shows hourly clouds, darkness and the credit", async () => {
    renderCards();
    const card = await screen.findByRole("region", { name: "Clouds tonight" });
    expect(
      await within(card).findByText("25% cloud on average during darkness"),
    ).toBeInTheDocument();
    const bars = within(card).getByRole("img", { name: "hourly cloud cover" }).children;
    expect(bars).toHaveLength(3);
    expect(bars[0]?.className).toContain("bg-sky-300/30"); // 12:00 UTC: before darkness
    expect(bars[1]?.className).toContain("bg-sky-300/70"); // 13:00-14:00 overlaps darkness
    expect(
      within(card).getByRole("link", { name: "Weather data by Open-Meteo.com" }),
    ).toBeInTheDocument();
  });
});
