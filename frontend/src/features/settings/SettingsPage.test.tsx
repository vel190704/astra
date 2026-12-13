import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Location } from "../../api/client";
import { makeQueryClient } from "../../app/queryClient";
import { SettingsPage } from "./SettingsPage";

const chennai: Location = {
  id: "11111111-1111-1111-1111-111111111111",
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
const pune: Location = { ...chennai, id: "2222", name: "Pune", is_default: false };

const json = (body: unknown, status = 200, type = "application/json") =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": type } });

let fetchMock: ReturnType<typeof vi.fn<(req: Request) => Promise<Response>>>;

beforeEach(() => {
  fetchMock = vi.fn<(req: Request) => Promise<Response>>();
  // Equipment has its own tests; here it is empty so only location requests reach the mock.
  vi.stubGlobal("fetch", (req: Request) =>
    new URL(req.url).pathname.includes("/equipment/")
      ? Promise.resolve(
          json(new URL(req.url).pathname.endsWith("/setups") ? { visual: [], imaging: [] } : []),
        )
      : fetchMock(req),
  );
});
afterEach(() => vi.unstubAllGlobals());

function rowOf(el: HTMLElement): HTMLElement {
  const row = el.closest("tr");
  if (!row) throw new Error("not inside a table row");
  return row;
}

function renderPage() {
  const client = makeQueryClient();
  client.setDefaultOptions({ queries: { retry: false } });
  render(
    <QueryClientProvider client={client}>
      <SettingsPage />
    </QueryClientProvider>,
  );
}

describe("SettingsPage", () => {
  it("lists locations with the default badge and no delete for the default", async () => {
    fetchMock.mockResolvedValue(json([chennai, pune]));
    renderPage();
    const row = rowOf(await screen.findByText("Chennai"));
    expect(within(row).getByText("default")).toBeInTheDocument();
    expect(within(row).getByText("13.0827° N")).toBeInTheDocument();
    expect(within(row).getByText("80.2707° E")).toBeInTheDocument();
    expect(within(row).getByRole("button", { name: "Delete" })).toBeDisabled();
    expect(within(row).queryByRole("button", { name: "Set default" })).toBeNull();
  });

  it("creates a location with a POST of typed numbers", async () => {
    fetchMock.mockImplementation(async (req) =>
      req.method === "POST" ? json({ ...pune, id: "3333" }, 201) : json([chennai]),
    );
    renderPage();
    await screen.findByText("Chennai");
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Add location" }));
    const form = screen.getByRole("form", { name: "Location" });
    await user.type(within(form).getByRole("textbox", { name: /^Name/ }), "Pune");
    await user.type(within(form).getByRole("textbox", { name: /^Latitude/ }), "18.52");
    await user.type(within(form).getByRole("textbox", { name: /^Longitude/ }), "73.86");
    await user.click(within(form).getByRole("button", { name: "Create" }));

    await waitFor(() => expect(fetchMock.mock.calls.some(([r]) => r.method === "POST")).toBe(true));
    const post = fetchMock.mock.calls.find(([r]) => r.method === "POST")?.[0];
    if (!post) throw new Error("no POST sent");
    expect(new URL(post.url).pathname).toBe("/api/v1/locations");
    expect(await post.json()).toMatchObject({ name: "Pune", lat_deg: 18.52, lon_deg: 73.86 });
  });

  it("shows the problem detail when the API refuses", async () => {
    fetchMock.mockImplementation(async (req) =>
      req.method === "PATCH"
        ? json(
            { type: "/problems/conflict", title: "Conflict", status: 409, detail: "Nope." },
            409,
            "application/problem+json",
          )
        : json([chennai, pune]),
    );
    renderPage();
    const row = rowOf(await screen.findByText("Pune"));
    await userEvent.click(within(row).getByRole("button", { name: "Set default" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Nope.");
  });
});
