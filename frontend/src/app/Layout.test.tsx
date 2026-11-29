import { render, screen } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router";
import { describe, expect, it } from "vitest";
import { NAV_ITEMS } from "./nav";
import { routes } from "./routes";

function renderAt(path: string) {
  render(<RouterProvider router={createMemoryRouter(routes, { initialEntries: [path] })} />);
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
