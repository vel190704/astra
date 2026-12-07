import { useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { api, unwrap, type SkyMapData } from "../../api/client";
import { Card, Failed, Loading, MetaNote } from "../dashboard/Card";
import { formatAz, formatDateTime, formatSigned } from "../dashboard/format";
import { useAngleFormat, useLocationParam } from "../dashboard/useSky";
import { useLocations } from "../settings/useLocations";
import type { Hit } from "./hitTest";
import { DEFAULT_LAYERS, type Layers } from "./render";
import { SkyMap } from "./SkyMap";
import { gridBase, isoMinute, MAX_STEPS, offsetLabel, stepInstant } from "./timeSteps";
import { useSkyMap } from "./useSkyMap";

const LAYER_LABELS: [keyof Layers, string][] = [
  ["lines", "Constellation lines"],
  ["borders", "Boundaries"],
  ["milkyWay", "Milky Way"],
  ["dsos", "Deep-sky"],
  ["grid", "Alt/az grid"],
  ["labels", "Labels"],
];

export function SkyExplorerPage() {
  const locationId = useLocationParam();
  const [params] = useSearchParams();
  const [fmt] = useAngleFormat();
  const [base, setBase] = useState(() => gridBase(new Date()));
  const [step, setStep] = useState(0);
  const [magLimit, setMagLimit] = useState(6);
  const [layers, setLayers] = useState<Layers>(DEFAULT_LAYERS);
  const [selected, setSelected] = useState<Hit>();
  const map = useSkyMap({ locationId, base, step, magLimit });
  const locations = useLocations();
  const tz = locations.data?.find((l) => l.id === map.data?.meta.location.id)?.tz ?? "UTC";
  const instant = useMemo(() => stepInstant(base, step), [base, step]);

  return (
    <section className="flex flex-col gap-4">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">Sky Explorer</h1>
          <p className="mt-1 text-sm text-ink-dim">
            The sky above {map.data?.meta.location.name ?? "the default location"} at{" "}
            <span className="num text-ink">{formatDateTime(instant.toISOString(), tz)}</span> (
            {offsetLabel(step)}). Drag to pan, scroll to zoom, double-click to reset, click a star
            or object for details.
          </p>
        </div>
        <label className="text-xs text-ink-dim">
          Faintest stars{" "}
          <select
            value={magLimit}
            onChange={(e) => setMagLimit(Number(e.target.value))}
            className="ml-1 rounded border border-panel-edge bg-night px-1 py-0.5 text-ink"
          >
            {[3, 4, 5, 6, 6.5].map((m) => (
              <option key={m} value={m}>
                V ≤ {m}
              </option>
            ))}
          </select>
        </label>
      </header>

      <div className="flex flex-wrap items-center gap-3">
        <input
          type="range"
          aria-label="Time offset"
          min={-MAX_STEPS}
          max={MAX_STEPS}
          step={1}
          value={step}
          onChange={(e) => setStep(Number(e.target.value))}
          className="w-full max-w-xl accent-accent"
        />
        <button
          onClick={() => {
            setBase(gridBase(new Date()));
            setStep(0);
          }}
          className="rounded border border-panel-edge px-2 py-0.5 text-xs text-ink-dim hover:text-ink"
        >
          Now
        </button>
        {map.pending && <span className="text-xs text-ink-dim">updating…</span>}
      </div>

      <div className="flex flex-wrap gap-3 text-xs text-ink-dim">
        {LAYER_LABELS.map(([key, text]) => (
          <label key={key} className="flex items-center gap-1">
            <input
              type="checkbox"
              checked={layers[key]}
              onChange={(e) => setLayers((l) => ({ ...l, [key]: e.target.checked }))}
            />
            {text}
          </label>
        ))}
      </div>

      {map.isPending && <Loading what="the sky map" />}
      {map.isError && <Failed what="the sky map" error={map.error} />}
      {map.data && (
        <div className="grid grid-cols-1 gap-4 xl:grid-cols-[1fr_18rem]">
          <SkyMap
            data={map.data.data}
            layers={layers}
            magLimit={magLimit}
            showFps={params.get("fps") === "1"}
            selected={selected}
            onSelect={setSelected}
          />
          <div className="flex flex-col gap-4">
            <Selection hit={selected} data={map.data.data} fmt={fmt} />
            <Card title="Data" meta={map.data.meta}>
              <p className="text-xs text-ink-dim">
                Geometry only: positions above the horizon. Clouds, Moon glow and light pollution
                are observing conditions (M3c).
              </p>
              <MetaNote meta={map.data.meta} />
            </Card>
          </div>
        </div>
      )}
      <p className="text-[11px] text-ink-dim">
        Requested instant {isoMinute(instant)}. Stars: Hipparcos (ESA 1997); deep-sky: OpenNGC;
        constellations and Milky Way: d3-celestial. Sources and licences in the object pages.
      </p>
    </section>
  );
}

function Selection({ hit, data, fmt }: { hit?: Hit; data: SkyMapData; fmt: "sex" | "dec" }) {
  const navigate = useNavigate();
  if (!hit) {
    return (
      <Card title="Selection">
        <p className="text-sm text-ink-dim">Click a star, planet, the Moon or a deep-sky object.</p>
      </Card>
    );
  }
  const pos = position(hit, data);
  return (
    <Card title="Selection">
      <p className="text-lg font-semibold capitalize">{hit.label}</p>
      <p className="text-xs text-ink-dim">
        {hit.kind === "dso" ? data.dsos.type[hit.index]?.replaceAll("_", " ") : hit.kind}
      </p>
      {pos && (
        <dl className="num mt-2 grid grid-cols-[auto_1fr] gap-x-3 text-sm">
          <dt className="text-ink-dim">Altitude</dt>
          <dd>{formatSigned(pos.alt, fmt, false)}</dd>
          <dt className="text-ink-dim">Azimuth</dt>
          <dd>{formatAz(pos.az, fmt)}</dd>
          {pos.mag !== null && pos.mag !== undefined && (
            <>
              <dt className="text-ink-dim">Magnitude</dt>
              <dd>{pos.mag.toFixed(1)}</dd>
            </>
          )}
        </dl>
      )}
      {hit.kind === "dso" && (
        <Link
          to={`/objects/${data.dsos.id[hit.index]}`}
          className="mt-2 inline-block text-sm text-accent hover:underline"
        >
          Object page →
        </Link>
      )}
      {hit.kind === "star" && (
        <button
          className="mt-2 text-sm text-accent hover:underline"
          onClick={async () => {
            const hits = unwrap(
              await api.GET("/api/v1/objects/search", {
                params: { query: { q: `HIP ${data.stars.hip[hit.index]}`, limit: 1 } },
              }),
            );
            if (hits[0]) navigate(`/objects/${hits[0].id}`);
          }}
        >
          Object page →
        </button>
      )}
    </Card>
  );
}

function position(
  hit: Hit,
  d: SkyMapData,
): { alt: number; az: number; mag?: number | null } | null {
  switch (hit.kind) {
    case "star":
      return {
        alt: d.stars.alt_deg[hit.index] ?? 0,
        az: d.stars.az_deg[hit.index] ?? 0,
        mag: d.stars.mag[hit.index],
      };
    case "dso":
      return {
        alt: d.dsos.alt_deg[hit.index] ?? 0,
        az: d.dsos.az_deg[hit.index] ?? 0,
        mag: d.dsos.mag[hit.index],
      };
    case "planet": {
      const p = d.planets[hit.index];
      return p ? { alt: p.alt_deg, az: p.az_deg, mag: p.mag } : null;
    }
    case "moon":
      return { alt: d.moon.alt_deg, az: d.moon.az_deg };
    default:
      return null;
  }
}
