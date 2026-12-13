/** Provenance badge shown next to every scientific value (ADR-007). */
export type DataClass = "measured" | "catalogue" | "derived" | "simulated";

const INFO: Record<DataClass, { letter: string; title: string; tone: string }> = {
  measured: {
    letter: "M",
    title: "Measured: observed, by an instrument or by the observer",
    tone: "text-emerald-300",
  },
  catalogue: { letter: "C", title: "Catalogue: published reference value", tone: "text-sky-300" },
  derived: {
    letter: "D",
    title: "Derived: computed by ASTRA from ephemeris and models",
    tone: "text-accent",
  },
  simulated: { letter: "S", title: "Simulated: synthetic data, not real", tone: "text-amber-300" },
};

export function DataClassBadge({ dataClass }: { dataClass: DataClass }) {
  const info = INFO[dataClass];
  return (
    <span
      title={info.title}
      aria-label={`data class: ${dataClass}`}
      className={`inline-flex h-4 w-4 items-center justify-center rounded-sm border border-current text-[10px] font-semibold ${info.tone}`}
    >
      {info.letter}
    </span>
  );
}
