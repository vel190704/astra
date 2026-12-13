import { useQueryClient } from "@tanstack/react-query";
import type { Location } from "../../api/client";
import { DataClassBadge } from "../../components/DataClassBadge";
import { useNelmSuggestion } from "../journal/useJournal";
import { useUpdateLocation } from "./useLocations";

/** When 3+ journal sessions at a location recorded a NELM, suggest their median. Only a
 * suggestion: nothing changes until Apply is pressed. */
export function NelmSuggestions({ locations }: { locations: Location[] }) {
  return (
    <>
      {locations.map((l) => (
        <NelmSuggestion key={l.id} location={l} />
      ))}
    </>
  );
}

function NelmSuggestion({ location }: { location: Location }) {
  const s = useNelmSuggestion(location.id);
  const update = useUpdateLocation();
  const qc = useQueryClient();
  if (!s.data?.suggest || s.data.median_nelm === null) return null;
  const median = Math.round(s.data.median_nelm * 10) / 10;
  return (
    <p
      role="status"
      aria-label={`NELM suggestion for ${location.name}`}
      className="flex flex-wrap items-center gap-2 rounded border border-amber-300/60 p-3 text-sm"
    >
      <DataClassBadge dataClass="derived" />
      {location.name}: suggested NELM {median.toFixed(1)} (median of {s.data.sessions_with_nelm}{" "}
      sessions; now {location.nelm?.toFixed(1) ?? "not set, 6.0 assumed"}).
      <button
        type="button"
        disabled={update.isPending}
        onClick={() =>
          update.mutate(
            { id: location.id, body: { nelm: median } },
            { onSuccess: () => qc.invalidateQueries({ queryKey: ["journal", "nelm"] }) },
          )
        }
        className="min-h-12 rounded border border-accent/60 px-4 text-accent hover:bg-accent/10"
      >
        Apply {median.toFixed(1)}
      </button>
    </p>
  );
}
