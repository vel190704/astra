import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { SearchHit } from "../api/client";
import { makeQueryClient } from "../app/queryClient";
import { SearchBox } from "./SearchBox";

const betelgeuse: SearchHit = {
  id: "aaaaaaaa-0000-0000-0000-000000000001",
  primary_name: "Betelgeuse",
  object_type: "star",
  constellation: "Ori",
  vmag: 0.45,
  matched_alias: "α Ori",
  score: 1,
};
const bellatrix: SearchHit = {
  ...betelgeuse,
  id: "aaaaaaaa-0000-0000-0000-000000000002",
  primary_name: "Bellatrix",
  matched_alias: "γ Ori",
  score: 0.5,
};

let queries: string[];
beforeEach(() => {
  queries = [];
  vi.stubGlobal("fetch", (req: Request) => {
    queries.push(new URL(req.url).searchParams.get("q") ?? "");
    return Promise.resolve(
      new Response(JSON.stringify([betelgeuse, bellatrix]), {
        headers: { "Content-Type": "application/json" },
      }),
    );
  });
});
afterEach(() => vi.unstubAllGlobals());

function renderBox() {
  const router = createMemoryRouter(
    [
      { path: "/", element: <SearchBox /> },
      { path: "/objects/:id", element: <p>object page</p> },
    ],
    { initialEntries: ["/"] },
  );
  render(
    <QueryClientProvider client={makeQueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return router;
}

describe("SearchBox", () => {
  it("searches after typing and shows the matched alias", async () => {
    renderBox();
    await userEvent.type(screen.getByRole("combobox", { name: "Search objects" }), "alpha Ori");
    expect(await screen.findByText("Betelgeuse")).toBeInTheDocument();
    expect(screen.getByText("(α Ori)")).toBeInTheDocument();
    expect(screen.getAllByText(/star · Ori · V 0.5/).length).toBe(2);
    expect(queries.at(-1)).toBe("alpha Ori"); // debounced: the settled text is sent
  });

  it("Enter opens the highlighted result; arrows move the highlight", async () => {
    const router = renderBox();
    const box = screen.getByRole("combobox", { name: "Search objects" });
    await userEvent.type(box, "ori");
    await screen.findByText("Bellatrix");
    await userEvent.keyboard("{ArrowDown}{Enter}");
    expect(router.state.location.pathname).toBe(`/objects/${bellatrix.id}`);
  });
});
