import { expect, test } from "@playwright/test";

const BASE = process.env.ASTRA_PERF_URL ?? "http://127.0.0.1:5174";

const stats = (xs: number[]) => {
  const s = [...xs].sort((a, b) => a - b);
  const q = (p: number) => s[Math.min(s.length - 1, Math.floor(p * s.length))] ?? NaN;
  return { n: s.length, median: q(0.5), p95: q(0.95), max: s[s.length - 1] ?? NaN };
};

test("sky map frame rate while panning and zooming", async ({ page }) => {
  await page.goto(`${BASE}/sky?fps=1`);
  const canvas = page.getByRole("img", { name: "Sky map" });
  await expect(canvas).toBeVisible({ timeout: 30_000 });
  await page.waitForTimeout(1500); // first map drawn
  const box = await canvas.boundingBox();
  if (!box) throw new Error("sky map canvas has no layout box");
  const cx = box.x + box.width / 2;
  const cy = box.y + box.height / 2;
  const stars = await page.evaluate(() => document.body.innerText.includes("Sky Explorer"));
  expect(stars).toBe(true);
  // Input is generated inside the page, one event per animation frame (~60 Hz), so the
  // measurement is not limited by Playwright's per-call round trip (~30 Hz).
  const phase = (kind: "pan" | "zoom", ms: number) =>
    page.evaluate(
      ({ kind, ms, cx, cy }) =>
        new Promise<{ frames: number[]; drawMs: number[] }>((resolve) => {
          const c = document.querySelector("canvas");
          if (!c) throw new Error("no canvas");
          window.__skymapFrames = [];
          window.__skymapDrawMs = [];
          const opts = { bubbles: true, pointerId: 1, isPrimary: true };
          if (kind === "pan")
            c.dispatchEvent(new PointerEvent("pointerdown", { ...opts, clientX: cx, clientY: cy }));
          const start = performance.now();
          let i = 0;
          const tick = () => {
            const a = i++ * 0.05;
            if (kind === "pan") {
              c.dispatchEvent(
                new PointerEvent("pointermove", {
                  ...opts,
                  clientX: cx + 150 * Math.cos(a),
                  clientY: cy + 150 * Math.sin(a),
                }),
              );
            } else {
              c.dispatchEvent(
                new WheelEvent("wheel", {
                  bubbles: true,
                  deltaY: i % 40 < 20 ? -60 : 60,
                  clientX: cx + 80,
                  clientY: cy - 40,
                }),
              );
            }
            if (performance.now() - start < ms) requestAnimationFrame(tick);
            else {
              if (kind === "pan")
                c.dispatchEvent(
                  new PointerEvent("pointerup", { ...opts, clientX: cx, clientY: cy }),
                );
              resolve({ frames: window.__skymapFrames ?? [], drawMs: window.__skymapDrawMs ?? [] });
            }
          };
          requestAnimationFrame(tick);
        }),
      { kind, ms, cx, cy },
    );

  for (const [kind, ms] of [
    ["pan", 6000],
    ["zoom", 4000],
  ] as const) {
    const { frames, drawMs } = await phase(kind, ms);
    const f = stats(frames.slice(1));
    const d = stats(drawMs);
    console.log(
      `${kind}: frames ${f.n}, median ${(1000 / f.median).toFixed(1)} fps, ` +
        `p95 frame ${f.p95.toFixed(1)} ms (${(1000 / f.p95).toFixed(1)} fps), max ${f.max.toFixed(1)} ms; ` +
        `draw median ${d.median.toFixed(2)} ms, p95 ${d.p95.toFixed(2)} ms, max ${d.max.toFixed(2)} ms`,
    );
    expect(f.n).toBeGreaterThan(100);
  }
});
