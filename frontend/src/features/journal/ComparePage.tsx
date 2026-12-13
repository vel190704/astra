import type { ReactNode } from "react";
import { Link, useSearchParams } from "react-router";
import type { ObservationRead, SessionDetail } from "../../api/client";
import { DataClassBadge } from "../../components/DataClassBadge";
import { Failed, Loading } from "../dashboard/Card";
import { formatDateTime } from "../dashboard/format";
import { useLocations } from "../settings/useLocations";
import { measuredText, typeLabel } from "./history";
import { gallery, nightLabel } from "./journal";
import { Snapshot } from "./SessionView";
import { useObservation, useSession } from "./useJournal";

const CONDITIONS = [
  ["seeing_antoniadi", "Seeing (Antoniadi)"],
  ["transparency", "Transparency"],
  ["nelm", "NELM"],
  ["sqm_mag_arcsec2", "SQM"],
] as const;

/** Two observations side by side: notes, conclusions, conditions, snapshot and photos. */
export function ComparePage() {
  const [params] = useSearchParams();
  const ids = [params.get("a"), params.get("b")];
  return (
    <section className="flex flex-col gap-5">
      <header>
        <h1 className="text-2xl font-semibold">Compare observations</h1>
        <Link to="/journal/history" className="text-sm text-accent underline">
          Back to history
        </Link>
      </header>
      {ids.some((x) => !x) ? (
        <p role="alert">Pick two observations in the history to compare.</p>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {ids.map((id, i) => (
            <Column key={i} id={id ?? ""} side={i === 0 ? "A" : "B"} />
          ))}
        </div>
      )}
    </section>
  );
}

function Column({ id, side }: { id: string; side: string }) {
  const o = useObservation(id);
  const s = useSession(o.data?.session_id);
  const locations = useLocations();
  if (o.isPending) return <Loading what={`observation ${side}`} />;
  if (o.isError) return <Failed what={`observation ${side}`} error={o.error} />;
  if (s.isError) return <Failed what={`session ${side}`} error={s.error} />;
  if (!s.data) return <Loading what={`session ${side}`} />;
  const tz = locations.data?.find((l) => l.id === s.data.location_id)?.tz ?? "UTC";
  return <Observation side={side} o={o.data} session={s.data} timeZone={tz} />;
}

function Block({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section aria-label={title} className="flex flex-col gap-1">
      <h3 className="text-xs text-ink-dim uppercase">{title}</h3>
      {children}
    </section>
  );
}

function Observation({
  side,
  o,
  session,
  timeZone,
}: {
  side: string;
  o: ObservationRead;
  session: SessionDetail;
  timeZone: string;
}) {
  const photos = gallery(o);
  return (
    <article
      aria-label={`Observation ${side}`}
      className="flex flex-col gap-3 rounded-lg border border-panel-edge bg-panel p-4"
    >
      <header>
        <h2 className="text-lg font-semibold">
          {side}: {o.target.name}
        </h2>
        <p className="text-sm text-ink-dim">
          {o.target.obj_type ? `${typeLabel(o.target.obj_type)} · ` : ""}
          {o.kind} · {o.status} · night of {nightLabel(o.night_date)} · {o.location_name}
          {o.observed_at_utc ? ` · ${formatDateTime(o.observed_at_utc, timeZone)}` : ""}
        </p>
        <Link className="text-sm text-accent underline" to={`/journal/sessions/${session.id}`}>
          Open session
        </Link>
      </header>
      <Block title="Optics">
        {o.optics ? (
          <p className="num flex items-center gap-2 text-sm">
            <DataClassBadge dataClass="derived" />
            {o.optics.label}
            {o.optics.magnification != null && ` · ${o.optics.magnification.toFixed(0)}×`}
            {o.optics.exit_pupil_mm != null &&
              ` · exit pupil ${o.optics.exit_pupil_mm.toFixed(1)} mm`}
            {o.optics.image_scale_arcsec_per_px != null &&
              ` · ${o.optics.image_scale_arcsec_per_px.toFixed(2)}″/px`}
          </p>
        ) : (
          <p className="text-sm text-ink-dim">none recorded</p>
        )}
      </Block>
      <Block title="What I saw">
        <p className="whitespace-pre-wrap">{o.description || "—"}</p>
      </Block>
      <Block title="Conclusions">
        <p className="whitespace-pre-wrap">{o.conclusions || "—"}</p>
      </Block>
      <Block title="Conditions (session)">
        <ul className="num text-sm">
          {CONDITIONS.map(([key, label]) => (
            <li key={key} className="flex items-center gap-2">
              <DataClassBadge dataClass="measured" />
              {label}: {measuredText(key, session.conditions[key]) ?? "not recorded"}
            </li>
          ))}
        </ul>
      </Block>
      {session.snapshot ? (
        <Snapshot s={session.snapshot} timeZone={timeZone} />
      ) : (
        <p className="text-sm text-ink-dim">No snapshot: the session was not started.</p>
      )}
      <Block title="Photos">
        {photos.length === 0 ? (
          <p className="text-sm text-ink-dim">none</p>
        ) : (
          <ul className="flex flex-wrap gap-3">
            {photos.map((m) => (
              <li key={m.id} className="flex flex-col gap-1 text-xs">
                <img
                  src={m.blob.url}
                  alt={m.caption || o.target.name}
                  className="h-40 rounded object-cover"
                />
                {m.caption}
              </li>
            ))}
          </ul>
        )}
      </Block>
    </article>
  );
}
