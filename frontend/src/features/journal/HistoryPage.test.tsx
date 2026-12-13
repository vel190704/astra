import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ObservationRead, SessionDetail } from "../../api/client";
import { makeQueryClient } from "../../app/queryClient";
import { routes } from "../../app/routes";
import { chennai, planned, session } from "./journal.fixtures";

const saturn: ObservationRead = {
  ...planned, id: "obs3", session_id: "s3", night_date: "2026-11-20", status: "logged",
  target: { object_id: null, body: "saturn", name: "Saturn", obj_type: "planet" },
  observed_at_utc: "2026-11-20T15:00:00Z", description: "Rings, Titan.", conclusions: "Steady.",
}; // prettier-ignore
const jupiter: ObservationRead = {
  ...planned, status: "logged", observed_at_utc: "2026-12-06T16:30:00Z",
  description: "Two belts, GRS transiting.", conclusions: "Seeing III held.",
}; // prettier-ignore
const s3: SessionDetail = {
  ...session, id: "s3", night_date: "2026-11-20", status: "ended", snapshot: null,
  conditions: { seeing_antoniadi: null, transparency: null,
    nelm: { data_class: "measured", value: 4.4, method: "visual_estimate" },
    sqm_mag_arcsec2: { data_class: "measured", value: 18.5, method: "sqm_meter" } },
}; // prettier-ignore

let urls: URL[];

beforeEach(() => {
  urls = [];
  vi.stubGlobal("fetch", async (req: Request) => {
    const url = new URL(req.url);
    urls.push(url);
    const json = (b: unknown) =>
      new Response(JSON.stringify(b), { headers: { "Content-Type": "application/json" } });
    const path = url.pathname;
    if (path === "/api/v1/locations") return json([chennai]);
    if (path === "/api/v1/observations") return json([jupiter, saturn]);
    if (path === "/api/v1/observations/object-types") return json(["galaxy", "planet"]);
    if (path === "/api/v1/observations/obs1") return json(jupiter);
    if (path === "/api/v1/observations/obs3") return json(saturn);
    if (path === "/api/v1/sessions/s1") return json(session);
    if (path === "/api/v1/sessions/s3") return json(s3);
    if (path === "/api/v1/equipment/telescopes") return json([{ id: "t1", name: "Dob 8in" }]);
    if (path.startsWith("/api/v1/equipment/")) return json([]);
    return new Response(JSON.stringify({ title: "not mocked", status: 404 }), { status: 404 });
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
  return router;
}

describe("HistoryPage", () => {
  it("filters through the URL and exports with the same filters", async () => {
    const router = renderAt("/journal/history?object_type=planet");
    expect(await screen.findByRole("cell", { name: "Saturn" })).toBeInTheDocument();
    expect(urls.find((u) => u.pathname === "/api/v1/observations")?.search).toBe(
      "?object_type=planet",
    );
    expect(screen.getByRole("link", { name: "Export CSV" })).toHaveAttribute(
      "href", "/api/v1/observations/export?object_type=planet&format=csv",
    ); // prettier-ignore

    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Telescope" }), "t1");
    expect(router.state.location.search).toBe("?object_type=planet&telescope_id=t1");
    await waitFor(() =>
      expect(urls.map((u) => u.search)).toContain("?object_type=planet&telescope_id=t1"),
    );
    expect(screen.getByRole("link", { name: "Export PDF" })).toHaveAttribute(
      "href", "/api/v1/observations/export?object_type=planet&telescope_id=t1&format=pdf",
    ); // prettier-ignore
  });

  it("compares two picked observations side by side", async () => {
    const router = renderAt("/journal/history");
    await userEvent.click(await screen.findByRole("checkbox", { name: /Compare Jupiter/ }));
    expect(screen.getByText("Select two rows to compare (1/2)")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("checkbox", { name: /Compare Saturn/ }));
    await userEvent.click(screen.getByRole("link", { name: "Compare the two selected" }));
    expect(router.state.location.search).toBe("?a=obs1&b=obs3");

    const a = await screen.findByRole("article", { name: "Observation A" });
    const b = await screen.findByRole("article", { name: "Observation B" });
    expect(within(a).getByRole("region", { name: "What I saw" })).toHaveTextContent(
      "Two belts, GRS transiting.",
    );
    expect(within(a).getByRole("region", { name: "Conclusions" })).toHaveTextContent(
      "Seeing III held.",
    );
    expect(within(b).getByRole("region", { name: "What I saw" })).toHaveTextContent(
      "Rings, Titan.",
    );
    // Conditions carry the M badge and the method; the snapshot its D badges.
    const ca = within(a).getByRole("region", { name: "Conditions (session)" });
    expect(ca).toHaveTextContent(
      "Seeing (Antoniadi): III (Moderate: larger air tremors) · visual estimate",
    );
    expect(within(ca).getAllByLabelText("data class: measured")).toHaveLength(4);
    const cb = within(b).getByRole("region", { name: "Conditions (session)" });
    expect(cb).toHaveTextContent("NELM: 4.4 · visual estimate");
    expect(cb).toHaveTextContent("SQM: 18.50 mag/arcsec² · SQM meter");
    expect(within(a).getByRole("region", { name: "Snapshot at start" })).toHaveTextContent(
      "Sun -48.2°",
    );
    expect(b).toHaveTextContent("No snapshot: the session was not started.");
  });

  it("asks for two observations when the compare link is incomplete", async () => {
    renderAt("/journal/compare?a=obs1");
    expect(await screen.findByRole("alert")).toHaveTextContent("Pick two observations");
  });
});
