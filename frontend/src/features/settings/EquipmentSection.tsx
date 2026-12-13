import { useState, type FormEvent } from "react";
import { DataClassBadge } from "../../components/DataClassBadge";
import { emptyValues, KINDS, toBody, type EquipmentKind, type Errors } from "./equipment";
import {
  useCreateEquipment,
  useDeleteEquipment,
  useEquipmentList,
  useSetups,
} from "./useEquipment";

const ORDER: EquipmentKind[] = ["telescopes", "eyepieces", "barlows", "cameras", "filters"];

export function EquipmentSection() {
  return (
    <section aria-label="Equipment" className="flex flex-col gap-4">
      <header>
        <h2 className="text-xl font-semibold">Equipment</h2>
        <p className="mt-1 text-sm text-ink-dim">
          Optics are computed from these profiles; magnification is never typed by hand.
        </p>
      </header>
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        {ORDER.map((k) => (
          <KindCard key={k} kind={k} />
        ))}
      </div>
      <Setups />
    </section>
  );
}

function KindCard({ kind }: { kind: EquipmentKind }) {
  const spec = KINDS[kind];
  const list = useEquipmentList(kind);
  const create = useCreateEquipment(kind);
  const remove = useDeleteEquipment(kind);
  const [values, setValues] = useState(emptyValues(kind));
  const [errors, setErrors] = useState<Errors>({});
  const submit = (e: FormEvent) => {
    e.preventDefault();
    const { body, errors: errs } = toBody(kind, values);
    setErrors(errs);
    if (Object.keys(errs).length === 0) {
      create.mutate(body, { onSuccess: () => setValues(emptyValues(kind)) });
    }
  };
  const shown = spec.fields.filter((f) => f.key !== "name");
  return (
    <section aria-label={spec.title} className="rounded-lg border border-panel-edge bg-panel p-4">
      <h3 className="mb-2 text-sm font-semibold text-ink-dim uppercase">{spec.title}</h3>
      {list.data && list.data.length > 0 && (
        <table className="num mb-3 w-full text-left text-sm">
          <tbody>
            {list.data.map((item) => (
              <tr key={item.id} className="border-b border-panel-edge/50">
                <td className="py-1 pr-3">{item.name}</td>
                {shown.map((f) => (
                  <td key={f.key} className="pr-3 text-ink-dim">
                    {String(item[f.key] ?? "—")}
                  </td>
                ))}
                <td className="text-right">
                  <button
                    onClick={() => {
                      if (window.confirm(`Delete “${item.name}”?`)) remove.mutate(item.id);
                    }}
                    className="text-xs text-red-400 hover:underline"
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <form
        onSubmit={submit}
        aria-label={`Add ${spec.title.toLowerCase()}`}
        className="flex flex-wrap items-end gap-2 text-xs"
      >
        {spec.fields.map((f) => (
          <label key={f.key} className="flex flex-col gap-0.5">
            <span className="text-ink-dim">{f.label}</span>
            {f.type === "select" ? (
              <select
                value={values[f.key]}
                onChange={(e) => setValues({ ...values, [f.key]: e.target.value })}
                className="rounded border border-panel-edge bg-night px-1 py-1"
              >
                {f.options?.map((o) => (
                  <option key={o}>{o}</option>
                ))}
              </select>
            ) : (
              <input
                value={values[f.key]}
                inputMode={f.type === "text" ? "text" : "decimal"}
                onChange={(e) => setValues({ ...values, [f.key]: e.target.value })}
                aria-invalid={Boolean(errors[f.key])}
                className="w-28 rounded border border-panel-edge bg-night px-1 py-1"
              />
            )}
            {errors[f.key] && <span className="text-red-400">{errors[f.key]}</span>}
          </label>
        ))}
        <button
          type="submit"
          disabled={create.isPending}
          className="rounded border border-accent/60 px-3 py-1 text-accent hover:bg-accent/10"
        >
          Add
        </button>
        {create.isError && (
          <span role="alert" className="text-red-400">
            {create.error.message}
          </span>
        )}
      </form>
    </section>
  );
}

function Setups() {
  const setups = useSetups();
  if (!setups.data || (setups.data.visual.length === 0 && setups.data.imaging.length === 0))
    return null;
  const { visual, imaging } = setups.data;
  return (
    <section
      aria-label="Computed optics"
      className="rounded-lg border border-panel-edge bg-panel p-4"
    >
      <h3 className="mb-2 flex items-center gap-2 text-sm font-semibold text-ink-dim uppercase">
        Computed optics <DataClassBadge dataClass="derived" />
      </h3>
      {visual.length > 0 && (
        <table className="num w-full text-left text-sm">
          <thead className="text-xs text-ink-dim">
            <tr>
              <th className="font-normal">Visual setup</th>
              <th className="font-normal">Magnification</th>
              <th className="font-normal">True field</th>
              <th className="font-normal">Exit pupil</th>
              <th className="font-normal">f/</th>
              <th className="font-normal">Notes</th>
            </tr>
          </thead>
          <tbody>
            {visual.map((v) => (
              <tr
                key={`${v.telescope_id}-${v.eyepiece_id}-${v.barlow_id}`}
                className="border-b border-panel-edge/50"
              >
                <td className="py-1 pr-3">{v.label}</td>
                <td>{v.magnification.toFixed(0)}×</td>
                <td>{(v.true_fov_deg * 60).toFixed(0)}′</td>
                <td>{v.exit_pupil_mm.toFixed(1)} mm</td>
                <td>{v.focal_ratio.toFixed(1)}</td>
                <td className="text-xs text-amber-300">{v.warnings.join("; ")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {imaging.length > 0 && (
        <table className="num mt-3 w-full text-left text-sm">
          <thead className="text-xs text-ink-dim">
            <tr>
              <th className="font-normal">Imaging setup</th>
              <th className="font-normal">Image scale</th>
              <th className="font-normal">Field</th>
            </tr>
          </thead>
          <tbody>
            {imaging.map((c) => (
              <tr
                key={`${c.telescope_id}-${c.camera_id}`}
                className="border-b border-panel-edge/50"
              >
                <td className="py-1 pr-3">{c.label}</td>
                <td>{c.image_scale_arcsec_per_px.toFixed(2)}″/px</td>
                <td>
                  {(c.fov_width_deg * 60).toFixed(0)}′ × {(c.fov_height_deg * 60).toFixed(0)}′
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
