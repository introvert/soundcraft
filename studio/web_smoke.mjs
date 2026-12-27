// Browser smoke test for the Studio UI. It starts nothing: run the server first, then
//   node studio/web_smoke.mjs [http://127.0.0.1:8765]
// Needs Playwright + Chromium (`npm i -g playwright && npx playwright install chromium`).
// Saves nothing to programs/. Exits non-zero on the first failed check or any console error.
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
let chromium;
try { ({ chromium } = require("playwright")); } catch {
  console.error("playwright not found: npm i -g playwright (and NODE_PATH to the global node_modules)"); process.exit(2);
}

const base = (process.argv[2] || process.env.STUDIO_URL || "http://127.0.0.1:8765").replace(/\/$/, "");
const results = [];
const problems = [];          // console errors and page errors, collected for the whole run

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
page.on("console", (m) => { if (m.type() === "error") problems.push(`console: ${m.text()}`); });
page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
page.on("dialog", (d) => d.accept());   // beforeunload etc.

async function check(name, fn) {
  try { await fn(); results.push(["ok", name]); console.log(`ok   ${name}`); }
  catch (e) { results.push(["FAIL", name]); console.log(`FAIL ${name}\n     ${String(e.message).split("\n")[0]}`); }
}
const eq = (a, b, what) => { if (a !== b) throw new Error(`${what}: expected ${JSON.stringify(b)}, got ${JSON.stringify(a)}`); };
const label0 = () => page.locator(".chord-card .chordlabel").first().textContent();
const tonic = () => page.locator("#s-key select").first().inputValue();
const waitLabel = (want) => page.waitForFunction((w) => document.querySelector(".chord-card .chordlabel")?.textContent === w, want, { timeout: 3000 });
const tabBtn = (name) => page.locator("#tabs button", { hasText: new RegExp(`^${name}`) });
async function tab(name) { await tabBtn(name).click(); }
async function confirmIfAsked() {         // the in-page <dialog> (discard changes?)
  if (await page.locator("#dlg[open]").count()) await page.locator("#dlgOk").click();
}

await check("loads with library and editor", async () => {
  await page.goto(base, { waitUntil: "networkidle" });
  await page.locator("#libBuiltin li").first().waitFor();
  await page.locator("#tabs").waitFor();
});

await check("pick a built-in theme", async () => {
  const li = page.locator("#libBuiltin li").first();
  const name = (await li.locator(".nm").textContent()).trim();
  await li.click(); await confirmIfAsked();
  await page.waitForFunction((n) => document.querySelector("#docTitle").textContent === n, name);
  if (!/built-in/.test(await page.locator("#docSource").textContent())) throw new Error("source badge is not built-in");
  eq(await page.locator("#docDirty").isHidden(), true, "clean after open");
});

await check("chord name sets a voicing", async () => {
  await tab("Harmony");
  const inp = page.locator(".chord-card input.chordname").first();
  await inp.fill("Am9"); await inp.press("Enter");
  await waitLabel("Am9");
  eq(await page.locator(".chord-card input.notes").first().inputValue(), "A2 E3 C4 G4 B4", "voicing");
  eq(await page.locator("#docDirty").isVisible(), true, "dirty after edit");
});

await check("typing a note list validates and is undoable", async () => {
  const list = page.locator(".chord-card input.notes").first();
  await list.fill("C3");                                   // one note: the server says 2–8
  await page.locator("#errors").waitFor({ state: "visible", timeout: 2000 });
  await list.fill("C3 E3 G3");
  await page.locator("#errors").waitFor({ state: "hidden", timeout: 2000 });
  await waitLabel("C");
  await page.waitForTimeout(700);
  await page.locator("#btnUndo").click();
  await waitLabel("Am9");
});

await check("change key moves tonic and chords", async () => {
  const t0 = Number(await tonic());
  await page.locator("#s-key button", { hasText: "+1" }).click();
  await waitLabel("A#m9");
  eq(Number(await tonic()), (t0 + 1) % 12, "tonic");
  await page.locator("#s-key button", { hasText: "−1" }).click();
  await waitLabel("Am9");
  eq(Number(await tonic()), t0, "tonic back");
});

await check("undo / redo buttons and keyboard", async () => {
  await page.locator("#btnUndo").click(); await waitLabel("A#m9");    // undo the −1
  await page.locator("#btnRedo").click(); await waitLabel("Am9");
  await page.locator("body").click({ position: { x: 5, y: 880 } });
  await page.keyboard.press("Control+z"); await waitLabel("A#m9");
  await page.keyboard.press("Control+Shift+z"); await waitLabel("Am9");
});

await check("every tab renders its section", async () => {
  const want = { Sound: "#s-identity", Harmony: "#s-chords", Layers: "#s-inst", Space: "#s-bands", Events: "#s-events", Arp: "#s-arp", Advanced: "#s-adv" };
  for (const [name, sel] of Object.entries(want)) {
    await tab(name);
    await page.locator(sel).waitFor({ timeout: 2000 });
  }
});

await check("tabs are an ARIA tablist", async () => {
  eq(await page.locator("#tabs").getAttribute("role"), "tablist", "role");
  eq(await tabBtn("Advanced").getAttribute("aria-selected"), "true", "selected tab");
});

await check("validation underlines the tab with the problem", async () => {
  await tab("Sound");
  const slug = page.locator("#s-identity input").nth(1);
  const good = await slug.inputValue();
  await slug.fill("X");
  await page.locator(".tab.bad", { hasText: "Sound" }).waitFor({ timeout: 3000 });
  if (await page.locator("#errors").isHidden()) throw new Error("errors box hidden");
  if (!(await page.locator("#btnSave").isDisabled())) throw new Error("save enabled with errors");
  await slug.fill(good);
  await page.locator(".tab.bad").waitFor({ state: "detached", timeout: 3000 });
});

await check("Advanced shows the program JSON", async () => {
  await tab("Advanced");
  await page.locator("#s-adv summary", { hasText: "Program JSON" }).click();
  const raw = page.locator("#s-adv details textarea");
  await page.waitForFunction(() => document.querySelector("#s-adv details textarea")?.value.length > 0);
  const prog = JSON.parse(await raw.inputValue());
  eq(prog.chords[0].notes.join(" "), "45 52 60 67 71", "JSON reflects the edit");
});

await check("Apply JSON refuses a program the editor can't show", async () => {
  const raw = page.locator("#s-adv details textarea");
  const prog = JSON.parse(await raw.inputValue()); delete prog.key; delete prog.chords;
  await raw.fill(JSON.stringify(prog));
  await page.locator("#s-adv button", { hasText: "Apply JSON" }).click();
  await page.waitForTimeout(300);
  await page.locator("#tabs").waitFor();
  await tab("Harmony"); await waitLabel("Am9");
});

await check("Enter in a dialog field confirms it", async () => {
  const before = await page.locator("#docTitle").textContent();
  await page.locator(".actions button", { hasText: "Duplicate" }).click();
  await page.locator("#dlg[open] input").first().press("Enter");
  await page.waitForFunction((b) => document.querySelector("#docTitle").textContent === `${b} copy`, before, { timeout: 2000 });
  eq(await page.locator("#dlg").getAttribute("open"), null, "dialog closed");
});

await check("no console or page errors", async () => {
  await page.waitForTimeout(500);
  if (problems.length) throw new Error(problems.join(" | "));
});

await browser.close();
const failed = results.filter(([s]) => s === "FAIL").length;
console.log(`\n${results.length - failed}/${results.length} checks passed`);
process.exit(failed ? 1 : 0);
