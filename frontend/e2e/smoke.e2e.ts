import { expect, test, type Page } from "@playwright/test";

/** Fail a test on any console error or failed API call. */
function watch(page: Page): string[] {
  const problems: string[] = [];
  page.on("console", (msg) => {
    if (msg.type() === "error") problems.push(`console: ${msg.text()}`);
  });
  page.on("response", (resp) => {
    if (resp.url().includes("/api/") && resp.status() >= 400) {
      problems.push(`${resp.status()} ${resp.url()}`);
    }
  });
  return problems;
}

test("Dashboard shows tonight, the planets and ranked targets", async ({ page }) => {
  const problems = watch(page);
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1, name: "Dashboard" })).toBeVisible();
  await expect(page.getByRole("region", { name: "Location" })).toContainText("Chennai");
  await expect(page.getByRole("region", { name: /Sun & twilight/ })).toBeVisible();
  await expect(page.getByRole("region", { name: "Moon" })).toContainText("geocentric");
  await expect(page.getByRole("region", { name: /Planets/ })).toContainText("jupiter");
  const targets = page.getByRole("region", { name: "Tonight's targets" });
  await expect(targets.getByRole("listitem").first()).toBeVisible({ timeout: 30_000 });
  await targets.getByRole("listitem").first().getByRole("button").click();
  await expect(targets.getByText("Geometry (where it is)")).toBeVisible();
  await expect(page.getByRole("region", { name: "Clouds tonight" })).toContainText("no forecast");
  expect(problems).toEqual([]);
});

test("Sky Explorer draws the map and moves in time", async ({ page }) => {
  const problems = watch(page);
  await page.goto("/sky");
  await expect(page.getByRole("heading", { level: 1, name: "Sky Explorer" })).toBeVisible();
  const map = page.getByRole("img", { name: "Sky map" });
  await expect(map).toBeVisible({ timeout: 30_000 });
  await page.getByRole("slider", { name: "Time offset" }).fill("6");
  await expect(page.getByText(/\(\+1 h\)/)).toBeVisible();
  const box = await map.boundingBox();
  if (!box) throw new Error("no map box");
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
  await expect(page.getByRole("region", { name: "Selection" })).toBeVisible();
  expect(problems).toEqual([]);
});

test("Search opens an object page with its altitude chart", async ({ page }) => {
  const problems = watch(page);
  await page.goto("/");
  await page.getByRole("combobox", { name: "Search objects" }).fill("M 42");
  await page.getByRole("option").first().click();
  await expect(page.getByRole("heading", { level: 1, name: "M42" })).toBeVisible();
  await expect(page.getByRole("region", { name: "Properties" })).toContainText("ICRS");
  await expect(page.getByRole("img", { name: "altitude over the night" })).toBeVisible({
    timeout: 30_000,
  });
  expect(problems).toEqual([]);
});

test("Settings lists the default location and the equipment forms", async ({ page }) => {
  const problems = watch(page);
  await page.goto("/settings");
  await expect(page.getByRole("heading", { level: 1, name: "Settings" })).toBeVisible();
  await expect(page.getByRole("cell", { name: /Chennai/ })).toBeVisible();
  await expect(page.getByRole("heading", { level: 2, name: "Equipment" })).toBeVisible();
  await expect(page.getByRole("form", { name: "Add telescopes" })).toBeVisible();
  expect(problems).toEqual([]);
});

// Writes data: safe because e2e runs on its own fresh database (backend/scripts/e2e_db.py).
test("Equipment added in Settings scores tonight's targets", async ({ page }) => {
  const problems = watch(page);
  await page.goto("/settings");
  const scopes = page.getByRole("form", { name: "Add telescopes" });
  await scopes.getByRole("textbox", { name: /^Name/ }).fill("E2E 150/1200");
  await scopes.getByRole("combobox").selectOption("reflector");
  await scopes.getByRole("textbox", { name: /^Aperture/ }).fill("150");
  await scopes.getByRole("textbox", { name: /^Focal length/ }).fill("1200");
  await scopes.getByRole("button", { name: "Add" }).click();
  const eyepieces = page.getByRole("form", { name: "Add eyepieces" });
  await eyepieces.getByRole("textbox", { name: /^Name/ }).fill("E2E 25 mm");
  await eyepieces.getByRole("textbox", { name: /^Focal length/ }).fill("25");
  await eyepieces.getByRole("textbox", { name: /^Apparent field/ }).fill("50");
  await eyepieces.getByRole("button", { name: "Add" }).click();
  const optics = page.getByRole("region", { name: "Computed optics" });
  await expect(optics.getByRole("row", { name: /E2E 150\/1200 \+ E2E 25 mm/ })).toContainText(
    "48×",
  );

  await page.goto("/");
  const card = page.getByRole("region", { name: "Tonight's targets" });
  await card.getByRole("combobox", { name: "My equipment" }).selectOption({ index: 1 });
  await expect(card).toContainText("48×, exit pupil 3.1 mm");
  await expect(page).toHaveURL(/telescope=.*&eyepiece=/);
  expect(problems).toEqual([]);
});

for (const [path, name] of [
  ["/journal", "Observation Journal"],
  ["/imaging", "Image Observatory"],
  ["/stellar-lab", "Stellar Lab"],
  ["/datasets", "Research Data Hub"],
] as const) {
  test(`${name} placeholder loads`, async ({ page }) => {
    const problems = watch(page);
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1, name })).toBeVisible();
    expect(problems).toEqual([]);
  });
}
