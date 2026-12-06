import type { AltitudePoint } from "../../api/client";
import { formatTime } from "../dashboard/format";
import { bandSegments, type SkyBand } from "../dashboard/geometry";

const BAND_FILL: Record<SkyBand, string> = {
  day: "#4a6fa5",
  civil: "#33507e",
  nautical: "#223658",
  astronomical: "#162238",
  night: "#070b14",
};
const W = 1000;
const H = 260;
const ALT_MIN = -20;
const ALT_MAX = 90;

/** Altitude vs time across the observing night, shaded by the Sun's twilight bands. */
export function AltitudeChart(props: {
  curve: AltitudePoint[];
  sun: AltitudePoint[];
  timeZone: string;
  now?: Date;
}) {
  const { curve, sun, timeZone } = props;
  const t0 = Date.parse(curve[0]?.utc ?? "");
  const t1 = Date.parse(curve[curve.length - 1]?.utc ?? "");
  if (!Number.isFinite(t0) || t1 <= t0) return null;
  const x = (t: number) => ((t - t0) / (t1 - t0)) * W;
  const y = (alt: number) =>
    H - ((Math.max(ALT_MIN, Math.min(ALT_MAX, alt)) - ALT_MIN) / (ALT_MAX - ALT_MIN)) * H;
  const path = curve
    .map(
      (p, i) =>
        `${i === 0 ? "M" : "L"} ${x(Date.parse(p.utc)).toFixed(1)} ${y(p.alt_deg).toFixed(1)}`,
    )
    .join(" ");
  const ticks = curve.filter((_, i) => i % 24 === 0); // every 2 h at 5-min sampling
  const nowMs = (props.now ?? new Date()).getTime();
  return (
    <svg
      viewBox={`0 0 ${W} ${H + 18}`}
      className="w-full"
      role="img"
      aria-label="altitude over the night"
    >
      {bandSegments(sun).map((s) => (
        <rect
          key={s.start}
          x={x(s.start)}
          width={x(s.end) - x(s.start)}
          y={0}
          height={H}
          fill={BAND_FILL[s.band]}
        />
      ))}
      {[0, 30, 60].map((alt) => (
        <g key={alt}>
          <line
            x1={0}
            x2={W}
            y1={y(alt)}
            y2={y(alt)}
            stroke="#3a4458"
            strokeDasharray={alt ? "4 6" : undefined}
          />
          <text x={4} y={y(alt) - 3} fontSize={11} fill="#8a96aa">
            {alt}°
          </text>
        </g>
      ))}
      <path d={path} fill="none" stroke="#7aa2ff" strokeWidth={2.5} />
      {nowMs >= t0 && nowMs <= t1 && (
        <line x1={x(nowMs)} x2={x(nowMs)} y1={0} y2={H} stroke="#e8e4d4" strokeWidth={1.5}>
          <title>now</title>
        </line>
      )}
      {ticks.map((p) => (
        <text
          key={p.utc}
          x={x(Date.parse(p.utc))}
          y={H + 14}
          fontSize={11}
          fill="#8a96aa"
          textAnchor="middle"
        >
          {formatTime(p.utc, timeZone)}
        </text>
      ))}
    </svg>
  );
}
