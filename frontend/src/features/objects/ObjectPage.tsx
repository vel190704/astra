import { useParams } from "react-router";
import type { ObjectDetail } from "../../api/client";
import { DataClassBadge } from "../../components/DataClassBadge";
import { useLocations } from "../settings/useLocations";
import { Card, Failed, Loading } from "../dashboard/Card";
import { type AngleFormat, formatRa, formatSigned } from "../dashboard/format";
import { NightTime, RiseTime } from "../dashboard/NightTime";
import { useAngleFormat, useLocationParam } from "../dashboard/useSky";
import { AltitudeChart } from "./AltitudeChart";
import { useObject, useObjectVisibility } from "./useObjects";

const typeLabel = (t: string) => t.replaceAll("_", " ");
const fmt = (v: number | null | undefined, digits = 2, unit = "") =>
  v === null || v === undefined ? "—" : `${v.toFixed(digits)}${unit}`;

export function ObjectPage() {
  const { id = "" } = useParams();
  const locationId = useLocationParam();
  const [angleFmt] = useAngleFormat();
  const object = useObject(id);
  const vis = useObjectVisibility(id, locationId);
  const locations = useLocations();
  const loc = locations.data?.find((l) => l.id === vis.data?.meta.location.id);
  const timeZone = loc?.tz ?? "UTC";

  if (object.isPending) return <Loading what="object" />;
  if (object.isError) return <Failed what="object" error={object.error} />;
  const o = object.data;
  return (
    <section className="flex flex-col gap-5">
      <header>
        <h1 className="text-2xl font-semibold">{o.primary_name}</h1>
        <p className="mt-1 text-sm text-ink-dim capitalize">
          {typeLabel(o.object_type)}
          {o.constellation ? ` in ${o.constellation}` : ""}
        </p>
      </header>
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Properties o={o} angleFmt={angleFmt} />
        <Card title="Names and designations">
          <ul className="flex flex-wrap gap-1.5 text-sm">
            {o.aliases.map((a) => (
              <li
                key={`${a.kind}-${a.alias}`}
                title={`${a.kind.replaceAll("_", " ")} · ${a.source_key}`}
                className="rounded bg-night px-1.5 py-0.5"
              >
                {a.alias}
              </li>
            ))}
          </ul>
          <Sources o={o} />
        </Card>
      </div>
      {vis.isPending && <Loading what="visibility" />}
      {vis.isError && <Failed what="visibility" error={vis.error} />}
      {vis.data && (
        <Card
          title={`Visibility · night of ${vis.data.data.night_date} · ${vis.data.meta.location.name}`}
          meta={vis.data.meta}
        >
          <p className="mb-2 text-xs text-ink-dim">
            Geometry only: altitude above the horizon. Clouds, Moon and light pollution are
            observing conditions, shown separately (M3c).
          </p>
          <AltitudeChart
            curve={vis.data.data.altitude_curve}
            sun={vis.data.data.sun_altitude_curve}
            timeZone={timeZone}
          />
          <dl className="num mt-3 grid grid-cols-2 gap-x-6 gap-y-1 text-sm sm:grid-cols-4">
            <div>
              <dt className="text-ink-dim">Rise</dt>
              <dd>
                <RiseTime
                  upAtSunset={vis.data.data.up_at_sunset}
                  roseIso={vis.data.data.rose_utc}
                  riseIso={vis.data.data.rise_utc}
                  alwaysUp={vis.data.data.always_up}
                  timeZone={timeZone}
                  nightDate={vis.data.data.night_date}
                />
              </dd>
            </div>
            <div>
              <dt className="text-ink-dim">Transit</dt>
              <dd>
                <NightTime
                  iso={vis.data.data.transit_utc}
                  timeZone={timeZone}
                  nightDate={vis.data.data.night_date}
                />{" "}
                {vis.data.data.transit_alt_deg !== null &&
                  `(${vis.data.data.transit_alt_deg.toFixed(0)}°)`}
              </dd>
            </div>
            <div>
              <dt className="text-ink-dim">Set</dt>
              <dd>
                <NightTime
                  iso={vis.data.data.set_utc}
                  timeZone={timeZone}
                  nightDate={vis.data.data.night_date}
                />
              </dd>
            </div>
            <div>
              <dt className="text-ink-dim">Highest in darkness</dt>
              <dd>
                {fmt(vis.data.data.max_alt_dark_deg, 0, "°")}
                {vis.data.data.up_after_dark && (
                  <span className="ml-2 rounded bg-emerald-400/15 px-1.5 py-0.5 text-xs text-emerald-300">
                    up after dark
                  </span>
                )}
              </dd>
            </div>
          </dl>
        </Card>
      )}
    </section>
  );
}

