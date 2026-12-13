import { useState, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router";
import { Failed, Loading } from "../dashboard/Card";
import { useEquipmentList } from "../settings/useEquipment";
import { useLocations } from "../settings/useLocations";
import { BUTTON, Field, FIELD } from "./controls";
import {
  exportHref,
  filterFromParams,
  filterToParams,
  togglePick,
  typeLabel,
  type HistoryFilter,
} from "./history";
import { nightLabel } from "./journal";
import { useHistory, useObservedTypes } from "./useJournal";

/** Every observation across nights, filtered by the URL; pick two to compare, or export. */
export function HistoryPage() {
  const [params, setParams] = useSearchParams();
  const filter = filterFromParams(params);
  const history = useHistory(filter);
  const types = useObservedTypes();
  const locations = useLocations();
  const telescopes = useEquipmentList("telescopes");
  const eyepieces = useEquipmentList("eyepieces");
  const cameras = useEquipmentList("cameras");
  const [picked, setPicked] = useState<string[]>([]);

  const set = (key: keyof HistoryFilter, value: string) =>
    setParams(filterToParams({ ...filter, [key]: value || undefined }), { replace: true });

  const select = (
    label: string,
    key: keyof HistoryFilter,
    options: { value: string; text: string }[] | undefined,
    any = "any",
  ): ReactNode => (
    <Field label={label}>
      <select
        className={FIELD}
        value={filter[key] ?? ""}
        onChange={(e) => set(key, e.target.value)}
      >
        <option value="">{any}</option>
        {options?.map((o) => (
          <option key={o.value} value={o.value}>
            {o.text}
          </option>
        ))}
      </select>
    </Field>
  );
  const named = (items: { id: string; name: string }[] | undefined) =>
    items?.map((i) => ({ value: i.id, text: i.name }));

  return (
    <section className="flex flex-col gap-5">
      <header>
        <h1 className="text-2xl font-semibold">Journal history</h1>
        <p className="mt-1 text-sm text-ink-dim">
          All nights. Pick two observations to compare them side by side. Exports use the same
          filters; every value carries its data class.
        </p>
        <Link to="/journal" className="text-sm text-accent underline">
          Back to sessions
        </Link>
      </header>
      <form
        aria-label="History filters"
        className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4"
        onSubmit={(e) => e.preventDefault()}
      >
        {select(
          "Status",
          "status",
          [
            { value: "planned", text: "planned" },
            { value: "all", text: "planned and logged" },
          ],
          "logged",
        )}
        {select(
          "Object type",
          "object_type",
          types.data?.map((t) => ({ value: t, text: typeLabel(t) })),
        )}
        <Field label="Nights from">
          <input
            type="date"
            className={FIELD}
            value={filter.night_from ?? ""}
            onChange={(e) => set("night_from", e.target.value)}
          />
        </Field>
        <Field label="Nights to">
          <input
            type="date"
            className={FIELD}
            value={filter.night_to ?? ""}
            onChange={(e) => set("night_to", e.target.value)}
          />
        </Field>
        {select("Location", "location_id", named(locations.data))}
        {select("Telescope", "telescope_id", named(telescopes.data))}
        {select("Eyepiece", "eyepiece_id", named(eyepieces.data))}
        {select("Camera", "camera_id", named(cameras.data))}
      </form>
      <div className="flex flex-wrap items-center gap-3">
        {picked.length === 2 ? (
          <Link
            to={`/journal/compare?a=${picked[0]}&b=${picked[1]}`}
            className={`${BUTTON} flex items-center border-accent font-semibold`}
          >
            Compare the two selected
          </Link>
        ) : (
          <span className="text-sm text-ink-dim">
            Select two rows to compare ({picked.length}/2)
          </span>
        )}
        <a className={`${BUTTON} flex items-center`} href={exportHref(filter, "csv")} download>
          Export CSV
        </a>
        <a className={`${BUTTON} flex items-center`} href={exportHref(filter, "pdf")} download>
          Export PDF
        </a>
      </div>
      {history.isPending && <Loading what="history" />}
      {history.isError && <Failed what="history" error={history.error} />}
      {history.data?.length === 0 && (
        <p className="text-sm text-ink-dim">No observations match these filters.</p>
      )}
      {history.data && history.data.length > 0 && (
        <table className="num w-full text-left text-sm">
          <thead className="text-xs text-ink-dim">
            <tr>
              <th className="font-normal">Compare</th>
              <th className="font-normal">Night</th>
              <th className="font-normal">Object</th>
              <th className="font-normal">Type</th>
              <th className="font-normal">Kind</th>
              <th className="font-normal">Status</th>
              <th className="font-normal">Location</th>
              <th className="font-normal">Optics</th>
            </tr>
          </thead>
          <tbody>
            {history.data.map((o) => (
              <tr key={o.id} className="border-b border-panel-edge/50">
                <td>
                  <label className="flex min-h-12 min-w-12 items-center justify-center">
                    <input
                      type="checkbox"
                      className="h-5 w-5"
                      aria-label={`Compare ${o.target.name}, ${nightLabel(o.night_date)}`}
                      checked={picked.includes(o.id)}
                      onChange={() => setPicked((p) => togglePick(p, o.id))}
                    />
                  </label>
                </td>
                <td>
                  <Link className="text-accent underline" to={`/journal/sessions/${o.session_id}`}>
                    {nightLabel(o.night_date)}
                  </Link>
                </td>
                <td>{o.target.name}</td>
                <td>{o.target.obj_type ? typeLabel(o.target.obj_type) : ""}</td>
                <td>{o.kind}</td>
                <td>{o.status}</td>
                <td>{o.location_name}</td>
                <td>{o.optics?.label ?? ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
