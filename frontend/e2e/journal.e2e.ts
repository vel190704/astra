import { readFile } from "node:fs/promises";
import { expect, test, type Page } from "@playwright/test";

/** Journal flows, with night mode on (the red overlay must not block anything). These tests
 * write data: they run on the e2e database, recreated before every run (e2e_db.py).
 * Photos are synthetic fixtures (e2e/fixtures), not observations. */

const FIXTURES = new URL("./fixtures/", import.meta.url).pathname;

function watch(page: Page): string[] {
  const problems: string[] = [];
  page.on("console", (msg) => {
    if (msg.type() === "error") problems.push(`console: ${msg.text()}`);
  });
  return problems;
}

/** Local (Asia/Kolkata) date `days` before today, as YYYY-MM-DD. */
function chennaiDate(days: number): string {
  const d = new Date(Date.now() - days * 86_400_000);
  return d.toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });
}

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("astra.nightMode", "1"));
});

test("Log a past night in night mode: conditions, observation, photos", async ({ page }) => {
  const problems = watch(page);
  const night = chennaiDate(3); // a past night: logging needs no start, times are in the past
  const created = await page.request.post("/api/v1/sessions", { data: { night_date: night } });
  expect(created.status()).toBe(201);
  const { id } = (await created.json()) as { id: string };

  await page.goto(`/journal/sessions/${id}`);
  await expect(page.getByTestId("night-overlay")).toBeVisible();
  const conditions = page.getByRole("region", { name: "Conditions" });
  await conditions.getByRole("button", { name: "II", exact: true }).click();
  await expect(conditions.getByRole("button", { name: "✓ II" })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  await conditions
    .getByRole("group", { name: "Transparency" })
    .getByRole("button", { name: "4" })
    .click();
  await expect(conditions.getByRole("button", { name: "✓ 4" })).toBeVisible();

  await page.getByRole("button", { name: "Log an observation" }).click();
  const form = page.getByRole("form", { name: "Log observation" });
  await form.getByRole("combobox", { name: "Find a catalogue object" }).fill("M42");
  await page.getByRole("option", { name: /M42/ }).first().click();
  await form.getByLabel(/^Time/).fill(`${night}T21:30`);
  await form
    .getByRole("textbox", { name: "What I saw (personal visual notes)" })
    .fill("Trapezium, four stars.");
  await form.getByRole("textbox", { name: "Conclusions" }).fill("Try averted vision next time.");
  await form.getByRole("button", { name: "Save as logged" }).click();

  const card = page.getByRole("article", { name: "M42" });
  await expect(card).toContainText("Logged");
  await expect(card).toContainText("21:30");
  await expect(card.getByRole("region", { name: "Notes" })).toContainText("Trapezium, four stars.");
  await expect(card.getByRole("region", { name: "Conclusions" })).toContainText("averted vision");

  await card.getByLabel("Photo caption").fill("phone at the eyepiece");
  await card.locator('input[type="file"]').setInputFiles(`${FIXTURES}test-moon.heic`);
  // HEIC is shown through its JPEG display copy.
  const img = card.getByRole("img", { name: "phone at the eyepiece" });
  await expect(img).toBeVisible();
  expect(await img.evaluate((el: HTMLImageElement) => el.naturalWidth)).toBe(96);
  await card.locator('input[type="file"]').setInputFiles(`${FIXTURES}test-moon.jpg`);
  await expect(card.getByRole("img")).toHaveCount(2);
  await expect(card).toContainText("display only");
  expect(problems).toEqual([]);
});

test("Add to plan from the dashboard, then find it in tonight's session", async ({ page }) => {
  await page.goto("/");
  const solar = page.getByRole("region", { name: "Moon & planets" });
  const row = solar
    .getByRole("listitem")
    .filter({ hasText: /Moon|Jupiter|Saturn|Venus|Mars/ })
    .first();
  const name = (await row.getByRole("button").first().innerText()).split(/\s/)[1] ?? "";
  await row.getByRole("button", { name: "Add to plan" }).click();
  await expect(row.getByRole("button", { name: "✓ In plan" })).toBeVisible();

  await page.goto("/journal");
  await page.getByRole("link", { name: /Tonight’s session \(planned\)/ }).click();
  const card = page.getByRole("article").filter({ hasText: name }).first();
  await expect(card).toContainText("Planned");
  // Starting works only during the night itself (from local noon); in the morning the API
  // refuses with a reason, which the page shows.
  await page.getByRole("button", { name: "Start session" }).click();
  await expect(
    page
      .getByRole("region", { name: "Snapshot at start" })
      .or(page.getByRole("alert").filter({ hasText: "not now" })),
  ).toBeVisible();
});

test("History: filter, compare two nights, export CSV and PDF", async ({ page }) => {
  const problems = watch(page);
  const nights = [chennaiDate(11), chennaiDate(10)];
  const notes = ["Saturn: rings, Titan.", "Saturn: Cassini division at moments."];
  for (const [i, night] of nights.entries()) {
    const s = await page.request.post("/api/v1/sessions", { data: { night_date: night } });
    expect(s.status()).toBe(201);
    const { id } = (await s.json()) as { id: string };
    const o = await page.request.post("/api/v1/observations", {
      data: {
        session_id: id, body: "saturn", status: "logged",
        observed_at_utc: `${night}T16:30:00Z`, description: notes[i], conclusions: `Night ${i + 1}.`,
      }, // prettier-ignore
    });
    expect(o.status()).toBe(201);
  }

  await page.goto("/journal");
  await page.getByRole("link", { name: "History, compare and export" }).click();
  await page.getByLabel("Nights from").fill(nights[0] ?? "");
  await page.getByLabel("Nights to").fill(nights[1] ?? "");
  await page.getByRole("combobox", { name: "Object type" }).selectOption("planet");
  const rows = page.getByRole("checkbox", { name: /^Compare Saturn/ });
  await expect(rows).toHaveCount(2);

  const csv = page.waitForEvent("download");
  await page.getByRole("link", { name: "Export CSV" }).click();
  const csvText = await readFile(await (await csv).path(), "utf8");
  expect(csvText).toContain("# ASTRA observation export");
  expect(csvText).toContain("Cassini division");
  const pdf = page.waitForEvent("download");
  await page.getByRole("link", { name: "Export PDF" }).click();
  const pdfFile = await (await pdf).path();
  expect((await readFile(pdfFile)).subarray(0, 4).toString()).toBe("%PDF");

  await rows.nth(0).check();
  await rows.nth(1).check();
  await page.getByRole("link", { name: "Compare the two selected" }).click();
  const a = page.getByRole("article", { name: "Observation A" });
  const b = page.getByRole("article", { name: "Observation B" });
  await expect(a.getByRole("region", { name: "What I saw" })).toContainText(/Saturn:/);
  await expect(b.getByRole("region", { name: "What I saw" })).toContainText(/Saturn:/);
  await expect(a.getByRole("region", { name: "Snapshot at start" })).toHaveCount(0);
  await expect(page.getByLabel("data class: measured")).toHaveCount(8);
  expect(problems).toEqual([]);
});
