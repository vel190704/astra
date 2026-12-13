import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  api,
  unwrap,
  type ObservationCreate,
  type ObservationUpdate,
  type PlanRequest,
  type SessionUpdate,
} from "../../api/client";
import type { HistoryFilter } from "./history";

const KEY = ["journal"] as const;

export function useSessions() {
  return useQuery({
    queryKey: [...KEY, "sessions"],
    queryFn: async () => unwrap(await api.GET("/api/v1/sessions")),
  });
}

export function useSession(id: string | undefined) {
  return useQuery({
    queryKey: [...KEY, "session", id],
    enabled: id !== undefined,
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/sessions/{session_id}", {
          params: { path: { session_id: id ?? "" } },
        }),
      ),
  });
}

/** Observations across all nights, filtered (the history view and the exports). */
export function useHistory(filter: HistoryFilter) {
  return useQuery({
    queryKey: [...KEY, "history", filter],
    queryFn: async () =>
      unwrap(await api.GET("/api/v1/observations", { params: { query: filter } })),
  });
}

/** Object types that occur in the journal (for the history filter). */
export function useObservedTypes() {
  return useQuery({
    queryKey: [...KEY, "observed-types"],
    queryFn: async () => unwrap(await api.GET("/api/v1/observations/object-types")),
  });
}

export function useObservation(id: string | undefined) {
  return useQuery({
    queryKey: [...KEY, "observation", id],
    enabled: id !== undefined,
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/observations/{observation_id}", {
          params: { path: { observation_id: id ?? "" } },
        }),
      ),
  });
}

export function useNelmSuggestion(locationId: string | undefined) {
  return useQuery({
    queryKey: [...KEY, "nelm", locationId],
    enabled: locationId !== undefined,
    queryFn: async () =>
      unwrap(
        await api.GET("/api/v1/sessions/nelm-suggestion", {
          params: { query: { location_id: locationId ?? "" } },
        }),
      ),
  });
}

/** Every journal write refreshes all journal queries (small data, single user). */
function useJournalMutation<A, R>(fn: (arg: A) => Promise<R>) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSettled: () => qc.invalidateQueries({ queryKey: KEY }),
  });
}

const sid = (id: string) => ({ params: { path: { session_id: id } } });
const oid = (id: string) => ({ params: { path: { observation_id: id } } });

export function useCreateSession() {
  return useJournalMutation(async (nightDate: string | undefined) =>
    unwrap(await api.POST("/api/v1/sessions", { body: { night_date: nightDate ?? null } })),
  );
}

export function useStartSession() {
  return useJournalMutation(async ({ id, at }: { id: string; at?: string | null }) =>
    unwrap(
      await api.POST("/api/v1/sessions/{session_id}/start", {
        ...sid(id),
        body: { at_utc: at ?? null },
      }),
    ),
  );
}

export function useEndSession() {
  return useJournalMutation(async ({ id, at }: { id: string; at?: string | null }) =>
    unwrap(
      await api.POST("/api/v1/sessions/{session_id}/end", {
        ...sid(id),
        body: { at_utc: at ?? null },
      }),
    ),
  );
}

export function useUpdateSession(id: string) {
  return useJournalMutation(async (body: SessionUpdate) =>
    unwrap(await api.PATCH("/api/v1/sessions/{session_id}", { ...sid(id), body })),
  );
}

export function useDeleteSession() {
  return useJournalMutation(async (id: string) =>
    unwrap(await api.DELETE("/api/v1/sessions/{session_id}", sid(id))),
  );
}

export function useCreateObservation() {
  return useJournalMutation(async (body: ObservationCreate) =>
    unwrap(await api.POST("/api/v1/observations", { body })),
  );
}

export function useUpdateObservation() {
  return useJournalMutation(async ({ id, body }: { id: string; body: ObservationUpdate }) =>
    unwrap(await api.PATCH("/api/v1/observations/{observation_id}", { ...oid(id), body })),
  );
}

export function useDeleteObservation() {
  return useJournalMutation(async (id: string) =>
    unwrap(await api.DELETE("/api/v1/observations/{observation_id}", oid(id))),
  );
}

export function useAddToPlan() {
  return useJournalMutation(async (body: PlanRequest) =>
    unwrap(await api.POST("/api/v1/observations/plan", { body })),
  );
}

export function useUploadMedia() {
  return useJournalMutation(
    async ({ id, file, caption }: { id: string; file: File; caption: string }) =>
      unwrap(
        await api.POST("/api/v1/observations/{observation_id}/media", {
          ...oid(id),
          body: { file: file as unknown as string, caption },
          bodySerializer: (b: { file: string; caption?: string }) => {
            const form = new FormData();
            form.append("file", b.file as unknown as Blob, file.name);
            form.append("caption", b.caption ?? "");
            return form;
          },
        }),
      ),
  );
}

export function useRemoveMedia() {
  return useJournalMutation(async ({ id, mediaId }: { id: string; mediaId: string }) =>
    unwrap(
      await api.DELETE("/api/v1/observations/{observation_id}/media/{media_id}", {
        params: { path: { observation_id: id, media_id: mediaId } },
      }),
    ),
  );
}