function Row({
  label,
  value,
  dataClass,
}: {
  label: string;
  value: string;
  dataClass?: "catalogue" | "derived";
}) {
  return (
    <tr className="border-b border-panel-edge/50">
      <th scope="row" className="py-1 pr-4 text-left font-normal text-ink-dim">
        {label}
      </th>
      <td className="num py-1">{value}</td>
      <td className="pl-2">{dataClass && <DataClassBadge dataClass={dataClass} />}</td>
    </tr>
  );
}

function Properties({ o, angleFmt }: { o: ObjectDetail; angleFmt: AngleFormat }) {
  const now = o.position_now;
  return (
    <Card title="Properties">
      <table className="w-full text-sm">
        <tbody>
          <Row
            label={`RA (${o.frame} ${o.epoch})`}
            value={formatRa(o.ra_deg, angleFmt)}
            dataClass="catalogue"
          />
          <Row
            label={`Dec (${o.frame} ${o.epoch})`}
            value={formatSigned(o.dec_deg, angleFmt)}
            dataClass="catalogue"
          />
          <Row
            label={`RA (${now.frame} ${now.epoch})`}
            value={formatRa(now.ra_deg, angleFmt)}
            dataClass="derived"
          />
          <Row
            label={`Dec (${now.frame} ${now.epoch})`}
            value={formatSigned(now.dec_deg, angleFmt)}
            dataClass="derived"
          />
          {o.pm_ra_mas_yr !== null && (
            <Row
              label="Proper motion (μα*, μδ)"
              value={`${fmt(o.pm_ra_mas_yr)}, ${fmt(o.pm_dec_mas_yr)} mas/yr`}
              dataClass="catalogue"
            />
          )}
          {o.parallax_mas !== null && (
            <Row label="Parallax" value={fmt(o.parallax_mas, 2, " mas")} dataClass="catalogue" />
          )}
          <Row label="V magnitude" value={fmt(o.vmag)} dataClass="catalogue" />
          {o.bmag !== null && <Row label="B magnitude" value={fmt(o.bmag)} dataClass="catalogue" />}
          {o.b_v !== null && <Row label="B−V" value={fmt(o.b_v, 3)} dataClass="catalogue" />}
          {o.sp_type && <Row label="Spectral type" value={o.sp_type} dataClass="catalogue" />}
          {o.size_major_arcmin !== null && (
            <Row
              label="Size"
              value={`${fmt(o.size_major_arcmin, 1)} × ${fmt(o.size_minor_arcmin, 1)} arcmin`}
              dataClass="catalogue"
            />
          )}
          {o.surface_brightness !== null && (
            <Row
              label="Surface brightness"
              value={fmt(o.surface_brightness, 2, " mag/arcsec²")}
              dataClass="catalogue"
            />
          )}
        </tbody>
      </table>
      <p className="mt-2 text-[11px] text-ink-dim">{now.method}</p>
    </Card>
  );
}

function Sources({ o }: { o: ObjectDetail }) {
  const all = [o.source, ...o.alias_sources.filter((s) => s.key !== o.source.key)];
  return (
    <div className="mt-4 text-[11px] text-ink-dim">
      <p className="mb-1 font-semibold uppercase">Sources</p>
      <ul className="flex flex-col gap-1">
        {all.map((s) => (
          <li key={s.key}>
            {s.attribution} ·{" "}
            <a
              href={s.licence_url}
              className="text-accent hover:underline"
              target="_blank"
              rel="noreferrer"
            >
              {s.licence}
            </a>
          </li>
        ))}
      </ul>
    </div>
  );
}
