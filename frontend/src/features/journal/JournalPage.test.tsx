import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Location, ObservationRead, SessionDetail } from "../../api/client";
import { makeQueryClient } from "../../app/queryClient";
import { routes } from "../../app/routes";

const chennai: Location = {
  id: "loc", name: "Chennai", lat_deg: 13.0827, lon_deg: 80.2707, elevation_m: 6,
  tz: "Asia/Kolkata", bortle: null, nelm: 4.0, is_default: true,
  created_at: "2026-11-29T00:00:00Z", updated_at: "2026-11-29T00:00:00Z",
}; // prettier-ignore

const planned: ObservationRead = {
  id: "obs1", session_id: "s1", night_date: "2026-12-06", location_name: "Chennai",
  target: { object_id: null, body: "jupiter", name: "Jupiter", obj_type: "planet" },
  status: "planned", kind: "visual", observed_at_utc: null, telescope_id: null, eyepiece_id: null,
  barlow_id: null, camera_id: null, filter_id: null, optics: null, description: "",
  conclusions: "", media: [], created_at: "2026-12-06T15:00:00Z",
}; // prettier-ignore

const session: SessionDetail = {
  id: "s1", location_id: "loc", location_name: "Chennai", night_date: "2026-12-06",
  status: "active", start_utc: "2026-12-06T16:00:00Z", end_utc: null,
  conditions: {
    seeing_antoniadi: { data_class: "measured", value: 3, method: "visual_estimate" },
    transparency: null, nelm: null, sqm_mag_arcsec2: null,
  },
  notes: "", planned_count: 1, logged_count: 0, observations: [planned],
  snapshot: {
    taken_at_utc: "2026-12-06T16:00:00Z", computed_at_utc: "2026-12-06T16:00:00Z",
    after_the_night: false, forecast_absent_reason: null,
    location: { lat_deg: 13.0827, lon_deg: 80.2707, elevation_m: 6 },
    ephemeris: "DE440s", frame: "topocentric", software: {},
    sun: { data_class: "derived", alt_deg: -48.2 },
    moon: { data_class: "derived", alt_deg: -20.5, illumination_geocentric_pct: 18.2,
      illumination_topocentric_pct: 18.0, phase_name: "waning crescent" },
    twilight: { data_class: "derived", sunset_utc: "2026-12-06T12:10:00Z",
      sunrise_utc: "2026-12-07T00:50:00Z",
      civil: { dusk_utc: null, dawn_utc: null }, nautical: { dusk_utc: null, dawn_utc: null },
      astronomical: { dusk_utc: null, dawn_utc: null },
      dark_window: [{ start_utc: "2026-12-06T13:20:00Z", end_utc: "2026-12-06T23:40:00Z" }] },
    forecast: { hours: [], summary: { data_class: "derived", available: false,
      reason: "offline mode (ASTRA_OFFLINE=1)", source: "open-meteo", model: "ECMWF IFS 0.25 deg",
      model_run_utc: null, attribution: "", retrieved_at: null, mean_cloud_dark_pct: null,
      hours_in_dark: 0 } },
  },
}; // prettier-ignore

let calls: { method: string; path: string; body: unknown }[];

beforeEach(() => {
  calls = [];
  vi.stubGlobal("fetch", async (req: Request) => {
    const path = new URL(req.url).pathname;
    const body: unknown = req.method === "GET" ? null : await req.json().catch(() => null);
    calls.push({ method: req.method, path, body });
    const json = (b: unknown, status = 200) =>
      new Response(JSON.stringify(b), { status, headers: { "Content-Type": "application/json" } });
    if (path === "/api/v1/locations") return json([chennai]);
    if (path === "/api/v1/sessions") return json(req.method === "GET" ? [session] : session, 201);
    if (path === "/api/v1/sessions/s1") return json(session);
    if (path === "/api/v1/sessions/s2") {
      const snap = session.snapshot ? { ...session.snapshot, after_the_night: true,
        computed_at_utc: "2026-12-08T05:00:00Z", forecast: null,
        forecast_absent_reason: "logged after the night; no forecast archived" } : null; // prettier-ignore
      return json({ ...session, id: "s2", status: "ended", snapshot: snap });
    }
    if (path === "/api/v1/sky/summary") return json({ data: { night_date: "2026-12-06" } });
    if (path === "/api/v1/observations") return json({ ...planned, id: "obs2" }, 201);
    if (path.startsWith("/api/v1/equipment/")) return json([]);
    return json({ title: "not mocked", status: 404 }, 404);
  });
});
afterEach(() => vi.unstubAllGlobals());

