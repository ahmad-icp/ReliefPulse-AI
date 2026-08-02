import { expect, test } from "@playwright/test";

test("report submission, coordinator verification, matching, and public tracking", async ({ page }) => {
  const marker = `E2E household ${Date.now()}`;
  await page.goto("/request");
  await page.getByLabel("Household head").fill("Amina Test");
  await page.getByLabel("Contact person").fill("Amina Test");
  await page.getByLabel("Phone number").fill("+92 300 555 0101");
  await page.getByLabel("Household size").fill("5");
  await page.getByLabel("Children, elderly, or medically vulnerable").fill("1");
  await page.getByLabel("Primary need").selectOption("Water");
  await page.getByLabel("District").fill("Sindh");
  await page.getByLabel("Village / locality").fill("E2E Village");
  await page.getByLabel("Specific assistance needed").fill("Five clean water kits");
  await page.getByLabel("Situation summary").fill(`${marker}: clean water required after flood`);
  await page.getByRole("button", { name: "Submit relief request" }).click();
  await expect(page.getByRole("heading", { name: "Request received" })).toBeVisible();
  const trackingCode = await page.getByLabel("Tracking code").inputValue();
  expect(trackingCode).toMatch(/^RP-/);

  await page.goto("/operations");
  await page.getByLabel("Password").fill("ReliefPulseDev!2026");
  await page.getByRole("button", { name: "Sign in securely" }).click();
  await page.getByText(marker).click();
  await expect(page.getByRole("heading", { name: "Review household request" })).toBeVisible();
  await page.getByRole("button", { name: "Verify case" }).click();
  await expect(page.getByText(/VERIFIED/).first()).toBeVisible();
  await expect(page.getByText("Explainable urgency recommendation")).toBeVisible();
  await page.getByRole("button", { name: "Find eligible resources" }).click();
  await expect(page.getByRole("button", { name: "Approve assignment" })).toBeVisible();

  await page.goto(`/status?code=${trackingCode}`);
  await page.getByRole("button", { name: "Check status" }).click();
  await expect(page.getByText(/MATCHED/)).toBeVisible();
  await expect(page.getByText("Amina Test")).toHaveCount(0);
  await expect(page.getByText("+92 300 555 0101")).toHaveCount(0);
});
