import { useState } from "react";
import type { Location } from "../../api/client";
import { EquipmentSection } from "./EquipmentSection";
import { NelmSuggestions } from "./NelmSuggestions";
import { LocationForm } from "./LocationForm";
import { EMPTY_FORM, toFormValues } from "./locationForm";
import {
  useCreateLocation,
  useDeleteLocation,
  useLocations,
  useUpdateLocation,
} from "./useLocations";

type Editing = { mode: "closed" } | { mode: "create" } | { mode: "edit"; location: Location };

const fmtLat = (d: number) => `${Math.abs(d).toFixed(4)}° ${d >= 0 ? "N" : "S"}`;
const fmtLon = (d: number) => `${Math.abs(d).toFixed(4)}° ${d >= 0 ? "E" : "W"}`;

export function SettingsPage() {
  const locations = useLocations();
  const create = useCreateLocation();
  const update = useUpdateLocation();
  const remove = useDeleteLocation();
  const [editing, setEditing] = useState<Editing>({ mode: "closed" });

  const mutationError = [create, update, remove].find((m) => m.isError)?.error;
  const busy = create.isPending || update.isPending || remove.isPending;
  const close = () => setEditing({ mode: "closed" });

  return (
    <section className="flex flex-col gap-6">
      <header>
        <h1 className="text-2xl font-semibold">Settings</h1>
        <p className="mt-1 text-sm text-ink-dim">
          Observing locations. Exactly one is the default; it is used when no location is chosen.
        </p>
        <p className="mt-1 max-w-3xl text-sm text-ink-dim">
          <strong className="font-medium text-ink">NELM</strong> (naked-eye limiting magnitude: the
          faintest star you can see overhead on a clear night) sets the limiting magnitude for
          tonight&apos;s targets; without one, 6.0 is assumed, which is optimistic under a city sky.
          Judge it on a real night, for example by counting stars in a known constellation.{" "}
          <strong className="font-medium text-ink">Bortle class</strong> (1 darkest to 9 inner city)
          is recorded for your reference and is not used in the score.
        </p>
      </header>

      {mutationError && (
        <div
          role="alert"
          className="rounded border border-red-500/40 bg-red-950/40 px-4 py-2 text-sm"
        >
          {mutationError.message}
        </div>
      )}

      {locations.isPending && <p className="text-sm text-ink-dim">Loading locations…</p>}
      {locations.isError && (
        <p role="alert" className="text-sm text-red-400">
          Could not load locations: {locations.error.message}
        </p>
      )}

      {locations.data && (
        <table className="num w-full max-w-4xl text-left text-sm">
          <thead className="text-ink-dim">
            <tr className="border-b border-panel-edge">
              {[
                "Name",
                "Latitude",
                "Longitude",
                "Elevation",
                "Time zone",
                "Bortle",
                "NELM",
                "",
              ].map((h) => (
                <th key={h} className="py-2 pr-4 font-normal">
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {locations.data.map((loc) => (
              <tr key={loc.id} className="border-b border-panel-edge/60">
                <td className="py-2 pr-4">
                  {loc.name}
                  {loc.is_default && (
                    <span className="ml-2 rounded bg-accent/15 px-1.5 py-0.5 text-xs text-accent">
                      default
                    </span>
                  )}
                </td>
                <td className="pr-4">{fmtLat(loc.lat_deg)}</td>
                <td className="pr-4">{fmtLon(loc.lon_deg)}</td>
                <td className="pr-4">{loc.elevation_m} m</td>
                <td className="pr-4">{loc.tz}</td>
                <td className="pr-4">{loc.bortle ?? "—"}</td>
                <td className="pr-4">{loc.nelm ?? "—"}</td>
                <td className="flex justify-end gap-3 py-2 text-xs">
                  {!loc.is_default && (
                    <button
                      disabled={busy}
                      onClick={() => update.mutate({ id: loc.id, body: { is_default: true } })}
                      className="text-accent hover:underline"
                    >
                      Set default
                    </button>
                  )}
                  <button
                    onClick={() => setEditing({ mode: "edit", location: loc })}
                    className="text-ink-dim hover:text-ink"
                  >
                    Edit
                  </button>
                  <button
                    disabled={busy || loc.is_default}
                    title={loc.is_default ? "Set another default before deleting" : undefined}
                    onClick={() => {
                      if (window.confirm(`Delete location “${loc.name}”?`)) remove.mutate(loc.id);
                    }}
                    className="text-red-400 hover:underline disabled:cursor-not-allowed disabled:opacity-40"
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {editing.mode === "closed" && (
        <div>
          <button
            onClick={() => setEditing({ mode: "create" })}
            className="rounded border border-accent/60 px-4 py-1.5 text-sm text-accent hover:bg-accent/10"
          >
            Add location
          </button>
        </div>
      )}
      {editing.mode === "create" && (
        <LocationForm
          initial={EMPTY_FORM}
          submitLabel="Create"
          busy={busy}
          onCancel={close}
          onSubmit={(data) => create.mutate({ ...data, is_default: false }, { onSuccess: close })}
        />
      )}
      {editing.mode === "edit" && (
        <LocationForm
          key={editing.location.id}
          initial={toFormValues(editing.location)}
          submitLabel="Save"
          busy={busy}
          onCancel={close}
          onSubmit={(data) =>
            update.mutate({ id: editing.location.id, body: data }, { onSuccess: close })
          }
        />
      )}
      {locations.data && <NelmSuggestions locations={locations.data} />}
      <EquipmentSection />
    </section>
  );
}
