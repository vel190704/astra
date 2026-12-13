import { useId, useState } from "react";
import { useNavigate } from "react-router";
import type { SearchHit } from "../api/client";
import { useDebounced, useObjectSearch } from "../features/objects/useObjects";

const typeLabel = (t: string) => t.replaceAll("_", " ");

/** Search stars and deep-sky objects by name or designation ("M 42", "α Ori", "HIP 27989").
 * Opens the object page, or hands the hit to ``onSelect`` (the journal's target picker). */
export function SearchBox({
  onSelect,
  label = "Search objects",
  className = "relative px-3 pb-3",
}: {
  onSelect?: (hit: SearchHit) => void;
  label?: string;
  className?: string;
} = {}) {
  const [text, setText] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const query = useDebounced(text);
  const search = useObjectSearch(query);
  const navigate = useNavigate();
  const listId = `search-results-${useId()}`;
  const hits: SearchHit[] = query.trim() ? (search.data ?? []) : [];

  const go = (hit: SearchHit | undefined) => {
    if (!hit) return;
    if (onSelect) onSelect(hit);
    else navigate(`/objects/${hit.id}`);
    setOpen(false);
    setText("");
  };

  return (
    <div className={className}>
      <input
        type="search"
        role="combobox"
        aria-label={label}
        aria-expanded={open && hits.length > 0}
        aria-controls={`${listId}`}
        placeholder="Search: M42, Betelgeuse, α Ori…"
        value={text}
        onChange={(e) => {
          setText(e.target.value);
          setOpen(true);
          setActive(0);
        }}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown") setActive((a) => Math.min(a + 1, hits.length - 1));
          else if (e.key === "ArrowUp") setActive((a) => Math.max(a - 1, 0));
          else if (e.key === "Enter") go(hits[active]);
          else if (e.key === "Escape") setOpen(false);
        }}
        onBlur={() => setTimeout(() => setOpen(false), 150)}
        className="w-full rounded border border-panel-edge bg-night px-2 py-1.5 text-sm placeholder:text-ink-dim/70 focus:border-accent focus:outline-none"
      />
      {open && hits.length > 0 && (
        <ul
          id={listId}
          role="listbox"
          className="absolute right-3 left-3 z-10 mt-1 max-h-80 overflow-y-auto rounded border border-panel-edge bg-panel text-sm shadow-lg"
        >
          {hits.map((h, i) => (
            <li
              key={h.id}
              role="option"
              aria-selected={i === active}
              onMouseDown={() => go(h)}
              className={`cursor-pointer px-2 py-1.5 ${i === active ? "bg-night text-accent" : ""}`}
            >
              <span className="font-medium">{h.primary_name}</span>
              {h.matched_alias !== h.primary_name && (
                <span className="ml-1 text-ink-dim">({h.matched_alias})</span>
              )}
              <span className="num block text-xs text-ink-dim">
                {typeLabel(h.object_type)}
                {h.constellation ? ` · ${h.constellation}` : ""}
                {h.vmag !== null ? ` · V ${h.vmag.toFixed(1)}` : ""}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
