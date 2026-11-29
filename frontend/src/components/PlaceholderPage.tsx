interface Props {
  title: string;
  milestone: string;
}

export function PlaceholderPage({ title, milestone }: Props) {
  return (
    <section>
      <h1 className="text-2xl font-semibold">{title}</h1>
      <p className="mt-2 text-sm text-ink-dim">Planned for milestone {milestone}.</p>
    </section>
  );
}
