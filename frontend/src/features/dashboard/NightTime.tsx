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

/** The "Rise" cell for the observing night: "up at sunset" (with the earlier rise as a
 * tooltip) when the body is already up, "up" when it never sets, else the next rise. */
export function RiseTime(props: {
  upAtSunset: boolean;
  roseIso: string | null | undefined;
  riseIso: string | null | undefined;
  alwaysUp?: boolean;
  timeZone: string;
  nightDate: string;
}) {
  if (props.alwaysUp) return <span>up</span>;
  if (props.upAtSunset) {
    const rose = props.roseIso
      ? `Rose ${formatTime(props.roseIso, props.timeZone)}${
          nightDateChip(props.roseIso, props.timeZone, props.nightDate)
            ? ` (${nightDateChip(props.roseIso, props.timeZone, props.nightDate)})`
            : ""
        }`
      : "Already up at sunset";
    return (
      <span title={rose} className="whitespace-nowrap underline decoration-dotted">
        up at sunset
      </span>
    );
  }
  return <NightTime iso={props.riseIso} timeZone={props.timeZone} nightDate={props.nightDate} />;
}
