import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { api, unwrap } from "../../api/client";
import { useDebounced } from "../objects/useObjects";
import { isoMinute, MAX_STEPS, stepInstant } from "./timeSteps";

export interface MapParams {
  locationId: string | undefined;
  base: Date;
  step: number;
  magLimit: number;
}

function queryFor(p: MapParams, step: number) {
  const at = isoMinute(stepInstant(p.base, step));
  return {
    queryKey: ["sky", "map", p.locationId ?? "default", at, p.magLimit] as const,
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/sky/map", {
          params: { query: { location_id: p.locationId, at, mag_limit: p.magLimit } },
        }),
      ),
    staleTime: Infinity, // a given instant's sky never changes
    gcTime: 10 * 60_000,
  };
}

/** The map for the slider's step: fetched once the slider settles (250 ms), with the
 * previous map kept on screen meanwhile, and the neighbouring steps prefetched so a
 * one-notch move is instant. */
export function useSkyMap(p: MapParams) {
  const settledStep = useDebounced(p.step, 250);
  const settled = { ...p, step: settledStep };
  const client = useQueryClient();
  const query = useQuery({ ...queryFor(settled, settledStep), placeholderData: keepPreviousData });

  useEffect(() => {
    if (!query.isSuccess) return;
    for (const s of [settledStep - 1, settledStep + 1]) {
      if (Math.abs(s) <= MAX_STEPS) void client.prefetchQuery(queryFor(settled, s));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- settled is derived from these
  }, [query.isSuccess, settledStep, p.locationId, p.magLimit, p.base.getTime(), client]);

  return { ...query, pending: settledStep !== p.step || query.isPlaceholderData };
}
