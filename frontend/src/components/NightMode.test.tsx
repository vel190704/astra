import { QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { Layout } from "../app/Layout";
import { makeQueryClient } from "../app/queryClient";

beforeEach(() => {
  localStorage.clear();
  vi.stubGlobal("fetch", () => new Promise<Response>(() => {}));
});
afterEach(() => vi.unstubAllGlobals());

function renderLayout() {
  render(
    <QueryClientProvider client={makeQueryClient()}>
      <RouterProvider router={createMemoryRouter([{ path: "/", element: <Layout /> }])} />
    </QueryClientProvider>,
  );
}

describe("night mode", () => {
  it("toggles the red overlay and remembers it", () => {
    renderLayout();
    expect(screen.queryByTestId("night-overlay")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /Night mode off/ }));
    expect(screen.getByTestId("night-overlay")).toBeInTheDocument();
    expect(localStorage.getItem("astra.nightMode")).toBe("1");
  });

  it("starts on when it was on before", () => {
    localStorage.setItem("astra.nightMode", "1");
    renderLayout();
    expect(screen.getByRole("button", { name: /Night mode on/ })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
  });
});
