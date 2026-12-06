import { useEffect, useState } from "react";
import type { SkyMeta } from "../../api/client";
import { Card } from "./Card";
import { formatClock } from "./format";

function useNow(intervalMs = 1000): Date {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const id = setInterval(() => setNow(new Date()), intervalMs);
    return () => clearInterval(id);
  }, [intervalMs]);
  return now;
}

const hemi = (v: number, pos: string, neg: string) =>
  `${Math.abs(v).toFixed(4)}° ${v >= 0 ? pos : neg}`;

export function LocationClockCard({ meta, timeZone }: { meta: SkyMeta; timeZone: string }) {
  const now = useNow();
  const loc = meta.location;
  return (
    <Card title="Location">
      <p className="text-lg font-semibold">{loc.name}</p>
      <p className="num text-sm text-ink-dim">
        {hemi(loc.lat_deg, "N", "S")}, {hemi(loc.lon_deg, "E", "W")}, {loc.elevation_m} m
      </p>
      <dl className="num mt-4 grid grid-cols-2 gap-2">
        <div>
          <dt className="text-xs text-ink-dim">Local ({timeZone})</dt>
          <dd className="text-2xl" aria-label="local time">
            {formatClock(now, timeZone)}
          </dd>
        </div>
        <div>
          <dt className="text-xs text-ink-dim">UTC</dt>
          <dd className="text-2xl" aria-label="utc time">
            {formatClock(now, "UTC")}
          </dd>
        </div>
      </dl>
    </Card>
  );
}
