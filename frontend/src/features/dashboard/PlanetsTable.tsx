import type { PlanetRow, SkyPlanetsResponse } from "../../api/client";
import { Card } from "./Card";
import { afterDarkBadge } from "./badges";
import { type AngleFormat, formatAz, formatRa, formatSigned, formatTime } from "./format";
import { NightTime, RiseTime } from "./NightTime";

export function PlanetsTable({
  planets,
  timeZone,
  fmt,
  nelm,
}: {
  planets: SkyPlanetsResponse;
  timeZone: string;
  fmt: AngleFormat;
  nelm: number | null | undefined;
}) {
  const headers = [
    "Planet",
    "RA (ICRS)",
    "Dec (ICRS)",
    "Alt",
    "Az",
    "Rise",
    "Transit",
    "Set",
    "Mag",
    "Const.",
    "",
  ];
  return (
    <Card
      title={`Planets · now (${formatTime(planets.data.at_utc, timeZone)})`}
      meta={planets.meta}
      className="col-span-full"
    >
      <div className="overflow-x-auto">
        <table className="num w-full text-left text-sm">
          <thead className="text-xs text-ink-dim">
            <tr className="border-b border-panel-edge">
              {headers.map((h) => (
                <th key={h} className="py-1.5 pr-4 font-normal whitespace-nowrap">
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {planets.data.planets.map((p) => (
              <tr key={p.name} className="border-b border-panel-edge/50">
                <td className="py-1.5 pr-4 capitalize">{p.name}</td>
                <td className="pr-4 whitespace-nowrap">{formatRa(p.ra_deg, fmt)}</td>
                <td className="pr-4 whitespace-nowrap">{formatSigned(p.dec_deg, fmt)}</td>
                <td className={`pr-4 whitespace-nowrap ${p.alt_deg < 0 ? "text-ink-dim" : ""}`}>
                  {formatSigned(p.alt_deg, fmt, false)}
                </td>
                <td className="pr-4 whitespace-nowrap">{formatAz(p.az_deg, fmt)}</td>
                <td className="pr-4">
                  <RiseTime
                    upAtSunset={p.up_at_sunset}
                    roseIso={p.rose_utc}
                    riseIso={p.rise_utc}
                    alwaysUp={p.always_up}
                    timeZone={timeZone}
                    nightDate={planets.data.night_date}
                  />
                </td>
                <td className="pr-4">
                  <NightTime
                    iso={p.transit_utc}
                    timeZone={timeZone}
                    nightDate={planets.data.night_date}
                  />
                </td>
                <td className="pr-4">
                  {p.always_up ? (
                    "up"
                  ) : (
                    <NightTime
                      iso={p.set_utc}
                      timeZone={timeZone}
                      nightDate={planets.data.night_date}
                    />
                  )}
                </td>
                <td className="pr-4" title={p.magnitude.reason ?? p.magnitude.model}>
                  {p.magnitude.v_mag === null ? "—" : p.magnitude.v_mag.toFixed(1)}
                </td>
                <td className="pr-4">{p.constellation}</td>
                <td>
                  <AfterDark row={p} nelm={nelm} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

function AfterDark({ row, nelm }: { row: PlanetRow; nelm: number | null | undefined }) {
  const badge = afterDarkBadge(row, nelm);
  if (!badge) return null;
  const tone = badge.faint ? "bg-panel-edge text-ink-dim" : "bg-emerald-400/15 text-emerald-300";
  return (
    <span title={badge.title} className={`rounded px-1.5 py-0.5 text-xs whitespace-nowrap ${tone}`}>
      up after dark
    </span>
  );
}
