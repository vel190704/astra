import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Location } from "../../api/client";
import { makeQueryClient } from "../../app/queryClient";
import { NelmSuggestions } from "./NelmSuggestions";

const loc = (id: string, name: string): Location => ({
  id, name, lat_deg: 13, lon_deg: 80, elevation_m: 6, tz: "Asia/Kolkata", bortle: null,
  nelm: 4.0, is_default: id === "a", created_at: "", updated_at: "",
}); // prettier-ignore

let patches: { path: string; body: unknown }[];
beforeEach(() => {
  patches = [];
  vi.stubGlobal("fetch", async (req: Request) => {
    const url = new URL(req.url);
    if (req.method === "PATCH") patches.push({ path: url.pathname, body: await req.json() });
    const id = url.searchParams.get("location_id");
    const body =
      req.method === "PATCH"
        ? loc("a", "Chennai")
        : { data_class: "derived", location_id: id, current_nelm: 4.0, min_sessions: 3,
            sessions_with_nelm: id === "a" ? 5 : 2, median_nelm: id === "a" ? 4.43 : 5.0,
            suggest: id === "a" }; // prettier-ignore
    return new Response(JSON.stringify(body), { headers: { "Content-Type": "application/json" } });
  });
});
afterEach(() => vi.unstubAllGlobals());

describe("NelmSuggestions", () => {
  it("suggests the median only where 3+ sessions have a NELM, and applies on request", async () => {
    render(
      <QueryClientProvider client={makeQueryClient()}>
        <NelmSuggestions locations={[loc("a", "Chennai"), loc("b", "Pune")]} />
      </QueryClientProvider>,
    );
    const s = await screen.findByRole("status", { name: "NELM suggestion for Chennai" });
    expect(s).toHaveTextContent("suggested NELM 4.4 (median of 5 sessions; now 4.0)");
    expect(screen.queryByRole("status", { name: /Pune/ })).toBeNull();
    expect(patches).toEqual([]); // never applied automatically
    await userEvent.click(screen.getByRole("button", { name: "Apply 4.4" }));
    await waitFor(() =>
      expect(patches).toEqual([{ path: "/api/v1/locations/a", body: { nelm: 4.4 } }]),
    );
  });
});
