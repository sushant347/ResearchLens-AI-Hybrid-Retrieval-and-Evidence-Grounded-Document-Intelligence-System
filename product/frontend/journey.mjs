import { chromium } from "playwright-core";
import { mkdir, readFile } from "node:fs/promises";
import assert from "node:assert/strict";
const url = "http://127.0.0.1:8766";
const dest = process.env.RESEARCHLENS_SCREENSHOTS || "../../artifacts/week10/screenshots";
await mkdir(dest, { recursive: true });
const browser = await chromium.launch({ channel: "chrome", headless: true });
const recording = !!process.env.RECORD_DEMO;
const pause = async (ms) => {
  if (recording) await page.waitForTimeout(ms);
};
const size = { width: 1440, height: 920 };
const page = await browser.newPage({
  viewport: size,
  permissions: ["clipboard-read", "clipboard-write"],
  ...(recording ? { recordVideo: { dir: dest, size } } : {}),
});
const click = (name) =>
  page.getByRole("button", { name, exact: true }).last().click();
const snap = async (name) => {
  await page.screenshot({ path: dest + "/" + name + ".png", fullPage: true });
  await pause(14500);
};
const issues = [];
const external = [];
page.on("request", (r) => {
  if (/^https?:/.test(r.url()) && new URL(r.url()).origin !== url)
    external.push(new URL(r.url()).origin);
});
page.on("pageerror", (e) => issues.push(String(e)));
page.on("console", (msg) => {
  if (msg.type() === "error") console.log(msg.text());
});
const query = async (text) => {
  await page.getByLabel("Search query").fill(text);
  await click("Find passages");
};
try {
  await page.goto(url);
  await page.getByText(/unencrypted/).waitFor();
  await snap("onboarding");
  await pause(7000);
  await click("Create collection");
  await page
    .getByRole("textbox", { name: "Name", exact: true })
    .fill("Field research");
  await pause(4500);
  await click("Create");
  await page.getByText("No documents yet").waitFor();
  await snap("collection");
  const t = Date.now();
  await page
    .getByLabel("Upload documents")
    .setInputFiles(
      ["lumen.txt", "northwind.docx", "echo.pdf"].map(
        (f) => "../../data/week08_dev/" + f,
      ),
    );
  await page
    .getByText("Ready to search", { exact: true })
    .waitFor({ timeout: 180000 });
  console.log("Upload through ready ms", Date.now() - t);
  await pause(7000);
  await query("Who owns the Lumen relay?");
  await pause(7000);
  await page.locator(".card").first().click();
  await page.locator("mark").waitFor();
  assert.match(await page.locator("mark").innerText(), /Joan Reed/);
  await snap("context");
  await page.keyboard.press("Escape");
  await page.locator("mark").waitFor({ state: "detached" });
  await page.locator(".card").first().focus();
  await page.keyboard.press("Enter");
  await page.locator("mark").waitFor();
  await click("Copy");
  await page.getByText("Copied", { exact: true }).waitFor();
  assert.match(
    await page.evaluate(() => navigator.clipboard.readText()),
    /lumen.txt/,
  );
  await page.getByText("Citation details").click();
  await pause(9500);
  await click("Save excerpt");
  await page.getByText("Unsave", { exact: true }).waitFor();
  await pause(6000);
  await page.getByLabel("Type", { exact: true }).selectOption("pdf");
  await query("Who owns the Echo pump?");
  await page.locator(".card").first().click();
  await page.getByText("Preview PDF page 1").click();
  await page.locator("img").evaluate((img) => img.decode());
  await snap("pdf");
  await page.getByLabel("Type", { exact: true }).selectOption("docx");
  await query("Who installed the Northwind relay?");
  await page.locator(".card").first().click();
  await page.locator("mark").waitFor();
  await snap("docx");
  await page.reload();
  await page.getByRole("button", { name: /Saved 1/ }).click();
  await pause(6500);
  await page.getByRole("checkbox").check();
  const pending = page.waitForEvent("download");
  await click("Export JSON (1)");
  const file = await pending;
  const report = JSON.parse(await readFile(await file.path(), "utf8"));
  assert.equal(report.citations[0].filename, "lumen.txt");
  await snap("saved");
  await click("Search");
  await pause(6500);
  await query("Who painted the Lumen relay?");
  await page.locator(".card").first().waitFor();
  assert.match(await page.locator(".notice").innerText(), /without answering/);
  await snap("related");
  await query("zygomorphicnebulaxxx");
  await page.getByText("No passages met these search settings").waitFor();
  await snap("no-match");
  await pause(6000);
  await page.setViewportSize({ width: 390, height: 844 });
  await query("Who owns the Echo pump?");
  await page.locator(".card").first().click();
  await page.locator("mark").waitFor();
  await snap("mobile");
  assert.equal(
    await page.evaluate(() => document.documentElement.scrollWidth),
    390,
  );
  if (!recording) {
    await click("Close context");
    await page.setViewportSize(size);
    const upload = page.getByLabel("Upload documents");
    await upload.setInputFiles("../../data/week08_dev/lumen.txt");
    await page.getByText(/Duplicate content skipped/).waitFor();
    await upload.setInputFiles("../../data/week08_dev/topaz.docx");
    await page
      .getByText("Ready to search", { exact: true })
      .waitFor({ timeout: 90000 });
    await page.getByRole("button", { name: /Saved 1/ }).click();
    await click("Remove stale bookmark");
    await page.getByRole("button", { name: /Saved 0/ }).waitFor();
    await click("Reindex sources");
    await click("Stop indexing");
    await page.getByText(/previous index is still available/).waitFor();
    await snap("recovery");
    await click("Search");
    await query("Who owns the Lumen relay?");
    await page.locator(".card").first().waitFor();
    await page.setViewportSize({ width: 720, height: 460 });
    assert.equal(
      await page.evaluate(() => document.documentElement.scrollWidth),
      720,
    );
  }
  assert.deepEqual(external, []);
  assert.deepEqual(issues, []);
  console.log("Browser journey passed");
} catch (e) {
  await snap("failure");
  console.log((await page.locator("body").innerText()).slice(0, 500), issues);
  throw e;
} finally {
  await page.context().close();
  if (recording) await page.video().saveAs(dest + "/walkthrough.webm");
  await browser.close();
}
