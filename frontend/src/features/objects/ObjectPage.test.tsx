import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Location, ObjectDetail, ObjectVisibilityResponse } from "../../api/client";
import { makeQueryClient } from "../../app/queryClient";
import { ObjectPage } from "./ObjectPage";

const ID = "aaaaaaaa-0000-0000-0000-000000000001";
const LOC = "11111111-1111-1111-1111-111111111111";
const src = (key: string, licence: string, attribution: string) => ({
  key, title: key, url: "https://example.org", licence, licence_url: "https://example.org/l",
  attribution, version: "1",
}); // prettier-ignore
const detail: ObjectDetail = {
  data_class: "catalogue",
  id: ID,
  primary_name: "Betelgeuse",
  object_type: "star",
  source_type: null,
  ra_deg: 88.79287,
  dec_deg: 7.407036,
  frame: "ICRS",
  epoch: "J1991.25",
  pm_ra_mas_yr: 27.33,
  pm_dec_mas_yr: 10.86,
  parallax_mas: 7.63,
  vmag: 0.45,
  bmag: null,
  b_v: 1.5,
  sp_type: "M2Ib",
  size_major_arcmin: null,
  size_minor_arcmin: null,
  position_angle_deg: null,
  surface_brightness: null,
  constellation: "Ori",
  hip: 27989,
  aliases: [
    { alias: "Betelgeuse", kind: "proper_name", source_key: "iau_csn" },
    { alias: "α Ori", kind: "bayer", source_key: "iau_csn" },
    { alias: "HIP 27989", kind: "hip", source_key: "hipparcos" },
  ],
  source: src("hipparcos", "CC-BY-NC-3.0-IGO", "ESA (1997), The Hipparcos and Tycho Catalogues"),
  alias_sources: [src("iau_csn", "CC-BY (version not stated)", "IAU WGSN")],
  position_now: {
    data_class: "derived",
    ra_deg: 88.79295,
    dec_deg: 7.40714,
    frame: "ICRS",
    epoch: "J2026.93",
    method: "rectilinear proper motion, zero radial velocity",
  },
};
const pts = (alts: number[]) =>
  alts.map((a, i) => ({
    utc: new Date(Date.UTC(2026, 11, 6, 7) + i * 300_000).toISOString(),
    alt_deg: a,
  }));
const visibility: ObjectVisibilityResponse = {
  data: {
    object_id: ID,
    primary_name: "Betelgeuse",
    night_date: "2026-12-06",
    window_start_utc: "2026-12-06T06:38:55Z",
    window_end_utc: "2026-12-07T06:38:55Z",
    altitude_curve: pts([-30, -10, 20, 60, 84, 50]),
    sun_altitude_curve: pts([20, -5, -15, -25, -30, -10]),
    up_at_sunset: false,
    rose_utc: null,
    rise_utc: "2026-12-06T13:00:00Z",
    transit_utc: "2026-12-06T19:30:00Z",
    set_utc: "2026-12-07T01:50:00Z",
    transit_alt_deg: 84.3,
    always_up: false,
    never_up: false,
    max_alt_dark_deg: 84.3,
    up_after_dark: true,
  },
  meta: {
    data_class: "derived",
    computed_at: "2026-12-06T12:00:00Z",
    location: { id: LOC, name: "Chennai", lat_deg: 13.0827, lon_deg: 80.2707, elevation_m: 6 },
    ephemeris: "DE440s",
    frame: "topocentric",
    refraction: "standard(10C,1010mbar)",
    ut1_source: "iers-predicted",
    iers_data_date: "2026-11-12",
    iers_predicted_until: "2027-11-19",
    software: {},
  },
};
const chennai = { id: LOC, name: "Chennai", tz: "Asia/Kolkata", nelm: null } as Location;

beforeEach(() =>
  vi.stubGlobal("fetch", (req: Request) => {
    const path = new URL(req.url).pathname;
    const body = path.endsWith("/visibility")
      ? visibility
      : path === "/api/v1/locations"
        ? [chennai]
        : detail;
    return Promise.resolve(
      new Response(JSON.stringify(body), { headers: { "Content-Type": "application/json" } }),
    );
  }),
);
afterEach(() => vi.unstubAllGlobals());

function renderPage(search = "") {
  const router = createMemoryRouter([{ path: "/objects/:id", element: <ObjectPage /> }], {
    initialEntries: [`/objects/${ID}${search}`],
  });
  render(
    <QueryClientProvider client={makeQueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

describe("ObjectPage", () => {
  it("shows catalogue and derived positions with their badges", async () => {
    renderPage();
    expect(await screen.findByRole("heading", { name: "Betelgeuse" })).toBeInTheDocument();
    const props = screen.getByRole("region", { name: "Properties" });
    const asPublished = within(props).getByText("RA (ICRS J1991.25)").closest("tr") as HTMLElement;
    expect(asPublished).toHaveTextContent("05h 55m 10.3s");
    expect(within(asPublished).getByLabelText("data class: catalogue")).toBeInTheDocument();
    const now = within(props).getByText("RA (ICRS J2026.93)").closest("tr") as HTMLElement;
    expect(within(now).getByLabelText("data class: derived")).toBeInTheDocument();
    expect(props).toHaveTextContent("27.33, 10.86 mas/yr");
  });

  it("lists names and the sources with their licences", async () => {
    renderPage();
    const names = await screen.findByRole("region", { name: "Names and designations" });
    expect(within(names).getByText("α Ori")).toHaveAttribute("title", "bayer · iau_csn");
    expect(within(names).getByRole("link", { name: "CC-BY-NC-3.0-IGO" })).toBeInTheDocument();
    expect(within(names).getByText(/IAU WGSN/)).toBeInTheDocument();
  });

  it("shows the night's visibility in the location's zone", async () => {
    renderPage();
    const card = await screen.findByRole("region", { name: /Visibility · night of 2026-12-06/ });
    expect(within(card).getByRole("img", { name: "altitude over the night" })).toBeInTheDocument();
    expect(card).toHaveTextContent("18:30"); // rise 13:00 UTC in IST
    // Transit 19:30 UTC = 01:00 IST on the 7th: date chip, then the transit altitude.
    expect(card).toHaveTextContent("01:00Mon 7 Dec (84°)");
    expect(card).toHaveTextContent("up after dark");
    expect(card).toHaveTextContent("Geometry only");
  });

  it("formats decimal when the URL asks", async () => {
    renderPage("?fmt=dec");
    const props = await screen.findByRole("region", { name: "Properties" });
    expect(props).toHaveTextContent("88.7929°");
  });
});
