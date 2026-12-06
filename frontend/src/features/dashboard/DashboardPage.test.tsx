import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type {
  Location,
  PlanetRow,
  SkyEventsResponse,
  SkyMeta,
  SkyPlanetsResponse,
  SkySummaryResponse,
} from "../../api/client";
import { makeQueryClient } from "../../app/queryClient";
import { DashboardPage } from "./DashboardPage";

// Values shaped like the real API for Chennai, night of 2026-12-06 (see test_sky.py).
const LOC_ID = "11111111-1111-1111-1111-111111111111";
const chennai: Location = {
  id: LOC_ID,
  name: "Chennai",
  lat_deg: 13.0827,
  lon_deg: 80.2707,
  elevation_m: 6,
  tz: "Asia/Kolkata",
  bortle: null,
  nelm: null,
  is_default: true,
  created_at: "2026-11-29T00:00:00Z",
  updated_at: "2026-11-29T00:00:00Z",
};
const meta: SkyMeta = {
  data_class: "derived",
  computed_at: "2026-12-06T12:00:00Z",
  location: { id: LOC_ID, name: "Chennai", lat_deg: 13.0827, lon_deg: 80.2707, elevation_m: 6 },
  ephemeris: "DE440s",
  frame: "topocentric",
  refraction: "standard(10C,1010mbar)",
  ut1_source: "iers-predicted",
  iers_data_date: "2026-11-12",
  iers_predicted_until: "2027-11-19",
  software: { astra: "0.1.0" },
};
const pair = (dusk: string, dawn: string) => ({ dusk_utc: dusk, dawn_utc: dawn });
const summary: SkySummaryResponse = {
  meta,
  data: {
    night_date: "2026-12-06",
    window_start_utc: "2026-12-06T06:38:55Z",
    window_end_utc: "2026-12-07T06:38:55Z",
    sun: {
      sunset_utc: "2026-12-06T12:11:31Z",
      sunrise_utc: "2026-12-07T00:48:01Z",
      civil: pair("2026-12-06T12:34:00Z", "2026-12-07T00:25:30Z"),
      nautical: pair("2026-12-06T13:00:30Z", "2026-12-06T23:59:00Z"),
      astronomical: pair("2026-12-06T13:27:09Z", "2026-12-06T23:32:57Z"),
      altitude_curve: [
        { utc: "2026-12-06T11:11:31Z", alt_deg: 14 },
        { utc: "2026-12-06T12:11:31Z", alt_deg: -0.9 },
        { utc: "2026-12-06T18:00:00Z", alt_deg: -70 },
        { utc: "2026-12-07T01:48:01Z", alt_deg: 14 },
      ],
    },
    moon: {
      rise_utc: "2026-12-06T22:30:00Z",
      transit_utc: "2026-12-07T04:40:00Z",
      set_utc: "2026-12-06T10:50:00Z",
      phase_at_utc: "2026-12-06T18:38:55Z",
      up_at_sunset: false,
      rose_utc: null,
      illumination_geocentric_pct: 4.9,
      illumination_topocentric_pct: 4.72,
      elongation_deg: 334.5,
      phase_name: "waning crescent",
      waxing: false,
    },
    dark_window: [{ start_utc: "2026-12-06T13:27:09Z", end_utc: "2026-12-06T23:32:57Z" }],
    dark_window_moon_down: [{ start_utc: "2026-12-06T13:27:09Z", end_utc: "2026-12-06T22:30:00Z" }],
  },
};
const planet = (p: Partial<PlanetRow>): PlanetRow => ({
  name: "saturn",
  ephemeris_body: "saturn barycenter",
  ra_deg: 88.7929375,
  dec_deg: 7.407064,
  apparent_ra_deg: 88.8,
  apparent_dec_deg: 7.4,
  alt_deg: 72.7,
  az_deg: 225.9,
  distance_au: 9.1,
  elongation_deg: 135,
  magnitude: { v_mag: 0.63, model: "M&H 2018", reason: null, phase_angle_deg: 4.2 },
  constellation: "Cet",
  up_at_sunset: false,
  rose_utc: null,
  rise_utc: "2026-12-06T08:00:00Z",
  transit_utc: "2026-12-06T14:10:00Z",
  set_utc: "2026-12-06T20:20:00Z", // 01:50 IST on the 7th
  transit_alt_deg: 80,
  always_up: false,
  never_up: false,
  max_alt_dark_deg: 77.7,
  up_after_dark: true,
  ...p,
});
const planets: SkyPlanetsResponse = {
  meta,
  data: {
    at_utc: "2026-12-06T15:00:00Z",
    night_date: "2026-12-06",
    planets: [
      planet({}),
      planet({
        name: "neptune",
        ephemeris_body: "neptune barycenter",
        up_at_sunset: true,
        rose_utc: "2026-12-06T07:44:54Z",
        rise_utc: null,
        magnitude: { v_mag: 7.73, model: "M&H", reason: null, phase_angle_deg: 1.5 },
      }),
      planet({
        name: "mercury",
        ephemeris_body: "mercury",
        alt_deg: -53.3,
        constellation: "Lib",
        up_after_dark: false,
        max_alt_dark_deg: 7.6,
        magnitude: {
          v_mag: null,
          model: "M&H",
          reason: "phase angle outside",
          phase_angle_deg: 171,
        },
      }),
    ],
  },
};
const events: SkyEventsResponse = {
  meta,
  data: {
    from_utc: "2026-12-06T00:00:00Z",
    to_utc: "2027-01-05T00:00:00Z",
    conjunction_max_sep_deg: 2,
    events: [
      {
        kind: "moon_phase",
        utc: "2026-12-09T00:51:51Z",
        bodies: ["moon"],
        value_deg: null,
        detail: "new_moon",
      },
      {
        kind: "conjunction",
        utc: "2026-12-27T16:26:11Z",
        bodies: ["moon", "jupiter"],
        value_deg: 1.3806,
        detail: null,
      },
    ],
  },
};

