import { formatTime, nightDateChip } from "./format";

/** A local clock time, plus a date chip when it falls on another date than the evening
 * of the observing night (e.g. a morning rise or a daytime set). */
export function NightTime(props: {
  iso: string | null | undefined;
  timeZone: string;
  nightDate: string;
}) {
  const chip = nightDateChip(props.iso, props.timeZone, props.nightDate);
  return (
    <span className="whitespace-nowrap">
      {formatTime(props.iso, props.timeZone)}
      {chip && (
        <span className="ml-1.5 rounded bg-panel-edge px-1 py-px text-[10px] text-ink-dim">
          {chip}
        </span>
      )}
    </span>
  );
}
