import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, unwrap, type LocationCreate, type LocationUpdate } from "../../api/client";

const KEY = ["locations"] as const;

export function useLocations() {
  return useQuery({
    queryKey: KEY,
    queryFn: async () => unwrap(await api.GET("/api/v1/locations")),
  });
}

function useInvalidating<TVars>(fn: (vars: TVars) => Promise<unknown>) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSettled: () => qc.invalidateQueries({ queryKey: KEY }),
  });
}

export function useCreateLocation() {
  return useInvalidating(async (body: LocationCreate) =>
    unwrap(await api.POST("/api/v1/locations", { body })),
  );
}

export function useUpdateLocation() {
  return useInvalidating(async ({ id, body }: { id: string; body: LocationUpdate }) =>
    unwrap(
      await api.PATCH("/api/v1/locations/{location_id}", {
        params: { path: { location_id: id } },
        body,
      }),
    ),
  );
}

export function useDeleteLocation() {
  return useInvalidating(async (id: string) =>
    unwrap(
      await api.DELETE("/api/v1/locations/{location_id}", {
        params: { path: { location_id: id } },
      }),
    ),
  );
}