const json = (body: unknown) =>
  new Response(JSON.stringify(body), {
    status: 200,
    headers: { "Content-Type": "application/json" },
  });

beforeEach(() => {
  vi.stubGlobal("fetch", (req: Request) => {
    const path = new URL(req.url).pathname;
    const body = {
      "/api/v1/locations": [chennai],
      "/api/v1/sky/summary": summary,
      "/api/v1/sky/planets": planets,
      "/api/v1/sky/events": events,
    }[path];
    return Promise.resolve(body ? json(body) : new Response("{}", { status: 404 }));
  });
});
afterEach(() => vi.unstubAllGlobals());

function renderPage(path = "/") {
  const client = makeQueryClient();
  client.setDefaultOptions({ queries: { retry: false } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <DashboardPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("DashboardPage", () => {
  it("shows location, twilight and Moon in the location's zone", async () => {
    renderPage();
    const sun = await screen.findByRole("region", { name: /Sun & twilight/ });
    // IST = UTC+05:30; the morning time carries its date chip.
    const sunRow = within(sun).getByText("Sunset / sunrise").closest("tr") as HTMLElement;
    expect(sunRow).toHaveTextContent("17:41 / 06:18Mon 7 Dec");
    expect(within(sun).getByText("10 h 06 min")).toBeInTheDocument();
    const loc = screen.getByRole("region", { name: "Location" });
    expect(within(loc).getByText("Chennai")).toBeInTheDocument();
    expect(within(loc).getByText("Local (Asia/Kolkata)")).toBeInTheDocument();
    const moon = screen.getByRole("region", { name: "Moon" });
    expect(within(moon).getByText("waning crescent")).toBeInTheDocument();
    expect(moon).toHaveTextContent("4.9 % geocentric");
    expect(moon).toHaveTextContent("4.7 % from Chennai");
    expect(within(moon).getByRole("img", { name: "Moon, waning crescent" })).toBeInTheDocument();
  });

  it("lists planets with badges and toggles angle format", async () => {
    renderPage();
    const table = await screen.findByRole("region", { name: /Planets/ });
    const saturn = within(table).getByText("saturn").closest("tr") as HTMLElement;
    expect(within(saturn).getByText("05h 55m 10.3s")).toBeInTheDocument();
    expect(within(saturn).getByText("up after dark")).toHaveClass("text-emerald-300");
    expect(within(saturn).getByText("19:40")).toBeInTheDocument(); // transit, same evening
    expect(within(saturn).getByText("Mon 7 Dec")).toBeInTheDocument(); // set 01:50 next day
    // Neptune is up but fainter than the default NELM 6.0 (Chennai has none recorded).
    const neptune = within(table).getByText("neptune").closest("tr") as HTMLElement;
    expect(within(neptune).getByText("up at sunset")).toHaveAttribute("title", "Rose 13:14");
    const faint = within(neptune).getByText("up after dark");
    expect(faint).toHaveClass("text-ink-dim");
    expect(faint.title).toContain("fainter than the naked-eye limit (NELM 6.0");
    const mercury = within(table).getByText("mercury").closest("tr") as HTMLElement;
    expect(within(mercury).queryByText("up after dark")).toBeNull();
    expect(within(mercury).getByTitle("phase angle outside")).toHaveTextContent("—");
    expect(screen.getAllByLabelText("data class: derived").length).toBeGreaterThanOrEqual(4);
    expect(screen.getAllByText(/UT1 predicted/).length).toBeGreaterThan(0);
    expect(
      screen.getAllByText(/IERS: measured to 2026-11-12, predicted to 2027-11-19/).length,
    ).toBeGreaterThan(0);

    await userEvent.click(screen.getByRole("button", { name: "Decimal" }));
    expect(within(saturn).getByText("88.7929°")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Decimal" })).toHaveAttribute("aria-pressed", "true");
  });

  it("starts in decimal when the URL says so, and lists events", async () => {
    renderPage("/?fmt=dec");
    const table = await screen.findByRole("region", { name: /Planets/ });
    const saturn = within(table).getByText("saturn").closest("tr") as HTMLElement;
    expect(within(saturn).getByText("+7.4071°")).toBeInTheDocument();
    const list = await screen.findByRole("region", { name: /Upcoming events/ });
    expect(within(list).getByText("New moon")).toBeInTheDocument();
    expect(within(list).getByText("Moon–Jupiter conjunction (1.38°)")).toBeInTheDocument();
    expect(within(list).getByText("Wed 9 Dec, 06:21")).toBeInTheDocument();
  });
});
