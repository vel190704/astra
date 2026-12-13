import { useQuery } from "@tanstack/react-query";
import { useSearchParams } from "react-router";
import { api, unwrap } from "../../api/client";
import type { AngleFormat } from "./format";

/** Active location id from the URL (?loc=), or undefined for the default location. */
export function useLocationParam(): string | undefined {
  const [params] = useSearchParams();
  return params.get("loc") ?? undefined;
}

/** Sexagesimal/decimal display, kept in the URL (?fmt=dec) so views are bookmarkable. */
export function useAngleFormat(): [AngleFormat, (f: AngleFormat) => void] {
  const [params, setParams] = useSearchParams();
  const fmt: AngleFormat = params.get("fmt") === "dec" ? "dec" : "sex";
  const set = (f: AngleFormat) =>
    setParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        if (f === "sex") next.delete("fmt");
        else next.set("fmt", f);
        return next;
      },
      { replace: true },
    );
  return [fmt, set];
}

export function useSkySummary(locationId: string | undefined) {
  return useQuery({
    queryKey: ["sky", "summary", locationId ?? "default"],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/sky/summary", {
          params: { query: { location_id: locationId } },
        }),
      ),
    staleTime: 10 * 60_000,
  });
}

/** Planet positions "now"; refetched every minute. */
export function useSkyPlanets(locationId: string | undefined) {
  return useQuery({
    queryKey: ["sky", "planets", locationId ?? "default"],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/sky/planets", {
          params: { query: { location_id: locationId } },
        }),
      ),
    refetchInterval: 60_000,
  });
}

export function useSkyEvents(locationId: string | undefined) {
  return useQuery({
    queryKey: ["sky", "events", locationId ?? "default"],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/sky/events", {
          params: { query: { location_id: locationId } },
        }),
      ),
    staleTime: 60 * 60_000,
  });
}

export const APERTURE_PRESETS = [
  { mm: 7, label: "Naked eye (7 mm)" },
  { mm: 50, label: "Binoculars (50 mm)" },
] as const;

/** Aperture for tonight's targets, kept in the URL (?aperture=50); default naked eye. */
export function useAperture(): [number, (mm: number) => void] {
  const [params, setParams] = useSearchParams();
  const raw = Number(params.get("aperture"));
  const mm = Number.isFinite(raw) && raw >= 1 && raw <= 2000 ? raw : 7;
  const set = (value: number) =>
    setParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        if (value === 7) next.delete("aperture");
        else next.set("aperture", String(value));
        return next;
      },
      { replace: true },
    );
  return [mm, set];
}

export function useTargetsTonight(locationId: string | undefined, apertureMm: number) {
  return useQuery({
    queryKey: ["sky", "targets", locationId ?? "default", apertureMm],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/sky/targets/tonight", {
          params: { query: { location_id: locationId, aperture_mm: apertureMm, limit: 15 } },
        }),
      ),
    staleTime: 10 * 60_000,
  });
}

export function useSkyWeather(locationId: string | undefined) {
  return useQuery({
    queryKey: ["sky", "weather", locationId ?? "default"],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/sky/weather", { params: { query: { location_id: locationId } } }),
      ),
    staleTime: 30 * 60_000,
  });
}
