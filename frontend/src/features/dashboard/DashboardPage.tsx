import { useLocations } from "../settings/useLocations";
import { Failed, Loading } from "./Card";
import { EventsList } from "./EventsList";
import { LocationClockCard } from "./LocationClockCard";
import { MoonCard } from "./MoonCard";
import { PlanetsTable } from "./PlanetsTable";
import { SunTwilightCard } from "./SunTwilightCard";
import { TargetsCard } from "./TargetsCard";
import { WeatherCard } from "./WeatherCard";
import {
  useAngleFormat,
  useLocationParam,
  useSkyEvents,
  useSkyPlanets,
  useSkySummary,
} from "./useSky";

export function DashboardPage() {
  const locationId = useLocationParam();
  const [fmt, setFmt] = useAngleFormat();
  const locations = useLocations();
  const summary = useSkySummary(locationId);
  const planets = useSkyPlanets(locationId);
  const events = useSkyEvents(locationId);

  const metaLocationId = summary.data?.meta.location.id;
  const location = locations.data?.find((l) => l.id === metaLocationId);
  const timeZone = location?.tz ?? "UTC";

  return (
    <section className="flex flex-col gap-5">
      <header className="flex items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold">Dashboard</h1>
          <p className="mt-1 text-sm text-ink-dim">
            Tonight&apos;s sky. Times in {timeZone}; positions from JPL DE440s.
          </p>
        </div>
        <div
          role="group"
          aria-label="Angle format"
          className="flex rounded border border-panel-edge text-xs"
        >
          {(
            [
              ["sex", "Sexagesimal"],
              ["dec", "Decimal"],
            ] as const
          ).map(([value, label]) => (
            <button
              key={value}
              aria-pressed={fmt === value}
              onClick={() => setFmt(value)}
              className={`px-3 py-1 ${fmt === value ? "bg-accent/15 text-accent" : "text-ink-dim hover:text-ink"}`}
            >
              {label}
            </button>
          ))}
        </div>
      </header>

      {summary.isPending && <Loading what="tonight's sky" />}
      {summary.isError && <Failed what="tonight's sky" error={summary.error} />}
      {summary.data && (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
          <LocationClockCard meta={summary.data.meta} timeZone={timeZone} />
          <SunTwilightCard summary={summary.data} timeZone={timeZone} />
          <MoonCard summary={summary.data} timeZone={timeZone} />
          {planets.isError && <Failed what="planets" error={planets.error} />}
          {planets.data && (
            <PlanetsTable
              planets={planets.data}
              timeZone={timeZone}
              fmt={fmt}
              nelm={location?.nelm}
            />
          )}
          <WeatherCard locationId={locationId} timeZone={timeZone} />
          <TargetsCard locationId={locationId} timeZone={timeZone} />
          {events.isError && <Failed what="events" error={events.error} />}
          {events.data && (
            <div className="col-span-full">
              <EventsList events={events.data} timeZone={timeZone} />
            </div>
          )}
        </div>
      )}
    </section>
  );
}
