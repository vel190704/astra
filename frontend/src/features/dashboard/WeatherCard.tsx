import { Card, Failed, Loading } from "./Card";
import { formatTime } from "./format";
import { useSkyWeather } from "./useSky";

/** Hourly cloud forecast across the night (observing conditions, not geometry). */
export function WeatherCard({
  locationId,
  timeZone,
}: {
  locationId: string | undefined;
  timeZone: string;
}) {
  const weather = useSkyWeather(locationId);
  return (
    <Card title="Clouds tonight" meta={weather.data?.meta}>
      {weather.isPending && <Loading what="the forecast" />}
      {weather.isError && <Failed what="the forecast" error={weather.error} />}
      {weather.data && <Hours body={weather.data} timeZone={timeZone} />}
    </Card>
  );
}

function Hours({
  body,
  timeZone,
}: {
  body: NonNullable<ReturnType<typeof useSkyWeather>["data"]>;
  timeZone: string;
}) {
  const d = body.data;
  const dark = d.dark_window[0];
  // An hour counts as dark if it overlaps the astronomical dark window.
  const inDark = (utc: string) => {
    if (!dark) return false;
    const start = Date.parse(utc);
    return start + 3_600_000 > Date.parse(dark.start_utc) && start < Date.parse(dark.end_utc);
  };
  if (d.hours.length === 0) {
    return (
      <p className="text-sm">
        <span className="rounded bg-panel-edge px-1.5 py-0.5 text-xs">no forecast</span>{" "}
        <span className="text-ink-dim">{d.summary.reason}</span>
      </p>
    );
  }
  return (
    <>
      <p className="num mb-2 text-sm">
        {d.summary.mean_cloud_dark_pct !== null
          ? `${d.summary.mean_cloud_dark_pct.toFixed(0)}% cloud on average during darkness`
          : d.summary.reason}
      </p>
      <div className="flex h-20 items-end gap-px" role="img" aria-label="hourly cloud cover">
        {d.hours.map((h) => (
          <div
            key={h.utc}
            title={`${formatTime(h.utc, timeZone)}: ${h.cloud_pct.toFixed(0)}% (low ${h.low_pct.toFixed(0)}, mid ${h.mid_pct.toFixed(0)}, high ${h.high_pct.toFixed(0)})`}
            className={`flex-1 rounded-t ${inDark(h.utc) ? "bg-sky-300/70" : "bg-sky-300/30"}`}
            style={{ height: `${Math.max(2, h.cloud_pct)}%` }}
          />
        ))}
      </div>
      <div className="num mt-1 flex justify-between text-[11px] text-ink-dim">
        <span>{formatTime(d.hours[0]?.utc, timeZone)}</span>
        <span>{formatTime(d.hours[d.hours.length - 1]?.utc, timeZone)}</span>
      </div>
      <p className="mt-2 text-[11px] text-ink-dim">
        Brighter bars: astronomical darkness.{" "}
        <a href="https://open-meteo.com/" target="_blank" rel="noreferrer" className="underline">
          Weather data by Open-Meteo.com
        </a>{" "}
        (CC BY 4.0), {d.summary.model}
        {d.summary.model_run_utc ? `, run ${runLabel(d.summary.model_run_utc)}` : ""}. A model
        prediction, not a measurement.
      </p>
    </>
  );
}

/** "12 Dec 18:00 UTC" for a model run's initialisation time. */
function runLabel(iso: string): string {
  const d = new Date(iso);
  const day = d.getUTCDate();
  const month = d.toLocaleString("en-GB", { month: "short", timeZone: "UTC" });
  const hh = String(d.getUTCHours()).padStart(2, "0");
  const mm = String(d.getUTCMinutes()).padStart(2, "0");
  return `${day} ${month} ${hh}:${mm} UTC`;
}
