import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { makeQueryClient } from "../../app/queryClient";
import { EquipmentSection } from "./EquipmentSection";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

const scope = { id: "t1", name: "150/1200", kind: "reflector", aperture_mm: 150, focal_length_mm: 1200, mount: null, notes: null }; // prettier-ignore
const setups = {
  visual: [
    { telescope_id: "t1", eyepiece_id: "e1", barlow_id: null, label: "150/1200 + 4 mm",
      magnification: 300, true_fov_deg: 0.1733, exit_pupil_mm: 0.5, focal_ratio: 8,
      max_useful_magnification: 300, warnings: [] },
    { telescope_id: "t1", eyepiece_id: "e1", barlow_id: "b1", label: "150/1200 + 4 mm + 2×",
      magnification: 600, true_fov_deg: 0.0867, exit_pupil_mm: 0.25, focal_ratio: 16,
      max_useful_magnification: 300, warnings: ["above 2×D (300×)", "exit pupil under 0.5 mm"] },
  ],
  imaging: [
    { telescope_id: "t1", camera_id: "c1", label: "150/1200 + ASI", image_scale_arcsec_per_px: 0.7756,
      fov_width_deg: 1.3459, fov_height_deg: 0.9 },
  ],
}; // prettier-ignore

let posts: { path: string; body: unknown }[];
beforeEach(() => {
  posts = [];
  vi.stubGlobal("fetch", async (req: Request) => {
    const path = new URL(req.url).pathname;
    if (req.method === "POST") {
      const body: unknown = await req.json();
      posts.push({ path, body });
      return json({ ...(body as object), id: "new" }, 201);
    }
    if (path.endsWith("/setups")) return json(setups);
    if (path.endsWith("/telescopes")) return json([scope]);
    return json([]);
  });
});
afterEach(() => vi.unstubAllGlobals());

function renderSection() {
  render(
    <QueryClientProvider client={makeQueryClient()}>
      <EquipmentSection />
    </QueryClientProvider>,
  );
}

describe("EquipmentSection", () => {
  it("lists telescopes and shows computed optics with warnings", async () => {
    renderSection();
    const scopes = screen.getByRole("region", { name: "Telescopes" });
    expect(await within(scopes).findByText("150/1200")).toBeInTheDocument();
    const optics = await screen.findByRole("region", { name: "Computed optics" });
    const barlowRow = within(optics).getByText("150/1200 + 4 mm + 2×").closest("tr");
    expect(barlowRow).toHaveTextContent("600×");
    expect(barlowRow).toHaveTextContent("above 2×D (300×); exit pupil under 0.5 mm");
    expect(within(optics).getByText("0.78″/px")).toBeInTheDocument();
  });

  it("validates, then POSTs typed numbers", async () => {
    renderSection();
    const user = userEvent.setup();
    const form = screen.getByRole("form", { name: "Add eyepieces" });
    const box = (label: string) =>
      within(form).getByRole("textbox", { name: (n) => n.startsWith(label) });
    await user.click(within(form).getByRole("button", { name: "Add" }));
    expect(within(form).getAllByText("required")).toHaveLength(3);
    expect(posts).toHaveLength(0);
    await user.type(box("Name"), "Plössl 25");
    await user.type(box("Focal length (mm)"), "25");
    await user.type(box("Apparent field (°)"), "52");
    await user.click(within(form).getByRole("button", { name: "Add" }));
    await waitFor(() =>
      expect(posts).toEqual([
        {
          path: "/api/v1/equipment/eyepieces",
          body: { name: "Plössl 25", focal_length_mm: 25, afov_deg: 52 },
        },
      ]),
    );
  });
});
