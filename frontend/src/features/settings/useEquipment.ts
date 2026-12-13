import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { EquipmentKind } from "./equipment";

// openapi-fetch types each literal path; the five equipment paths share one shape, so the
// kind is interpolated and the path cast to one of them.
type ListPath = "/api/v1/equipment/telescopes";
type ItemPath = "/api/v1/equipment/telescopes/{item_id}";

export interface EquipmentItem {
  id: string;
  name: string;
  [field: string]: unknown;
}

export function useEquipmentList(kind: EquipmentKind) {
  return useQuery({
    queryKey: ["equipment", kind],
    queryFn: async () =>
      unwrap(await api.GET(`/api/v1/equipment/${kind}` as ListPath)) as unknown as EquipmentItem[],
  });
}

export function useSetups() {
  return useQuery({
    queryKey: ["equipment", "setups"],
    queryFn: async () => unwrap(await api.GET("/api/v1/equipment/setups")),
  });
}

function useInvalidate() {
  const qc = useQueryClient();
  return () => qc.invalidateQueries({ queryKey: ["equipment"] });
}

export function useCreateEquipment(kind: EquipmentKind) {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: async (body: Record<string, string | number>) =>
      unwrap(await api.POST(`/api/v1/equipment/${kind}` as ListPath, { body: body as never })),
    onSettled: invalidate,
  });
}

export function useDeleteEquipment(kind: EquipmentKind) {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: async (id: string) =>
      unwrap(
        await api.DELETE(`/api/v1/equipment/${kind}/{item_id}` as ItemPath, {
          params: { path: { item_id: id } },
        }),
      ),
    onSettled: invalidate,
  });
}
