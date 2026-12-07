import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { api, unwrap } from "../../api/client";

/** A value that settles `delayMs` after the last change (for search-as-you-type). */
export function useDebounced<T>(value: T, delayMs = 200): T {
  const [settled, setSettled] = useState(value);
  useEffect(() => {
    const id = setTimeout(() => setSettled(value), delayMs);
    return () => clearTimeout(id);
  }, [value, delayMs]);
  return settled;
}

export function useObjectSearch(query: string) {
  const q = query.trim();
  return useQuery({
    queryKey: ["objects", "search", q],
    queryFn: async () =>
      unwrap(await api.GET("/api/v1/objects/search", { params: { query: { q, limit: 8 } } })),
    enabled: q.length > 0,
    placeholderData: keepPreviousData,
    staleTime: 5 * 60_000,
  });
}

export function useObject(id: string) {
  return useQuery({
    queryKey: ["objects", id],
    queryFn: async () =>
      unwrap(await api.GET("/api/v1/objects/{object_id}", { params: { path: { object_id: id } } })),
  });
}

export function useObjectVisibility(id: string, locationId: string | undefined) {
  return useQuery({
    queryKey: ["objects", id, "visibility", locationId ?? "default"],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/objects/{object_id}/visibility", {
          params: { path: { object_id: id }, query: { location_id: locationId } },
        }),
      ),
    staleTime: 10 * 60_000,
  });
}
