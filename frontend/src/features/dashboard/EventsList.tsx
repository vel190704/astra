import type { SkyEventsResponse } from "../../api/client";
import { Card } from "./Card";
import { describeEvent } from "./eventText";
import { formatDateTime } from "./format";

export function EventsList({ events, timeZone }: { events: SkyEventsResponse; timeZone: string }) {
  const items = events.data.events;
  return (
    <Card title="Upcoming events · 30 days" meta={events.meta}>
      {items.length === 0 ? (
        <p className="text-sm text-ink-dim">No events in this range.</p>
      ) : (
        <ul className="num flex flex-col gap-1 text-sm">
          {items.map((e) => (
            <li key={`${e.kind}-${e.utc}-${e.bodies.join()}`} className="flex gap-4">
              <span className="w-36 shrink-0 text-ink-dim">{formatDateTime(e.utc, timeZone)}</span>
              <span>{describeEvent(e)}</span>
            </li>
          ))}
        </ul>
      )}
      <p className="mt-2 text-[11px] text-ink-dim">
        Conjunction = closest approach below {events.data.conjunction_max_sep_deg}°, geocentric.
      </p>
    </Card>
  );
}
