import { test, expect } from "@playwright/test";
test("real simulator, evidence, and role boundaries", async ({ page }) => {
  const dir = "../benchmark/results/";
  await page.goto("/");
  await page.getByLabel("Access token").fill(process.env.FR_API_TOKEN!);
  await page.getByText("Connect →").click();
  await expect(page.getByText("Eligible samples")).toBeVisible({
    timeout: 30000,
  });
  await page.screenshot({ path: dir + "overview.png", fullPage: true });
  await page.getByRole("link", { name: "Incidents" }).click();
  await page.locator(".entry").filter({ hasText: "contract" }).first().click();
  await expect(page.locator(".path").first()).toBeVisible();
  const downloaded = page.waitForEvent("download");
  await page.getByText("Export evidence").click();
  await (await downloaded).saveAs(dir + "browser.zip");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({ path: dir + "incident.png" });
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await page.getByRole("link", { name: "Runs" }).click();
  await page.getByLabel("Kind").selectOption("baseline");
  await page.getByText("Queue run").click();
  await expect(page.locator("tbody tr").first()).toContainText("baseline");
  await expect(page.locator("tbody tr").first()).toContainText("completed", {
    timeout: 300000,
  });
  await page.getByRole("link", { name: "Baselines" }).click();
  page.on("dialog", (d) => d.accept());
  await page.getByText("Create draft").click();
  await page.getByRole("button", { name: "approve", exact: true }).click();
  await expect(page.getByText("superseded")).toBeVisible();
  await page.getByRole("link", { name: "Runs" }).click();
  await page.getByLabel("Kind").selectOption("release");
  await page.getByLabel("Scenario").selectOption("missing");
  await page.getByText("Queue run").click();
  await expect(page.locator("tbody tr").first()).toContainText("release");
  await expect(page.locator("tbody tr").first()).toContainText("completed", {
    timeout: 300000,
  });
  await page.getByRole("link", { name: "Comparisons" }).click();
  await page.getByLabel("Approved baseline").selectOption({ index: 1 });
  await page.getByLabel("Graph").selectOption({ index: 1 });
  await page.getByRole("button", { name: "Compare", exact: true }).click();
  await expect(
    page.getByText("critical/invoice/contract/1/required"),
  ).toBeVisible();
  await page.getByText("Sign out").click();
  await page.getByLabel("Access token").fill(process.env.FR_VIEWER!);
  await page.getByText("Connect →").click();
  await expect(page.getByText("viewer")).toBeVisible();
  await page.getByRole("link", { name: "Runs" }).click();
  await expect(page.getByText("Queue run")).toHaveCount(0);
  await page.getByText("Sign out").click();
  await page.getByLabel("Access token").fill("invalid");
  await page.getByText("Connect →").click();
  await expect(page.getByRole("alert")).toBeVisible();
});
