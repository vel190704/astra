import { useState } from "react";
import { Link } from "react-router";
import type { FactorRead, TargetRow, TargetsTonightResponse } from "../../api/client";
import { Card, Failed, Loading } from "./Card";
import { FACTOR_LABELS, factorDetail } from "./factors";
import { NightTime } from "./NightTime";
import { planRequestFor } from "../journal/journal";
import { useAddToPlan } from "../journal/useJournal";
import { useSetups } from "../settings/useEquipment";
import { APERTURE_PRESETS, useScoring, useTargetsTonight, type EquipmentChoice } from "./useSky";

export function TargetsCard({
  locationId,
  timeZone,
}: {
  locationId: string | undefined;
  timeZone: string;
}) {
  const scoring = useScoring();
  const targets = useTargetsTonight(locationId, scoring.aperture, scoring.equipment);
  return (
    <Card title="Tonight's targets" meta={targets.data?.meta} className="col-span-full">
      <ApertureSelector
        value={scoring.equipment ? null : scoring.aperture}
        onChange={scoring.setAperture}
      />
      <EquipmentSelector value={scoring.equipment} onChange={scoring.setEquipment} />
      {targets.isPending && <Loading what="targets" />}
      {targets.isError && <Failed what="targets" error={targets.error} />}
      {targets.data && (
        <TargetList body={targets.data} timeZone={timeZone} locationId={locationId} />
      )}
    </Card>
  );
}

/** My visual setups (telescope + eyepiece, no Barlow); shown only when I have some. */
function EquipmentSelector({
  value,
  onChange,
}: {
  value: EquipmentChoice | null;
  onChange: (c: EquipmentChoice) => void;
}) {
  const setups = useSetups();
  const visual = (setups.data?.visual ?? []).filter((v) => v.barlow_id === null);
  if (visual.length === 0) return null;
  const key = (c: EquipmentChoice) => `${c.telescopeId}/${c.eyepieceId}`;
  return (
    <label className="mb-3 flex items-center gap-2 text-xs">
      <input
        type="radio"
        name="aperture"
        checked={value !== null}
        onChange={() => {
          const first = visual[0];
          if (first) onChange({ telescopeId: first.telescope_id, eyepieceId: first.eyepiece_id });
        }}
      />
      My equipment
      <select
        aria-label="My equipment"
        value={value ? key(value) : ""}
        onChange={(e) => {
          const [telescopeId, eyepieceId] = e.target.value.split("/");
          if (telescopeId && eyepieceId) onChange({ telescopeId, eyepieceId });
        }}
        className="num rounded border border-panel-edge bg-night px-1 py-0.5"
      >
        {value === null && <option value="">choose a setup…</option>}
        {visual.map((v) => (
          <option
            key={key({ telescopeId: v.telescope_id, eyepieceId: v.eyepiece_id })}
            value={key({ telescopeId: v.telescope_id, eyepieceId: v.eyepiece_id })}
          >
            {v.label}: {v.magnification.toFixed(0)}×, exit pupil {v.exit_pupil_mm.toFixed(1)} mm
          </option>
        ))}
      </select>
    </label>
  );
}

function ApertureSelector({
  value,
  onChange,
}: {
  value: number | null;
  onChange: (mm: number) => void;
}) {
  const preset = value === null || APERTURE_PRESETS.some((p) => p.mm === value);
  const [custom, setCustom] = useState(preset ? "100" : String(value));
  return (
    <fieldset className="mb-3 flex flex-wrap items-center gap-3 text-xs">
      <legend className="sr-only">Aperture</legend>
      {APERTURE_PRESETS.map((p) => (
        <label key={p.mm} className="flex items-center gap-1">
          <input
            type="radio"
            name="aperture"
            checked={value === p.mm}
            onChange={() => onChange(p.mm)}
          />
          {p.label}
        </label>
      ))}
      <label className="flex items-center gap-1">
        <input
          type="radio"
          name="aperture"
          checked={value !== null && !preset}
          onChange={() => onChange(Number(custom) || 100)}
        />
        Custom
        <input
          type="number"
          min={1}
          max={2000}
          aria-label="Custom aperture in mm"
          value={custom}
          onChange={(e) => {
            setCustom(e.target.value);
            const mm = Number(e.target.value);
            if (mm >= 1 && mm <= 2000) onChange(mm);
          }}
          className="num w-16 rounded border border-panel-edge bg-night px-1 py-0.5"
        />
        mm
      </label>
    </fieldset>
  );
}

