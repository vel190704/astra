import type { SkySummaryResponse } from "../../api/client";
import { Card } from "./Card";
import { formatTime } from "./format";
import { moonLitPath } from "./geometry";
import { NightTime, RiseTime } from "./NightTime";

export function MoonCard({ summary, timeZone }: { summary: SkySummaryResponse; timeZone: string }) {
  const m = summary.data.moon;
  const r = 40;
  return (
    <Card title="Moon" meta={summary.meta}>
      <div className="flex items-center gap-5">
        <svg
          viewBox="-45 -45 90 90"
          className="h-24 w-24 shrink-0"
          role="img"
          aria-label={`Moon, ${m.phase_name}`}
        >
          <circle r={r} fill="#1d2433" />
          <path
            d={moonLitPath(m.illumination_topocentric_pct / 100, r)}
            fill="#e8e4d4"
            transform={m.waxing ? undefined : "scale(-1 1)"}
          />
          <circle r={r} fill="none" stroke="#3a4458" />
        </svg>
        <dl className="num grid grid-cols-[auto_auto] gap-x-4 gap-y-0.5 text-sm">
          <dt className="text-ink-dim">Phase</dt>
          <dd className="capitalize">{m.phase_name}</dd>
          <dt className="text-ink-dim">Illuminated</dt>
          <dd>
            {m.illumination_geocentric_pct.toFixed(1)} %{" "}
            <span className="text-ink-dim">geocentric</span>
          </dd>
          <dt className="sr-only">Illuminated from {summary.meta.location.name}</dt>
          <dd className="col-start-2">
            {m.illumination_topocentric_pct.toFixed(1)} %{" "}
            <span className="text-ink-dim">from {summary.meta.location.name}</span>
          </dd>
          <dt className="text-ink-dim">Rise</dt>
          <dd>
            <RiseTime
              upAtSunset={m.up_at_sunset}
              roseIso={m.rose_utc}
              riseIso={m.rise_utc}
              timeZone={timeZone}
              nightDate={summary.data.night_date}
            />
          </dd>
          <dt className="text-ink-dim">Transit</dt>
          <dd>
            <NightTime
              iso={m.transit_utc}
              timeZone={timeZone}
              nightDate={summary.data.night_date}
            />
          </dd>
          <dt className="text-ink-dim">Set</dt>
          <dd>
            <NightTime iso={m.set_utc} timeZone={timeZone} nightDate={summary.data.night_date} />
          </dd>
        </dl>
      </div>
      <p className="mt-2 text-[11px] text-ink-dim">
        Phase and illumination at {formatTime(m.phase_at_utc, timeZone)} local; rise/set from
        tonight&apos;s sunset; drawing as seen from the northern hemisphere (lit side toward the
        Sun).
      </p>
    </Card>
  );
}
