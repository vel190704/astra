import { useState } from "react";
import type { ObservationRead } from "../../api/client";
import { DataClassBadge } from "../../components/DataClassBadge";
import { formatDateTime } from "../dashboard/format";
import { BUTTON } from "./controls";
import { useDeleteObservation, useRemoveMedia, useUploadMedia } from "./useJournal";

const ACCEPT = "image/jpeg,image/png,image/heic,image/heif,.heic,.heif";

/** Photos to show: display copies, plus raw uploads a browser can show (not HEIC). */
function gallery(o: ObservationRead) {
  const copies = new Set(o.media.map((m) => m.blob.derived_from_sha256).filter(Boolean));
  return o.media.filter((m) =>
    m.role === "display" ? true : !copies.has(m.blob.sha256) && m.blob.mime !== "image/heic",
  );
}

export function ObservationCard({
  o,
  timeZone,
  onLog,
}: {
  o: ObservationRead;
  timeZone: string;
  onLog: () => void;
}) {
  const upload = useUploadMedia();
  const remove = useRemoveMedia();
  const del = useDeleteObservation();
  const [caption, setCaption] = useState("");
  const raws = new Map(o.media.filter((m) => m.role === "raw").map((m) => [m.blob.sha256, m]));
  return (
    <article
      aria-label={o.target.name}
      className="flex flex-col gap-2 rounded-lg border border-panel-edge bg-panel p-4"
    >
      <header className="flex flex-wrap items-center gap-3">
        <h4 className="text-lg font-semibold">{o.target.name}</h4>
        <span className="rounded border border-current px-2 text-xs uppercase">
          {o.status === "logged" ? "Logged" : "Planned"}
        </span>
        <span className="text-sm text-ink-dim">
          {o.kind}
          {o.observed_at_utc ? ` · ${formatDateTime(o.observed_at_utc, timeZone)}` : ""}
        </span>
      </header>
      {o.optics && (
        <p className="num flex items-center gap-2 text-sm">
          <DataClassBadge dataClass="derived" />
          {o.optics.label}
          {o.optics.magnification != null &&
            ` · ${o.optics.magnification.toFixed(0)}× · exit pupil ${o.optics.exit_pupil_mm?.toFixed(1)} mm`}
          {o.optics.image_scale_arcsec_per_px != null &&
            ` · ${o.optics.image_scale_arcsec_per_px.toFixed(2)}″/px`}
        </p>
      )}
      {o.description && (
        <section aria-label="Notes">
          <h5 className="text-xs text-ink-dim uppercase">What I saw</h5>
          <p className="whitespace-pre-wrap">{o.description}</p>
        </section>
      )}
      {o.conclusions && (
        <section aria-label="Conclusions">
          <h5 className="text-xs text-ink-dim uppercase">Conclusions</h5>
          <p className="whitespace-pre-wrap">{o.conclusions}</p>
        </section>
      )}
      {o.media.length > 0 && (
        <ul className="flex flex-wrap gap-3">
          {gallery(o).map((m) => {
            const original = m.blob.derived_from_sha256 ? raws.get(m.blob.derived_from_sha256) : m;
            return (
              <li key={m.id} className="flex flex-col gap-1 text-xs">
                <img
                  src={m.blob.url}
                  alt={m.caption || o.target.name}
                  className="h-32 rounded object-cover"
                />
                <span>
                  {m.caption} <span className="text-ink-dim">(display only)</span>
                </span>
                {original && (
                  <button
                    type="button"
                    className={BUTTON}
                    onClick={() => remove.mutate({ id: o.id, mediaId: original.id })}
                  >
                    Remove photo
                  </button>
                )}
              </li>
            );
          })}
        </ul>
      )}
      <div className="flex flex-wrap items-end gap-3">
        {o.status === "planned" && (
          <button type="button" className={`${BUTTON} border-accent font-semibold`} onClick={onLog}>
            Log it
          </button>
        )}
        <label className={`${BUTTON} flex cursor-pointer items-center`}>
          Add photo
          <input
            type="file"
            accept={ACCEPT}
            className="sr-only"
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file)
                upload.mutate({ id: o.id, file, caption }, { onSuccess: () => setCaption("") });
              e.target.value = "";
            }}
          />
        </label>
        <input
          aria-label="Photo caption"
          placeholder="caption"
          value={caption}
          onChange={(e) => setCaption(e.target.value)}
          className="min-h-12 rounded border border-panel-edge bg-night px-3"
        />
        <button
          type="button"
          className={BUTTON}
          onClick={() => window.confirm(`Delete this ${o.target.name} entry?`) && del.mutate(o.id)}
        >
          Delete
        </button>
      </div>
      {(upload.isError || remove.isError) && (
        <p role="alert" className="text-sm text-red-400">
          {(upload.error ?? remove.error)?.message}
        </p>
      )}
    </article>
  );
}
