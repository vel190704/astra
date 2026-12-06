import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { NAV_ITEMS } from "./nav";
import { makeQueryClient } from "./queryClient";
import { routes } from "./routes";

// Pages that fetch data stay in their loading state: this test is about navigation.
beforeEach(() => vi.stubGlobal("fetch", () => new Promise<Response>(() => {})));
afterEach(() => vi.unstubAllGlobals());

function renderAt(path: string) {
  render(
    <QueryClientProvider client={makeQueryClient()}>
      <RouterProvider router={createMemoryRouter(routes, { initialEntries: [path] })} />
    </QueryClientProvider>,
  );
}

describe("Layout", () => {
  it("shows all seven sidebar entries in order", () => {
    renderAt("/");
    const nav = screen.getByRole("navigation", { name: "Main" });
    const labels = Array.from(nav.querySelectorAll("a")).map((a) => a.textContent);
    expect(labels).toEqual([
      "Dashboard",
      "Sky Explorer",
      "Observation Journal",
      "Image Observatory",
      "Stellar Lab",
      "Research Data Hub",
      "Settings",
    ]);
  });

  it.each(NAV_ITEMS.filter((i) => i.path !== "/settings"))(
    "renders the $label placeholder at $path",
    ({ path, label }) => {
      renderAt(path);
      expect(screen.getByRole("heading", { level: 1, name: label })).toBeInTheDocument();
      expect(screen.getByRole("link", { name: label })).toHaveAttribute("aria-current", "page");
    },
  );
});
