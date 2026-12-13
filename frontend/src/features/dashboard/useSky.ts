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

export interface EquipmentChoice {
  telescopeId: string;
  eyepieceId: string;
}

/** How tonight's targets are scored, kept in the URL: ?aperture=50, or
 * ?telescope=…&eyepiece=… for one of my visual setups. Default naked eye. */
export function useScoring(): {
  aperture: number;
  equipment: EquipmentChoice | null;
  setAperture: (mm: number) => void;
  setEquipment: (choice: EquipmentChoice) => void;
} {
  const [params, setParams] = useSearchParams();
  const raw = Number(params.get("aperture"));
  const aperture = Number.isFinite(raw) && raw >= 1 && raw <= 2000 ? raw : 7;
  const telescopeId = params.get("telescope");
  const eyepieceId = params.get("eyepiece");
  const equipment = telescopeId && eyepieceId ? { telescopeId, eyepieceId } : null;
  const update = (edit: (next: URLSearchParams) => void) =>
    setParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        for (const k of ["aperture", "telescope", "eyepiece"]) next.delete(k);
        edit(next);
        return next;
      },
      { replace: true },
    );
  return {
    aperture,
    equipment,
    setAperture: (mm) =>
      update((next) => {
        if (mm !== 7) next.set("aperture", String(mm));
      }),
    setEquipment: (c) =>
      update((next) => {
        next.set("telescope", c.telescopeId);
        next.set("eyepiece", c.eyepieceId);
      }),
  };
}

export function useTargetsTonight(
  locationId: string | undefined,
  apertureMm: number,
  equipment: EquipmentChoice | null = null,
) {
  return useQuery({
    queryKey: [
      "sky",
      "targets",
      locationId ?? "default",
      equipment ? `${equipment.telescopeId}/${equipment.eyepieceId}` : apertureMm,
    ],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/sky/targets/tonight", {
          params: {
            query: equipment
              ? {
                  location_id: locationId,
                  telescope_id: equipment.telescopeId,
                  eyepiece_id: equipment.eyepieceId,
                  limit: 15,
                }
              : { location_id: locationId, aperture_mm: apertureMm, limit: 15 },
          },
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
