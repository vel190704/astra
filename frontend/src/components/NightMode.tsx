/** Red overlay for night mode (see useNightMode). */
export function NightOverlay({ on }: { on: boolean }) {
  if (!on) return null;
  return (
    <div
      aria-hidden="true"
      data-testid="night-overlay"
      className="pointer-events-none fixed inset-0 z-50 bg-[#ff2a1a] mix-blend-multiply"
    />
  );
}
