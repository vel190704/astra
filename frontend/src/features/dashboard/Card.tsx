import type { ReactNode } from "react";
import type { SkyMeta } from "../../api/client";
import { DataClassBadge } from "../../components/DataClassBadge";

export function Card(props: {
  title: string;
  meta?: SkyMeta;
  className?: string;
  children: ReactNode;
}) {
  return (
    <section
      aria-label={props.title}
      className={`rounded-lg border border-panel-edge bg-panel p-5 ${props.className ?? ""}`}
    >
      <header className="mb-3 flex items-center gap-2">
        <h2 className="text-sm font-semibold tracking-wide text-ink-dim uppercase">
          {props.title}
        </h2>
        {props.meta && <DataClassBadge dataClass={props.meta.data_class} />}
      </header>
      {props.children}
      {props.meta && <MetaNote meta={props.meta} />}
    </section>
  );
}

/** Provenance line: ephemeris, refraction and the UT1 regime (ADR-012). */
export function MetaNote({ meta }: { meta: SkyMeta }) {
  const ut1 =
    meta.ut1_source === "iers-final"
      ? "UT1 measured"
      : meta.ut1_source === "iers-predicted"
        ? "UT1 predicted"
        : "UT1 extrapolated (beyond IERS predictions)";
  return (
    <p className="mt-3 text-[11px] text-ink-dim" title={meta.frame}>
      {meta.ephemeris} · refraction {meta.refraction} · {ut1} · IERS: measured to{" "}
      {meta.iers_data_date}, predicted to {meta.iers_predicted_until}
    </p>
  );
}

export function Loading({ what }: { what: string }) {
  return <p className="text-sm text-ink-dim">Loading {what}…</p>;
}

export function Failed({ what, error }: { what: string; error: Error }) {
  return (
    <p role="alert" className="text-sm text-red-400">
      Could not load {what}: {error.message}
    </p>
  );
}
