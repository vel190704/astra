import { QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { SkyMapResponse } from "../../api/client";
import { makeQueryClient } from "../../app/queryClient";
import { SkyExplorerPage } from "./SkyExplorerPage";
import { gridBase, isoMinute } from "./timeSteps";

const body: SkyMapResponse = {
  data: {
    at_utc: "2026-12-06T18:00:00Z",
    mag_limit: 6,
    stars: { hip: [27989], alt_deg: [60], az_deg: [100], mag: [0.45], bv: [1.5], names: { "27989": "Betelgeuse" } },
    planets: [{ name: "jupiter", alt_deg: 30, az_deg: 80, mag: -2.3 }],
    sun: { name: "sun", alt_deg: -60, az_deg: 0, mag: null },
    moon: { alt_deg: -20, az_deg: 90, illumination_pct: 5, angular_diameter_deg: 0.52, limb_alt_deg: -21, limb_az_deg: 90 },
    dsos: { id: ["x"], name: ["M42"], type: ["cluster_nebula"], mag: [4], size_arcmin: [90], alt_deg: [55], az_deg: [110] },
    constellation_lines: [{ id: "Ori", polylines: [[100, 50, 105, 55]] }],
    constellation_borders: [],
    constellation_labels: [{ id: "Ori", name: "Orion", alt_deg: 52, az_deg: 102 }],
    milky_way: [],
  },
  meta: {
    data_class: "derived",
    computed_at: "2026-12-06T18:00:01Z",
    location: { id: "loc", name: "Chennai", lat_deg: 13.08, lon_deg: 80.27, elevation_m: 6 },
    ephemeris: "DE440s",
    frame: "topocentric",
    refraction: "standard(10C,1010mbar)",
    ut1_source: "iers-predicted",
    iers_data_date: "2026-11-12",
    iers_predicted_until: "2027-11-19",
    software: {},
  },
}; // prettier-ignore

let requested: string[];
beforeEach(() => {
  requested = [];
  vi.stubGlobal("fetch", (req: Request) => {
    const url = new URL(req.url);
    if (url.pathname === "/api/v1/sky/map") requested.push(url.searchParams.get("at") ?? "");
    const json = url.pathname === "/api/v1/locations" ? [] : body;
    return Promise.resolve(
      new Response(JSON.stringify(json), { headers: { "Content-Type": "application/json" } }),
    );
  });
});
afterEach(() => vi.unstubAllGlobals());

function renderPage() {
  const router = createMemoryRouter([{ path: "/sky", element: <SkyExplorerPage /> }], {
    initialEntries: ["/sky"],
  });
  render(
    <QueryClientProvider client={makeQueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

const shifted = (minutes: number) =>
  isoMinute(new Date(gridBase(new Date()).getTime() + minutes * 60_000));

describe("SkyExplorerPage", () => {
  it("loads the current 10-minute step and prefetches its neighbours", async () => {
    renderPage();
    expect(await screen.findByRole("img", { name: "Sky map" })).toBeInTheDocument();
    expect(requested[0]).toBe(shifted(0));
    await waitFor(() =>
      expect(requested).toEqual(expect.arrayContaining([shifted(-10), shifted(10)])),
    );
    expect(screen.getByText(/Geometry only/)).toBeInTheDocument();
    expect(
      screen.getByText("Click a star, planet, the Moon or a deep-sky object."),
    ).toBeInTheDocument();
  });

  it("requests the slider's instant after it settles", async () => {
    renderPage();
    await screen.findByRole("img", { name: "Sky map" });
    fireEvent.change(screen.getByRole("slider", { name: "Time offset" }), {
      target: { value: "6" },
    });
    expect(screen.getByText(/\(\+1 h\)/)).toBeInTheDocument();
    await waitFor(() => expect(requested).toContain(shifted(60)), { timeout: 2000 });
  });

  it("has layer toggles and a magnitude limit", async () => {
    renderPage();
    await screen.findByRole("img", { name: "Sky map" });
    const lines = screen.getByRole("checkbox", { name: "Constellation lines" });
    expect(lines).toBeChecked();
    fireEvent.click(lines);
    expect(lines).not.toBeChecked();
    expect(screen.getByRole("combobox", { name: /Faintest stars/ })).toHaveValue("6");
  });
});
