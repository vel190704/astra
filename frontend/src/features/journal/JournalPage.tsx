import { Link, useNavigate, useParams } from "react-router";
import { Failed, Loading } from "../dashboard/Card";
import { useSkySummary } from "../dashboard/useSky";
import { useLocations } from "../settings/useLocations";
import { BUTTON } from "./controls";
import { nightLabel } from "./journal";
import { SessionView } from "./SessionView";
import { useCreateSession, useSession, useSessions } from "./useJournal";

export function JournalPage() {
  const { sessionId } = useParams();
  const navigate = useNavigate();
  const sessions = useSessions();
  const locations = useLocations();
  const summary = useSkySummary(undefined); // tonight at the default location (M2 night rule)
  const detail = useSession(sessionId);
  const create = useCreateSession();
  const defaultLoc = locations.data?.find((l) => l.is_default);
  const tonight = summary.data?.data.night_date;
  const tonights = sessions.data?.find(
    (x) => x.night_date === tonight && x.location_id === defaultLoc?.id,
  );
  const tzOf = (locationId: string) =>
    locations.data?.find((l) => l.id === locationId)?.tz ?? "UTC";

  return (
    <section className="flex flex-col gap-5">
      <header>
        <h1 className="text-2xl font-semibold">Observation Journal</h1>
        <p className="mt-1 text-sm text-ink-dim">
          Sessions by night. Conditions are your own measurements; the start snapshot and optics are
          computed.
        </p>
      </header>
      <div className="flex flex-wrap items-center gap-3">
        {tonights ? (
          <Link
            to={`/journal/sessions/${tonights.id}`}
            className={`${BUTTON} flex items-center border-accent font-semibold`}
          >
            Tonight’s session ({tonights.status})
          </Link>
        ) : (
          <button
            className={`${BUTTON} border-accent font-semibold`}
            disabled={!tonight || create.isPending}
            onClick={() =>
              create.mutate(tonight, { onSuccess: (s) => navigate(`/journal/sessions/${s.id}`) })
            }
          >
            Plan tonight’s session
          </button>
        )}
        <Link to="/journal/history" className={`${BUTTON} flex items-center`}>
          History, compare and export
        </Link>
        {create.isError && (
          <span role="alert" className="text-sm text-red-400">
            {create.error.message}
          </span>
        )}
      </div>
      {sessions.isPending && <Loading what="sessions" />}
      {sessions.isError && <Failed what="sessions" error={sessions.error} />}
      {sessions.data && sessions.data.length > 0 && (
        <table className="num w-full text-left text-sm">
          <thead className="text-xs text-ink-dim">
            <tr>
              <th className="font-normal">Night</th>
              <th className="font-normal">Location</th>
              <th className="font-normal">Status</th>
              <th className="font-normal">Logged</th>
              <th className="font-normal">Planned</th>
            </tr>
          </thead>
          <tbody>
            {sessions.data.map((x) => (
              <tr
                key={x.id}
                aria-current={x.id === sessionId ? "true" : undefined}
                className="border-b border-panel-edge/50"
              >
                <td className="py-2">
                  <Link className="text-accent underline" to={`/journal/sessions/${x.id}`}>
                    {x.id === sessionId ? "▸ " : ""}
                    {nightLabel(x.night_date)}
                  </Link>
                </td>
                <td>{x.location_name}</td>
                <td>{x.status}</td>
                <td>{x.logged_count}</td>
                <td>{x.planned_count}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {sessionId && detail.isPending && <Loading what="session" />}
      {sessionId && detail.isError && <Failed what="session" error={detail.error} />}
      {detail.data && (
        <SessionView session={detail.data} timeZone={tzOf(detail.data.location_id)} />
      )}
    </section>
  );
}
