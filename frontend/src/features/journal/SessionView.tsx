import { useState } from "react";
import { useNavigate } from "react-router";
import type { ObservationRead, SessionDetail } from "../../api/client";
import { DataClassBadge } from "../../components/DataClassBadge";
import { formatDateTime, formatTime } from "../dashboard/format";
import { ConditionsForm } from "./ConditionsForm";
import { BUTTON, TOUCH } from "./controls";
import { nightLabel, zonedLocalToUtc } from "./journal";
import { ObservationCard } from "./ObservationCard";
import { ObservationForm } from "./ObservationForm";
import { useDeleteSession, useEndSession, useStartSession } from "./useJournal";

export function SessionView({ session, timeZone }: { session: SessionDetail; timeZone: string }) {
  const start = useStartSession();
  const end = useEndSession();
  const del = useDeleteSession();
  const navigate = useNavigate();
  const [form, setForm] = useState<"new" | ObservationRead | null>(null);
  const [time, setTime] = useState("");
  const record = (m: typeof start) => {
    const at = time ? zonedLocalToUtc(time, timeZone) : null;
    m.mutate({ id: session.id, at }, { onSuccess: () => setTime("") });
  };
  const error = start.error ?? end.error ?? del.error;
  const planned = session.observations.filter((o) => o.status === "planned");
  const logged = session.observations.filter((o) => o.status === "logged");

  return (
    <section aria-label="Session" className="flex flex-col gap-4">
      <header className="flex flex-wrap items-center gap-3">
        <h2 className="text-xl font-semibold">
          Night of {nightLabel(session.night_date)} · {session.location_name}
        </h2>
        <span className="rounded border border-current px-2 text-xs uppercase">
          {session.status}
        </span>
        {session.status !== "ended" && (
          <label className="flex items-center gap-2 text-sm">
            <span className="text-ink-dim">
              {session.status === "planned" ? "Start" : "End"} time ({timeZone}; empty = now)
            </span>
            <input
              type="datetime-local"
              value={time}
              onChange={(e) => setTime(e.target.value)}
              className={`${TOUCH} rounded border border-panel-edge bg-night px-2`}
            />
          </label>
        )}
        {session.status === "planned" && (
          <button
            className={`${BUTTON} border-accent font-semibold`}
            disabled={start.isPending}
            onClick={() => record(start)}
          >
            Start session
          </button>
        )}
        {session.status === "active" && (
          <button className={BUTTON} onClick={() => record(end)}>
            End session
          </button>
        )}
        <button
          className={BUTTON}
          onClick={() => {
            if (!window.confirm("Delete this session and its observations? Photos stay stored."))
              return;
            del.mutate(session.id, { onSuccess: () => navigate("/journal") });
          }}
        >
          Delete session
        </button>
      </header>
      {session.start_utc && (
        <p className="text-sm text-ink-dim">
          Started {formatDateTime(session.start_utc, timeZone)}
          {session.end_utc ? `, ended ${formatDateTime(session.end_utc, timeZone)}` : ""}
        </p>
      )}
      {error && (
        <p role="alert" className="text-sm text-red-400">
          {error.message}
        </p>
      )}
      {session.snapshot && <Snapshot s={session.snapshot} timeZone={timeZone} />}
      <ConditionsForm key={session.id} session={session} />

      <div className="flex items-center gap-3">
        <h3 className="text-lg font-semibold">Observations</h3>
        <button className={`${BUTTON} border-accent font-semibold`} onClick={() => setForm("new")}>
          Log an observation
        </button>
      </div>
      {form && (
        <ObservationForm
          sessionId={session.id}
          timeZone={timeZone}
          planned={form === "new" ? undefined : form}
          onDone={() => setForm(null)}
        />
      )}
      {session.observations.length === 0 && !form && (
        <p className="text-sm text-ink-dim">
          Nothing yet. Log an observation, or use “Add to plan” on the dashboard’s targets.
        </p>
      )}
      {[...planned, ...logged].map((o) => (
        <ObservationCard key={o.id} o={o} timeZone={timeZone} onLog={() => setForm(o)} />
      ))}
    </section>
  );
}

export function Snapshot({
  s,
  timeZone,
}: {
  s: NonNullable<SessionDetail["snapshot"]>;
  timeZone: string;
}) {
  const f = s.forecast?.summary;
  const dark = s.twilight.dark_window[0];
  return (
    <section
      aria-label="Snapshot at start"
      className="num grid grid-cols-1 gap-1 rounded-lg border border-panel-edge bg-panel p-4 text-sm sm:grid-cols-2"
    >
      <h3 className="col-span-full text-sm font-semibold text-ink-dim uppercase">
        At start ({formatTime(s.taken_at_utc, timeZone)})
      </h3>
      {s.after_the_night && s.computed_at_utc && (
        <p className="col-span-full text-xs text-ink-dim">
          Computed afterwards ({formatDateTime(s.computed_at_utc, timeZone)}) for the start time.
        </p>
      )}
      <p className="flex items-center gap-2">
        <DataClassBadge dataClass="derived" />
        Sun {s.sun.alt_deg.toFixed(1)}°
      </p>
      <p className="flex items-center gap-2">
        <DataClassBadge dataClass="derived" />
        Moon {s.moon.alt_deg.toFixed(1)}°, {s.moon.illumination_topocentric_pct.toFixed(0)}% lit (
        {s.moon.phase_name})
      </p>
      <p className="flex items-center gap-2">
        <DataClassBadge dataClass="derived" />
        {dark
          ? `Dark ${formatTime(dark.start_utc, timeZone)}–${formatTime(dark.end_utc, timeZone)}`
          : "No astronomical darkness"}
      </p>
      <p className="flex items-center gap-2">
        <DataClassBadge dataClass="derived" />
        {f?.available
          ? `Forecast cloud ${f.mean_cloud_dark_pct?.toFixed(0)}% in darkness (${f.model}${f.model_run_utc ? `, run ${formatDateTime(f.model_run_utc, "UTC")} UTC` : ""})`
          : `No forecast: ${f?.reason ?? s.forecast_absent_reason ?? "unavailable"}`}
      </p>
    </section>
  );
}
