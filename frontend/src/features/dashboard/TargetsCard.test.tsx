import { QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { SkyWeatherResponse, TargetRow, TargetsTonightResponse } from "../../api/client";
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
  data_class: "derived" as const,
  available: false,
  reason: "offline mode (ASTRA_OFFLINE=1)",
  source: "open-meteo",
  model: "ECMWF IFS 0.25 deg",
  model_run_utc: null as string | null,
  attribution: "Weather data by Open-Meteo.com (CC BY 4.0)",
  retrieved_at: null,
  mean_cloud_dark_pct: null,
  hours_in_dark: 0,
};
const m42 = (aperture: number) =>
  ({
    object_id: "aaaaaaaa-0000-0000-0000-000000000001",
    name: "M42",
    kind: "cluster_nebula",
    group: "deep_sky",
    mag: 4,
    score: aperture === 50 ? 0.97 : 0.42,
    limiting_factor: aperture === 50 ? null : "mag",
    limiting_label: aperture === 50 ? null : "too faint for 7 mm",
    geometry: {
      max_alt_deg: 71.5,
      best_utc: "2026-12-06T19:30:00Z",
      minutes_above: 290,
      factors: {
        alt: factor(1, { max_alt_deg: 71.5 }),
        dark: factor(1, { minutes_above: 290, alt_deg: 30 }),
      },
    },
    conditions: {
      moon_separation_deg: 64,
      factors: {
        mag: factor(0.42, { mag: 4, m_lim: 6, size_penalty_mag: 4.89 }),
        moon: factor(0.98, {
          sensitivity: 1,
          illumination: 0.18,
          up_fraction: 0.25,
          separation_deg: 64,
        }),
        cloud: factor(1, { forecast: false }),
      },
    },
  }) as TargetRow;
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
    equipment: null,
    candidates: 23,
    groups: [
      {
        key: "solar_system",
        title: "Moon & planets",
        candidates: 8,
        targets: [
          {
            ...m42(aperture),
            object_id: null,
            name: "Jupiter",
            kind: "planet",
            group: "solar_system",
            score: 1,
            limiting_factor: null,
            limiting_label: null,
            geometry: { ...m42(aperture).geometry, best_utc: "2026-12-06T16:40:00Z" },
          },
        ],
      },
      { key: "stars", title: "Stars", candidates: 7, targets: [] },
      { key: "deep_sky", title: "Deep sky", candidates: 8, targets: [m42(aperture)] },
    ],
    constants: {},
  },
}); // prettier-ignore
const weather: SkyWeatherResponse = {
  meta,
  data: {
    night_date: "2026-12-06",
    dark_window: [{ start_utc: "2026-12-06T13:27:09Z", end_utc: "2026-12-06T23:32:57Z" }],
    summary: {
      ...noForecast,
      available: true,
      reason: null,
      mean_cloud_dark_pct: 25,
      hours_in_dark: 11,
      model_run_utc: "2026-12-12T18:00:00Z",
    },
    hours: [12, 13, 14].map((h) => ({
      utc: `2026-12-06T${h}:00:00Z`, cloud_pct: 25, low_pct: 20, mid_pct: 5, high_pct: 0,
      humidity_pct: 70, wind_kmh: 8,
    })),
  },
}; // prettier-ignore

const setups = {
  visual: [
    { telescope_id: "t1", eyepiece_id: "e1", barlow_id: null, label: "150/1200 + 25 mm",
      magnification: 48, true_fov_deg: 1.0833, exit_pupil_mm: 3.125, focal_ratio: 8,
      max_useful_magnification: 300, warnings: [] },
    { telescope_id: "t1", eyepiece_id: "e1", barlow_id: "b1", label: "150/1200 + 25 mm + 2×",
      magnification: 96, true_fov_deg: 0.54, exit_pupil_mm: 1.56, focal_ratio: 16,
      max_useful_magnification: 300, warnings: [] },
  ],
  imaging: [],
}; // prettier-ignore
const equipped = (): TargetsTonightResponse => {
  const t = targets(150);
  t.data.equipment = {
    data_class: "derived", telescope_id: "t1", eyepiece_id: "e1", label: "150/1200 + 25 mm",
    aperture_mm: 150, magnification: 48, exit_pupil_mm: 3.125, true_fov_deg: 1.0833,
  }; // prettier-ignore
  return t;
};

