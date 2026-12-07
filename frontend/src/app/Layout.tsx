import { NavLink, Outlet } from "react-router";
import { NightOverlay } from "../components/NightMode";
import { useNightMode } from "../components/useNightMode";
import { SearchBox } from "../components/SearchBox";
import { NAV_ITEMS } from "./nav";

export function Layout() {
  const [night, setNight] = useNightMode();
  return (
    <div className="flex h-full">
      <aside className="flex w-60 shrink-0 flex-col border-r border-panel-edge bg-panel">
        <div className="px-5 py-5">
          <span className="text-lg font-semibold tracking-[0.3em] text-ink">ASTRA</span>
          <p className="mt-1 text-xs text-ink-dim">astronomical research platform</p>
        </div>
        <SearchBox />
        <nav aria-label="Main" className="flex flex-col gap-0.5 px-2">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === "/"}
              className={({ isActive }) =>
                [
                  "rounded-md px-3 py-2 text-sm transition-colors",
                  isActive
                    ? "bg-night text-accent"
                    : "text-ink-dim hover:bg-night/60 hover:text-ink",
                ].join(" ")
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
        <div className="mt-auto px-3 pb-4">
          <button
            aria-pressed={night}
            onClick={() => setNight(!night)}
            className={`w-full rounded px-3 py-1.5 text-xs ${night ? "bg-red-900/60 text-red-200" : "text-ink-dim hover:text-ink"}`}
          >
            Night mode {night ? "on" : "off"}
          </button>
        </div>
      </aside>
      <main className="min-w-0 flex-1 overflow-y-auto p-8">
        <Outlet />
      </main>
      <NightOverlay on={night} />
    </div>
  );
}