function TargetList({
  body,
  timeZone,
  locationId,
}: {
  body: TargetsTonightResponse;
  timeZone: string;
  locationId: string | undefined;
}) {
  const d = body.data;
  const w = d.weather;
  return (
    <>
      <p className="num mb-2 text-xs text-ink-dim">
        {d.equipment && (
          <>
            {d.equipment.label}
            {d.equipment.magnification !== null &&
              `: ${d.equipment.magnification.toFixed(0)}×, exit pupil ${d.equipment.exit_pupil_mm?.toFixed(1)} mm, field ${((d.equipment.true_fov_deg ?? 0) * 60).toFixed(0)}′`}{" "}
            ·{" "}
          </>
        )}
        Limiting magnitude {d.limiting_mag.toFixed(1)} (NELM {d.nelm.toFixed(1)} + aperture, rough)
        · Moon {d.moon_illumination_pct.toFixed(0)}% lit, up {(d.moon_up_fraction * 100).toFixed(0)}
        % of darkness ·{" "}
        {w.available ? (
          <span>cloud {w.mean_cloud_dark_pct?.toFixed(0)}% in darkness</span>
        ) : (
          <span className="rounded bg-panel-edge px-1.5 py-0.5" title={w.reason ?? undefined}>
            no forecast
          </span>
        )}
      </p>
      {d.nelm_is_default && (
        <p className="mb-2 text-xs text-amber-300">
          No NELM recorded for this location: using {d.nelm.toFixed(1)}.{" "}
          <Link to="/settings" className="underline">
            Set it in Settings
          </Link>{" "}
          for a realistic limit.
        </p>
      )}
      <div className="flex flex-col gap-4">
        {d.groups.map((g) => (
          <section key={g.key} aria-label={g.title}>
            <h3 className="mb-1 flex items-baseline gap-2 text-xs font-semibold text-ink-dim uppercase">
              {g.title}
              <span className="font-normal normal-case">
                {g.key === "deep_sky"
                  ? `top ${g.targets.length} of ${g.candidates}`
                  : `${g.targets.length} up tonight`}
              </span>
            </h3>
            {g.targets.length === 0 ? (
              <p className="text-sm text-ink-dim">Nothing scores above zero tonight.</p>
            ) : (
              <ol className="flex flex-col gap-1">
                <li aria-hidden="true" className="flex gap-3 px-2 text-[11px] text-ink-dim">
                  <span className="w-5" />
                  <span className="flex-1">Target</span>
                  <span className="w-28">Best (peak in dark)</span>
                  <span className="w-24">Score</span>
                  <span className="hidden w-40 sm:inline">Limited by</span>
                </li>
                {g.targets.map((t, i) => (
                  <TargetItem
                    key={`${t.kind}-${t.name}`}
                    rank={i + 1}
                    t={t}
                    timeZone={timeZone}
                    nightDate={d.night_date}
                    locationId={locationId}
                  />
                ))}
              </ol>
            )}
          </section>
        ))}
      </div>
      <p className="mt-2 text-[11px] text-ink-dim">
        Score = altitude × time in darkness × brightness × moonlight × cloud. Geometry and observing
        conditions are shown separately; the constants are starting values to tune from your
        journal.
      </p>
    </>
  );
}

/** "Add to plan": a planned observation in tonight's journal session at this location. */
function PlanButton({ t, locationId }: { t: TargetRow; locationId: string | undefined }) {
  const plan = useAddToPlan();
  const request = planRequestFor(t);
  if (!request) return null;
  const done = plan.isSuccess;
  return (
    <button
      type="button"
      title={plan.error?.message ?? `Add ${t.name} to tonight's journal plan`}
      disabled={plan.isPending || done}
      onClick={() => plan.mutate({ ...request, location_id: locationId ?? null })}
      className="mr-1 min-h-8 shrink-0 rounded border border-panel-edge px-2 text-xs hover:border-accent"
    >
      {done ? "✓ In plan" : plan.isError ? "Retry" : "Add to plan"}
    </button>
  );
}

function TargetItem(props: {
  rank: number;
  t: TargetRow;
  timeZone: string;
  nightDate: string;
  locationId: string | undefined;
}) {
  const { rank, t, timeZone, nightDate, locationId } = props;
  const [open, setOpen] = useState(false);
  return (
    <li className="rounded border border-panel-edge/60">
      <div className="flex items-center">
        <button
          aria-expanded={open}
          onClick={() => setOpen(!open)}
          className="flex min-w-0 flex-1 items-center gap-3 px-2 py-1.5 text-left text-sm"
        >
          <span className="num w-5 text-ink-dim">{rank}</span>
          <span className="min-w-0 flex-1 truncate">
            {t.name} <span className="text-xs text-ink-dim">{t.kind.replaceAll("_", " ")}</span>
          </span>
          <span className="num w-28 text-xs text-ink-dim">
            <NightTime iso={t.geometry.best_utc} timeZone={timeZone} nightDate={nightDate} />
          </span>
          <span className="w-24">
            <Bar value={t.score} label={`score ${t.score.toFixed(2)}`} />
          </span>
          <span className="hidden w-40 truncate text-xs text-amber-300/90 sm:inline">
            {t.limiting_label ?? ""}
          </span>
        </button>
        <PlanButton t={t} locationId={locationId} />
      </div>
      {open && (
        <div className="grid grid-cols-1 gap-3 border-t border-panel-edge/60 px-3 py-2 text-xs sm:grid-cols-2">
          <FactorGroup title="Geometry (where it is)" factors={t.geometry.factors} />
          <FactorGroup title="Observing conditions" factors={t.conditions.factors} />
          {t.object_id && (
            <Link to={`/objects/${t.object_id}`} className="text-accent hover:underline">
              Object page →
            </Link>
          )}
        </div>
      )}
    </li>
  );
}

function FactorGroup({ title, factors }: { title: string; factors: Record<string, FactorRead> }) {
  return (
    <div>
      <p className="mb-1 font-semibold text-ink-dim uppercase">{title}</p>
      <dl className="flex flex-col gap-1">
        {Object.entries(factors).map(([name, f]) => (
          <div key={name} className="flex items-center gap-2" title={f.note}>
            <dt className="w-36 shrink-0">{FACTOR_LABELS[name] ?? name}</dt>
            <dd className="flex flex-1 items-center gap-2">
              <Bar value={f.value} label={f.value.toFixed(2)} />
              <span className="text-ink-dim">{factorDetail(name, f)}</span>
            </dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

function Bar({ value, label }: { value: number; label: string }) {
  return (
    <span className="flex items-center gap-1.5" aria-label={label}>
      <span className="h-1.5 w-16 overflow-hidden rounded bg-panel-edge">
        <span className="block h-full bg-accent" style={{ width: `${Math.round(value * 100)}%` }} />
      </span>
      <span className="num w-8 text-[11px] text-ink-dim">{value.toFixed(2)}</span>
    </span>
  );
}