let apertures: string[];
let plans: unknown[];
beforeEach(() => {
  apertures = [];
  plans = [];
  vi.stubGlobal("fetch", async (req: Request) => {
    const url = new URL(req.url);
    if (url.pathname.endsWith("/observations/plan")) {
      plans.push(await req.json());
      return new Response("{}", { status: 201, headers: { "Content-Type": "application/json" } });
    }
    const ap = Number(url.searchParams.get("aperture_mm") ?? 7);
    const scope = url.searchParams.get("telescope_id");
    if (url.pathname.endsWith("/targets/tonight")) apertures.push(scope ?? String(ap));
    const body = url.pathname.endsWith("/weather")
      ? weather
      : url.pathname.endsWith("/equipment/setups")
        ? setups
        : scope
          ? equipped()
          : targets(ap);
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
    const deep = await within(card).findByRole("region", { name: "Deep sky" });
    expect(deep).toHaveTextContent("top 1 of 8");
    const row = within(deep).getByRole("button", { name: /M42/ });
    expect(row).toHaveTextContent("01:00Mon 7 Dec"); // peak 19:30 UTC = 01:00 IST, after midnight
    expect(row).toHaveTextContent("too faint for 7 mm");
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

  it("groups by kind; best time has no chip before midnight", async () => {
    renderCards();
    const card = await screen.findByRole("region", { name: "Tonight's targets" });
    const solar = await within(card).findByRole("region", { name: "Moon & planets" });
    const jupiter = within(solar).getByRole("button", { name: /Jupiter/ });
    expect(jupiter).toHaveTextContent("22:10"); // 16:40 UTC, same evening: no date chip
    expect(jupiter).not.toHaveTextContent("Dec");
    const stars = within(card).getByRole("region", { name: "Stars" });
    expect(stars).toHaveTextContent("Nothing scores above zero tonight.");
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
    const deep = within(card).getByRole("region", { name: "Deep sky" });
    expect(deep).not.toHaveTextContent("too faint"); // 50 mm lifts M42 above the limit
    fireEvent.click(within(card).getByRole("radio", { name: /Custom/ }));
    fireEvent.change(within(card).getByRole("spinbutton", { name: "Custom aperture in mm" }), {
      target: { value: "80" },
    });
    await waitFor(() => expect(apertures).toContain("80"));
  });
});

describe("TargetsCard plan", () => {
  it("adds a catalogue object or a planet to tonight's journal plan", async () => {
    renderCards();
    const card = await screen.findByRole("region", { name: "Tonight's targets" });
    const deep = await within(card).findByRole("region", { name: "Deep sky" });
    const m42 = within(deep).getByRole("button", { name: /M42/ }).closest("li");
    fireEvent.click(within(m42 as HTMLElement).getByRole("button", { name: "Add to plan" }));
    expect(await within(m42 as HTMLElement).findByText("✓ In plan")).toBeInTheDocument();
    const solar = within(card).getByRole("region", { name: "Moon & planets" });
    const jupiter = within(solar)
      .getByRole("button", { name: /Jupiter/ })
      .closest("li");
    fireEvent.click(within(jupiter as HTMLElement).getByRole("button", { name: "Add to plan" }));
    await waitFor(() => expect(plans).toHaveLength(2));
    expect(plans[1]).toEqual({ body: "jupiter", location_id: null });
    expect(plans[0]).toMatchObject({ location_id: null });
    expect(Object.keys(plans[0] as object)).toContain("object_id");
  });
});

describe("TargetsCard with my equipment", () => {
  it("offers my visual setups without Barlows and scores for the telescope", async () => {
    const router = renderCards();
    const card = await screen.findByRole("region", { name: "Tonight's targets" });
    const select = await within(card).findByRole("combobox", { name: "My equipment" });
    const options = within(select)
      .getAllByRole("option")
      .map((o) => o.textContent);
    expect(options).toEqual(["choose a setup…", "150/1200 + 25 mm: 48×, exit pupil 3.1 mm"]);
    fireEvent.change(select, { target: { value: "t1/e1" } });
    expect(
      await within(card).findByText(/150\/1200 \+ 25 mm: 48×, exit pupil 3.1 mm, field 65′/),
    ).toBeInTheDocument();
    expect(router.state.location.search).toBe("?telescope=t1&eyepiece=e1");
    expect(apertures).toContain("t1");
    fireEvent.click(within(card).getByRole("radio", { name: "Naked eye (7 mm)" }));
    await waitFor(() => expect(router.state.location.search).toBe(""));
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
