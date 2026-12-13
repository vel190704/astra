/** Shared API fixtures for the journal component tests. */
import type { Location, ObservationRead, SessionDetail } from "../../api/client";

export const chennai: Location = {
  id: "loc", name: "Chennai", lat_deg: 13.0827, lon_deg: 80.2707, elevation_m: 6,
  tz: "Asia/Kolkata", bortle: null, nelm: 4.0, is_default: true,
  created_at: "2026-11-29T00:00:00Z", updated_at: "2026-11-29T00:00:00Z",
}; // prettier-ignore

export const planned: ObservationRead = {
  id: "obs1", session_id: "s1", night_date: "2026-12-06", location_name: "Chennai",
  target: { object_id: null, body: "jupiter", name: "Jupiter", obj_type: "planet" },
  status: "planned", kind: "visual", observed_at_utc: null, telescope_id: null, eyepiece_id: null,
  barlow_id: null, camera_id: null, filter_id: null, optics: null, description: "",
  conclusions: "", media: [], created_at: "2026-12-06T15:00:00Z",
}; // prettier-ignore

export const session: SessionDetail = {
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
