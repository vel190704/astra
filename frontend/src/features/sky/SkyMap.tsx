import type { Quadtree } from "d3-quadtree";
import { useEffect, useMemo, useRef, useState } from "react";
import type { SkyMapData } from "../../api/client";
import { buildIndex, pick, type Hit } from "./hitTest";
import { makeProjection, zoomAt, type View } from "./projection";
import { draw, prepare, type Layers } from "./render";

declare global {
  interface Window {
    /** Frame-to-frame intervals (ms) recorded while ?fps=1 is on; read by perf tests. */
    __skymapFrames?: number[];
    /** Time spent drawing each frame (ms), same conditions. */
    __skymapDrawMs?: number[];
  }
}

export function SkyMap(props: {
  data: SkyMapData;
  layers: Layers;
  magLimit: number;
  showFps: boolean;
  onSelect: (hit: Hit | undefined) => void;
  selected?: Hit;
}) {
  const wrap = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const [view, setView] = useState<View>({ width: 600, height: 600, zoom: 1, panX: 0, panY: 0 });
  const [fps, setFps] = useState<number | null>(null);
  const index = useRef<Quadtree<Hit> | null>(null);
  const drag = useRef<{ x: number; y: number; moved: boolean } | null>(null);
  const prepared = useMemo(() => prepare(props.data), [props.data]);

  // Size the canvas to its container.
  useEffect(() => {
    const el = wrap.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(([entry]) => {
      if (!entry) return;
      const { width } = entry.contentRect;
      const height = Math.max(320, Math.min(width, window.innerHeight - 220));
      setView((v) => ({ ...v, width, height }));
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  // Draw once per animation frame after any change.
  const { data, layers, magLimit, selected, showFps } = props;
  useEffect(() => {
    const c = canvas.current;
    const ctx = c?.getContext("2d");
    if (!c || !ctx) return;
    const id = requestAnimationFrame((now) => {
      const dpr = window.devicePixelRatio || 1;
      if (c.width !== Math.round(view.width * dpr)) c.width = Math.round(view.width * dpr);
      if (c.height !== Math.round(view.height * dpr)) c.height = Math.round(view.height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const t0 = performance.now();
      const hits = draw(ctx, data, prepared, makeProjection(view), view.width, view.height, {
        layers,
        magLimit,
        zoom: view.zoom,
        selected,
      });
      index.current = buildIndex(hits);
      if (showFps) {
        (window.__skymapDrawMs ??= []).push(performance.now() - t0);
        const frames = (window.__skymapFrames ??= []);
        const last = lastFrame.current;
        if (last !== null) frames.push(now - last);
        lastFrame.current = now;
        if (frames.length % 15 === 0) {
          const recent = frames.slice(-30);
          setFps(1000 / (recent.reduce((a, b) => a + b, 0) / recent.length));
        }
      }
    });
    return () => cancelAnimationFrame(id);
  }, [data, prepared, view, layers, magLimit, selected, showFps]);
  const lastFrame = useRef<number | null>(null);

  const point = (e: { clientX: number; clientY: number }) => {
    const r = canvas.current?.getBoundingClientRect();
    return r ? { x: e.clientX - r.left, y: e.clientY - r.top } : { x: 0, y: 0 };
  };

  return (
    <div ref={wrap} className="relative w-full">
      <canvas
        ref={canvas}
        role="img"
        aria-label="Sky map"
        style={{ width: view.width, height: view.height, touchAction: "none" }}
        className="cursor-grab rounded-lg active:cursor-grabbing"
        onPointerDown={(e) => {
          drag.current = { ...point(e), moved: false };
          e.currentTarget.setPointerCapture?.(e.pointerId);
        }}
        onPointerMove={(e) => {
          const d = drag.current;
          if (!d) return;
          const { x, y } = point(e);
          if (Math.hypot(x - d.x, y - d.y) > 3) d.moved = true;
          setView((v) => ({ ...v, panX: v.panX + x - d.x, panY: v.panY + y - d.y }));
          drag.current = { x, y, moved: d.moved };
        }}
        onPointerUp={(e) => {
          const d = drag.current;
          drag.current = null;
          if (d && !d.moved && index.current) {
            const { x, y } = point(e);
            props.onSelect(pick(index.current, x, y));
          }
        }}
        onWheel={(e) => {
          const { x, y } = point(e);
          setView((v) => zoomAt(v, e.deltaY < 0 ? 1.15 : 1 / 1.15, x, y));
        }}
        onDoubleClick={() => setView((v) => ({ ...v, zoom: 1, panX: 0, panY: 0 }))}
      />
      {showFps && fps !== null && (
        <span className="num absolute top-2 right-2 rounded bg-night/80 px-2 py-0.5 text-xs text-accent">
          {fps.toFixed(0)} fps
        </span>
      )}
    </div>
  );
}
