import type { SkyPlanetsResponse } from "../../api/client";
import { Card } from "./Card";
import { type AngleFormat, formatAz, formatRa, formatSigned, formatTime } from "./format";

export function PlanetsTable({
  planets,
  timeZone,
  fmt,
}: {
  planets: SkyPlanetsResponse;
  timeZone: string;
  fmt: AngleFormat;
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
                <td className="pr-4">{p.always_up ? "up" : formatTime(p.rise_utc, timeZone)}</td>
                <td className="pr-4">{formatTime(p.transit_utc, timeZone)}</td>
                <td className="pr-4">{p.always_up ? "up" : formatTime(p.set_utc, timeZone)}</td>
                <td className="pr-4" title={p.magnitude.reason ?? p.magnitude.model}>
                  {p.magnitude.v_mag === null ? "—" : p.magnitude.v_mag.toFixed(1)}
                </td>
                <td className="pr-4">{p.constellation}</td>
                <td>
                  {p.visible_tonight && (
                    <span
                      className="rounded bg-emerald-400/15 px-1.5 py-0.5 text-xs whitespace-nowrap text-emerald-300"
                      title={`Reaches ${p.max_alt_dark_deg?.toFixed(0)}° while the Sun is below −6° (geometry only; ignores clouds and light pollution)`}
                    >
                      visible tonight
                    </span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}
