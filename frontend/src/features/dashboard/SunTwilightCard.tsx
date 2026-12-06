import type { SkySummaryResponse } from "../../api/client";
import { Card } from "./Card";
import { formatDuration, formatTime } from "./format";
import { bandSegments, type SkyBand } from "./geometry";
import { NightTime } from "./NightTime";

const BAND_FILL: Record<SkyBand, string> = {
  day: "#4a6fa5",
  civil: "#33507e",
  nautical: "#223658",
  astronomical: "#162238",
  night: "#070b14",
};
const BAND_LABEL: Record<SkyBand, string> = {
  day: "Sun up",
  civil: "Civil twilight",
  nautical: "Nautical twilight",
  astronomical: "Astronomical twilight",
  night: "Dark",
};

export function SunTwilightCard({
  summary,
  timeZone,
  now = new Date(),
}: {
  summary: SkySummaryResponse;
  timeZone: string;
  now?: Date;
}) {
  const sun = summary.data.sun;
  const curve = sun.altitude_curve;
  const segs = bandSegments(curve);
  const t0 = Date.parse(curve[0]?.utc ?? summary.data.window_start_utc);
  const t1 = Date.parse(curve[curve.length - 1]?.utc ?? summary.data.window_end_utc);
  const x = (t: number) => ((t - t0) / (t1 - t0)) * 1000;
  const nowMs = now.getTime();
  const dark = summary.data.dark_window[0];
  const rows: [string, string | null | undefined, string | null | undefined][] = [
    ["Sunset / sunrise", sun.sunset_utc, sun.sunrise_utc],
    ["Civil dusk / dawn", sun.civil.dusk_utc, sun.civil.dawn_utc],
    ["Nautical dusk / dawn", sun.nautical.dusk_utc, sun.nautical.dawn_utc],
    ["Astronomical dusk / dawn", sun.astronomical.dusk_utc, sun.astronomical.dawn_utc],
  ];
  return (
    <Card title={`Sun & twilight · night of ${summary.data.night_date}`} meta={summary.meta}>
      <svg viewBox="0 0 1000 40" className="h-10 w-full" role="img" aria-label="twilight timeline">
        {segs.map((s) => (
          <rect
            key={s.start}
            x={x(s.start)}
            width={x(s.end) - x(s.start)}
            y={0}
            height={40}
            fill={BAND_FILL[s.band]}
          >
            <title>{`${BAND_LABEL[s.band]} ${formatTime(new Date(s.start).toISOString(), timeZone)}–${formatTime(new Date(s.end).toISOString(), timeZone)}`}</title>
          </rect>
        ))}
        {nowMs >= t0 && nowMs <= t1 && (
          <line x1={x(nowMs)} x2={x(nowMs)} y1={0} y2={40} stroke="#7aa2ff" strokeWidth={3}>
            <title>now</title>
          </line>
        )}
      </svg>
      <div className="num mt-1 flex justify-between text-[11px] text-ink-dim">
        <span>{formatTime(curve[0]?.utc, timeZone)}</span>
        <span>{formatTime(curve[curve.length - 1]?.utc, timeZone)}</span>
      </div>
      <table className="num mt-3 w-full text-sm">
        <tbody>
          {rows.map(([label, a, b]) => (
            <tr key={label}>
              <th scope="row" className="py-0.5 pr-4 text-left font-normal text-ink-dim">
                {label}
              </th>
              <td className="text-right">
                <NightTime iso={a} timeZone={timeZone} nightDate={summary.data.night_date} /> /{" "}
                <NightTime iso={b} timeZone={timeZone} nightDate={summary.data.night_date} />
              </td>
            </tr>
          ))}
          <tr>
            <th scope="row" className="py-0.5 pr-4 text-left font-normal text-ink-dim">
              Dark (Sun below −18°)
            </th>
            <td className="text-right">
              {dark ? formatDuration(dark.start_utc, dark.end_utc) : "none"}
            </td>
          </tr>
        </tbody>
      </table>
    </Card>
  );
}