function renderAt(path: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] });
  render(
    <QueryClientProvider client={makeQueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

describe("JournalPage", () => {
  it("lists sessions and links tonight's", async () => {
    renderAt("/journal");
    expect(
      await screen.findByRole("link", { name: /Tonight’s session \(active\)/ }),
    ).toHaveAttribute("href", "/journal/sessions/s1");
    expect(screen.getByRole("link", { name: "Sun, 6 Dec 2026" })).toBeInTheDocument();
  });

  it("shows the start snapshot with data classes and saves conditions at once", async () => {
    renderAt("/journal/sessions/s1");
    const snap = await screen.findByRole("region", { name: "Snapshot at start" });
    expect(snap).toHaveTextContent("Sun -48.2°");
    expect(snap).toHaveTextContent("Moon -20.5°, 18% lit (waning crescent)");
    expect(snap).toHaveTextContent("No forecast: offline mode (ASTRA_OFFLINE=1)");
    expect(within(snap).getAllByLabelText("data class: derived")).toHaveLength(4);

    const conditions = screen.getByRole("region", { name: "Conditions" });
    // Every measurement carries the M badge; a recorded one shows its method beside it.
    expect(within(conditions).getAllByLabelText("data class: measured")).toHaveLength(4);
    expect(
      within(conditions).getByRole("combobox", { name: "Seeing (Antoniadi) method" }),
    ).toHaveValue("visual_estimate");
    expect(within(conditions).getAllByText("not recorded")).toHaveLength(3);
    const seeing = within(conditions).getByRole("group", { name: "Seeing (Antoniadi)" });
    // Night mode: the selection is not shown by colour alone.
    const iii = within(seeing).getByRole("button", { name: "✓ III" });
    expect(iii).toHaveAttribute("aria-pressed", "true");
    await userEvent.click(within(seeing).getByRole("button", { name: "II" }));
    await waitFor(
      () =>
      expect(calls).toContainEqual({
        method: "PATCH", path: "/api/v1/sessions/s1", body: { seeing_antoniadi: 2 },
      }), // prettier-ignore
    );
    await userEvent.selectOptions(
      within(conditions).getByRole("combobox", { name: "Seeing (Antoniadi) method" }),
      "instrument",
    );
    await waitFor(
      () =>
      expect(calls).toContainEqual({
        method: "PATCH", path: "/api/v1/sessions/s1",
        body: { seeing_antoniadi_method: "instrument" },
      }), // prettier-ignore
    );
  });

  it("shows a snapshot computed after the night, without a forecast", async () => {
    renderAt("/journal/sessions/s2");
    const snap = await screen.findByRole("region", { name: "Snapshot at start" });
    expect(snap).toHaveTextContent("Computed afterwards (Tue 8 Dec, 10:30)");
    expect(snap).toHaveTextContent("No forecast: logged after the night; no forecast archived");
    expect(snap).toHaveTextContent("Sun -48.2°");
  });

  it("logs an observation with notes and conclusions kept apart", async () => {
    renderAt("/journal/sessions/s1");
    await userEvent.click(await screen.findByRole("button", { name: "Log an observation" }));
    const form = screen.getByRole("form", { name: "Log observation" });
    await userEvent.click(within(form).getByRole("button", { name: "Saturn" }));
    await userEvent.type(
      within(form).getByRole("textbox", { name: "What I saw (personal visual notes)" }),
      "Rings wide open, Cassini division at moments.",
    );
    await userEvent.type(within(form).getByRole("textbox", { name: "Conclusions" }), "Seeing II.");
    await userEvent.click(within(form).getByRole("button", { name: "Save as logged" }));
    await waitFor(
      () =>
      expect(calls.find((c) => c.method === "POST" && c.path === "/api/v1/observations")?.body)
        .toMatchObject({
          session_id: "s1", body: "saturn", status: "logged", kind: "visual",
          observed_at_utc: null, description: "Rings wide open, Cassini division at moments.",
          conclusions: "Seeing II.",
        }), // prettier-ignore
    );
  });

  it("logs a planned observation in place; touch targets are at least 48 px", async () => {
    renderAt("/journal/sessions/s1");
    const card = await screen.findByRole("article", { name: "Jupiter" });
    expect(card).toHaveTextContent("Planned");
    await userEvent.click(within(card).getByRole("button", { name: "Log it" }));
    const form = screen.getByRole("form", { name: "Log observation" });
    expect(form).toHaveTextContent("Log Jupiter");
    const view = screen.getByRole("region", { name: "Session" });
    for (const b of within(view).getAllByRole("button")) {
      expect(b.className).toMatch(/min-h-12/);
    }
  });
});
