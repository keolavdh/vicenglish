// Browser tests: every child screen fits one screen with no overflow and no console errors,
// every grown-up route renders, the parent gate works, and nothing loads from another site.
//
// Usage: node tests/browser.mjs [--base http://localhost:8123/] [--quick]
// Needs Playwright (npm i -D playwright && npx playwright install chromium).
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
let chromium;
try { ({ chromium } = require("playwright")); } catch {
  ({ chromium } = require(path.join(process.execPath, "../../lib/node_modules/playwright")));
}

const args = process.argv.slice(2);
const base = (args[args.indexOf("--base") + 1] && args.includes("--base")) ? args[args.indexOf("--base") + 1] : "http://localhost:8123/";
const quick = args.includes("--quick");
const childAll = args.includes("--all-lessons");
const here = path.dirname(fileURLToPath(import.meta.url));
const cat = JSON.parse(readFileSync(path.join(here, "../site/data/catalogue.json"), "utf8"));

const SIZES = { "ipad-landscape": { width: 1180, height: 820 }, "ipad-portrait": { width: 820, height: 1180 }, phone: { width: 390, height: 844 } };
const failures = [];
const warnings = [];
let screens = 0;
let minScale = 1;

function fail(msg) { failures.push(msg); if (failures.length < 40) console.log("FAIL", msg); }

async function newPage(browser, size) {
  const ctx = await browser.newContext({ viewport: SIZES[size] });
  const page = await ctx.newPage();
  page._errors = [];
  page.on("console", (m) => { if (m.type() === "error") page._errors.push(m.text()); });
  page.on("pageerror", (e) => page._errors.push(String(e)));
  page.on("request", (r) => { if (!r.url().startsWith(base) && !r.url().startsWith("data:")) page._errors.push(`external request: ${r.url()}`); });
  // Speech is not available in headless runs; stub it so read-aloud paths still execute.
  await page.addInitScript(() => {
    window.__spoken = [];
    class U { constructor(t) { this.text = t; } }
    window.SpeechSynthesisUtterance = U;
    Object.defineProperty(window, "speechSynthesis", { value: { speak: (u) => { window.__spoken.push({ text: u.text, lang: u.lang }); }, cancel() {}, getVoices: () => [], addEventListener() {} }, configurable: true });
  });
  return page;
}

async function settle(page) {
  await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
}

async function nav(page, hash) {
  if (!page.url().startsWith(base)) await page.goto(base + hash);
  else await page.evaluate((h) => { location.hash = h; }, hash);
}

async function checkScreen(page, label) {
  screens++;
  await settle(page);
  const r = await page.evaluate(() => {
    const doc = document.scrollingElement;
    const fit = document.querySelector(".fit");
    const inner = document.querySelector(".fit-inner");
    const out = { docOverflow: doc.scrollHeight - window.innerHeight, docOverflowX: doc.scrollWidth - window.innerWidth };
    if (fit && inner) {
      const a = fit.getBoundingClientRect(), b = inner.getBoundingClientRect();
      out.inner = { top: b.top - a.top, bottom: a.bottom - b.bottom, left: b.left - a.left, right: a.right - b.right };
      const m = /scale\(([\d.]+)\)/.exec(inner.style.transform || "");
      out.scale = m ? Number(m[1]) : 1;
    }
    const small = [...document.querySelectorAll(".child-shell button, .child-shell a.btn, .child-shell a.tile, .child-shell .choice")]
      .filter((el) => el.offsetParent !== null && !el.closest(".attrib") && !el.closest(".hint"))
      .map((el) => { const r = el.getBoundingClientRect(); return { w: r.width, h: r.height, t: el.textContent.trim().slice(0, 20) }; })
      .filter((x) => x.h < 44 || x.w < 44);
    out.small = small;
    return out;
  });
  if (r.docOverflow > 1 || r.docOverflowX > 1) fail(`${label}: page scrolls (${r.docOverflow}px down, ${r.docOverflowX}px across)`);
  if (r.inner && (r.inner.top < -1 || r.inner.bottom < -1 || r.inner.left < -1 || r.inner.right < -1)) fail(`${label}: content does not fit (${JSON.stringify(r.inner)})`);
  if (r.scale !== undefined) { minScale = Math.min(minScale, r.scale); if (r.scale < 0.55) warnings.push(`${label}: scaled to ${r.scale.toFixed(2)}`); }
  if (r.small.length) warnings.push(`${label}: small tap targets ${JSON.stringify(r.small.slice(0, 3))}`);
  if (page._errors.length) { fail(`${label}: ${page._errors.join(" | ")}`); page._errors.length = 0; }
}

async function answer(page) {
  // Pick an answer on auto-marked screens so Check can be pressed.
  const choice = await page.$(".card .choice:not([disabled])");
  if (choice) { await choice.click(); return true; }
  const tiles = await page.$$(".card .gp-tiles button.gp:not([disabled])");
  const slots = await page.$$(".card .slots .slot");
  if (slots.length && tiles.length) {
    for (let k = 0; k < slots.length; k++) {
      const t = await page.$(".card .gp-tiles button.gp:not([disabled])");
      if (!t) break;
      await t.click();
    }
    return true;
  }
  return false;
}

async function walk(page, hash, label) {
  await nav(page, hash);
  try { await page.waitForSelector(".card", { timeout: 8000 }); }
  catch { fail(`${label}: did not open (${page.url()})`); await page.screenshot({ path: "/tmp/fail0.png" }); return; }
  for (let guard = 0; guard < 80; guard++) {
    const title = await page.textContent(".c-head .title");
    if ((await page.textContent(".card")).includes("[object ")) fail(`${label} ${title}: shows [object ...] text`);
    await checkScreen(page, `${label} ${title}`);
    const btn = await page.$(".c-foot .btn.primary");
    const txt = (await btn.textContent()).trim();
    if (txt === "Check") {
      await answer(page);
      await page.waitForTimeout(10);
      if (await btn.isDisabled()) { fail(`${label} ${title}: could not answer`); return; }
      await btn.click();
      await checkScreen(page, `${label} ${title} (checked)`);
      const fb = await page.textContent(".feedback");
      if (!/Well done|Not this time/.test(fb)) fail(`${label} ${title}: no feedback after Check`);
      // one try only: options locked
      const open = await page.$$(".card .choice:not([disabled])");
      if (open.length) fail(`${label} ${title}: options still open after Check`);
      await btn.click();
    } else if (txt.includes("Finish")) {
      await btn.click();
      await page.waitForSelector(".tiles");
      return;
    } else {
      // reveal-type screens: press the reveal button once to check its screen too
      const reveal = await page.$(".card .btn.primary");
      if (reveal) { await reveal.click(); await checkScreen(page, `${label} ${title} (revealed)`); }
      await btn.click();
    }
    try { await page.waitForSelector(".card", { timeout: 5000 }); }
    catch { fail(`${label}: screen did not load after ${title} (${page.url()})`); await page.screenshot({ path: "/tmp/fail.png" }); return; }
  }
  fail(`${label}: never reached the end`);
}

// Welcome page: shown on first load, a level tile opens that level's home, "Change level" comes back,
// and "Clear everything" in Settings returns to it.
async function testWelcome(browser) {
  for (const size of Object.keys(SIZES)) {
    const page = await newPage(browser, size);
    await page.goto(base);
    await page.waitForSelector(".welcome .level-tile");
    await checkScreen(page, `${size} welcome`);
    const ids = await page.$$eval(".level-tile", (els) => els.map((e) => e.dataset.level));
    const want = cat.levels.filter((l) => cat.sequences.some((s) => s.levels.includes(l.id))).map((l) => l.id);
    if (ids.join() !== want.join()) fail(`welcome: levels ${ids} but expected ${want}`);
    const pick = ids.includes("L3") ? "L3" : ids[0];
    await page.click(`.level-tile[data-level="${pick}"]`);
    await page.waitForFunction(() => document.querySelector(".home-head h1")?.textContent === "What will we learn?");
    const title = await page.textContent(".c-head .title");
    const label = cat.levels.find((l) => l.id === pick).label;
    if (title.trim() !== label) fail(`welcome: picked ${pick} but home says ${title}`);
    await checkScreen(page, `${size} home after welcome`);
    await page.click("text=Change level");
    await page.waitForSelector(".welcome .level-tile[aria-current='true']");
    if (size !== "ipad-landscape") { await page.close(); continue; }
    await page.click(`.level-tile[data-level="${pick}"]`);
    await page.waitForSelector(".home-head h1");
    // Clear everything goes back to the welcome page
    await page.click(".btn.grown");
    await page.waitForSelector("dialog[open]");
    const words = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"];
    const m = /What is (\w+) multiplied by (\w+)\?/.exec(await page.textContent(".gate .q"));
    for (const ch of String(words.indexOf(m[1]) * words.indexOf(m[2]))) await page.click(`.keypad button:text-is("${ch}")`);
    await page.click(".gate .btn.primary");
    await page.waitForSelector(".g-shell");
    await nav(page, "#/g/settings");
    await page.click("text=Clear everything");
    try { await page.waitForSelector(".welcome .level-tile", { timeout: 5000 }); }
    catch { fail("welcome: Clear everything did not go back to the welcome page"); }
    if (await page.$(".level-tile[aria-current='true']")) fail("welcome: a level still marked after Clear everything");
    // and a reload with nothing saved shows it again
    await page.reload();
    await page.waitForSelector(".welcome .level-tile");
    await page.close();
  }
}

async function testGate(browser) {
  const page = await newPage(browser, "ipad-landscape");
  await page.goto(base + "#/");
  await page.waitForSelector(".tiles");
  await page.click(".btn.grown");
  await page.waitForSelector("dialog[open]");
  const q = await page.textContent(".gate .q");
  const words = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"];
  const m = /What is (\w+) multiplied by (\w+)\?/.exec(q);
  if (!m) { fail(`gate: question not in words: ${q}`); return; }
  const a = words.indexOf(m[1]), b = words.indexOf(m[2]);
  if (!(a >= 12 && a <= 19 && b >= 6 && b <= 9)) fail(`gate: numbers out of range: ${q}`);
  // wrong answer is refused
  await page.keyboard.type("1"); await page.click(".gate .btn.primary");
  if (!(await page.$("dialog[open]"))) fail("gate: wrong answer let a child in");
  // Escape closes it and stays in child mode
  await page.keyboard.press("Escape");
  await page.waitForTimeout(100);
  if (await page.$("dialog[open]")) fail("gate: Escape did not close");
  if (!(await page.$(".child-shell"))) fail("gate: cancelling left child mode");
  // right answer opens grown-up mode
  await page.click(".btn.grown");
  await page.waitForSelector("dialog[open]");
  const q2 = await page.textContent(".gate .q");
  const m2 = /What is (\w+) multiplied by (\w+)\?/.exec(q2);
  for (const ch of String(words.indexOf(m2[1]) * words.indexOf(m2[2]))) await page.click(`.keypad button:text-is("${ch}")`);
  await page.click(".gate .btn.primary");
  await page.waitForSelector(".g-shell");
  // grown-up routes
  const seq = cat.sequences[0];
  const routes = ["#/g", "#/g/level/F", "#/g/level/L1", "#/g/level/L5", `#/g/seq/${seq.id}`,
    `#/g/lesson/${seq.lessons[0].id}`, `#/g/lesson/${seq.lessons[seq.lessons.length - 1].id}`,
    "#/g/curriculum", "#/g/search/sat", "#/g/review", "#/g/settings", "#/g/about"];
  if (!quick) for (const s of cat.sequences) { routes.push(`#/g/seq/${s.id}`); for (const l of s.lessons) routes.push(`#/g/lesson/${l.id}`); }
  for (const r of routes) {
    await page.goto(base + r);
    await page.waitForSelector(".g-main h1");
    await page.waitForTimeout(r.includes("search") ? 600 : 20);
    if (page._errors.length) { fail(`${r}: ${page._errors.join(" | ")}`); page._errors.length = 0; }
    const h1 = await page.textContent(".g-main h1");
    if ((await page.textContent(".g-main")).includes("[object ")) fail(`${r}: shows [object ...] text`);
    if (!h1 || /went wrong|not found/i.test(h1)) fail(`${r}: did not render (${h1})`);
    const ov = await page.evaluate(() => document.scrollingElement.scrollWidth - window.innerWidth);
    if (ov > 1) fail(`${r}: scrolls sideways by ${ov}px`);
  }
  // leaving grown-up mode needs no gate; coming back asks again
  await page.click("text=Back to child mode");
  await page.waitForSelector(".child-shell");
  await page.goto(base + "#/g/settings");
  await page.waitForSelector("dialog[open]");
  await page.keyboard.press("Escape");
  await page.close();
}

async function testSpeech(browser) {
  const page = await newPage(browser, "ipad-landscape");
  const s = cat.sequences.find((x) => x.kind === "phonics");
  await page.goto(base + `#/play/${s.lessons[1].id}`);
  await page.waitForSelector(".card");
  await page.click(".card .btn");
  const spoken = await page.evaluate(() => window.__spoken);
  if (!spoken.length) fail("speech: nothing was spoken");
  for (const u of spoken) {
    if (u.lang !== "en-AU") fail(`speech: utterance lang is ${u.lang}, not en-AU`);
    if (/\/[a-z]{1,4}\//.test(u.text)) fail(`speech: phoneme notation spoken: ${u.text}`);
  }
  await page.close();
  // Letter tiles play their sound clip ("sss... sun") from this site.
  const p2 = await newPage(browser, "phone");
  await p2.addInitScript(() => {
    window.__played = [];
    window.Audio = class { constructor(src) { this.src = src; } play() { window.__played.push(this.src); return Promise.resolve(); } pause() {} };
  });
  const full = JSON.parse(readFileSync(path.join(here, `../site/data/sequences/${s.id}.json`), "utf8"));
  const lesson = full.lessons.find((l) => l.child && l.child.some((c) => c.type === "gpcs"));
  const at = lesson.child.findIndex((c) => c.type === "gpcs");
  await p2.goto(base + `#/play/${lesson.id}`);
  await p2.waitForSelector(".card");
  for (let n = 0; n < at; n++) {
    if ((await p2.textContent(".c-foot .btn.primary")).trim() === "Check") { await p2.click(".card .choice"); await p2.click(".c-foot .btn.primary"); }
    await p2.click(".c-foot .btn.primary");
  }
  await p2.waitForSelector(".card .gp-sound");
  const tiles = await p2.$$(".card .gp-sound");
  const step = lesson.child[at];
  if (tiles.length !== step.gpcs.length) fail(`letter sounds: ${tiles.length} tappable tiles for ${step.gpcs.length} letters`);
  await p2.evaluate(() => { window.__played = []; });
  await tiles[0].click();
  await p2.waitForFunction(() => window.__played.length > 0, null, { timeout: 3000 }).catch(() => {});
  const played = await p2.evaluate(() => window.__played);
  const want = `audio/sounds/${step.gpcs[0]}-${step.sounds[0].split("/").join("")}.mp3`;
  if (played[0] !== want) fail(`letter sounds: tapping ${step.gpcs[0]} played ${played[0]}, expected ${want}`);
  await checkScreen(p2, "phone letter-sound tiles");
  await p2.close();

}

// Writing pad: opens full screen, fits with no overflow, draws, Undo/Clear work, keyboard
// reaches every control, and drawings are kept only when saving is on.
async function advance(page, c) {
  await nav(page, "#/");
  await page.waitForSelector(".tiles, .empty");
  await nav(page, `#/play/${c.id}`);
  await page.waitForFunction(() => / 1 of /.test(document.querySelector(".c-head .title")?.textContent || ""));
  for (let n = 0; n < c.k; n++) {
    if ((await page.textContent(".c-foot .btn.primary")).trim() === "Check") { await answer(page); await page.click(".c-foot .btn.primary"); }
    await page.click(".c-foot .btn.primary");
    await page.waitForFunction((m) => document.querySelector(".c-head .title")?.textContent.includes(` ${m} of `), n + 2);
  }
}

async function testPad(browser) {
  const seqs = JSON.parse(JSON.stringify(cat.sequences));
  const pick = async (lv, type) => {
    for (const s of seqs.filter((x) => x.levels.includes(lv))) {
      const d = JSON.parse(readFileSync(path.join(here, `../site/data/sequences/${s.id}.json`), "utf8"));
      for (const l of d.lessons) { const k = l.child.findIndex((st) => st.type === type); if (k >= 0) return { id: l.id, k }; }
    }
    return null;
  };
  const cases = [await pick("F", "dictation"), await pick("L4", "task"), await pick("L1", "task")].filter(Boolean);
  if (cases.length < 3) fail("pad: could not find writing screens to test");
  const sizes = { ...SIZES, "phone-landscape": { width: 844, height: 390 }, "ipad-mini": { width: 744, height: 1133 } };
  for (const [size, vp] of Object.entries(sizes)) {
    const ctx = await browser.newContext({ viewport: vp, hasTouch: size.startsWith("phone") });
    const page = await ctx.newPage();
    const errs = [];
    page._errors = errs;
    page.on("pageerror", (e) => errs.push(String(e)));
    page.on("console", (m) => { if (m.type() === "error") errs.push(m.text()); });
    for (const c of cases) {
      const label = `pad ${size} ${c.id}#${c.k + 1}`;
      await advance(page, c);
      const open = await page.$(".card .btn.write");
      if (!open) { fail(`${label}: no Write here button`); continue; }
      if (vp.height >= 600) await checkScreen(page, `${label} card`);
      await open.click();
      await page.waitForSelector(".pad canvas.pad-ink");
      await settle(page);
      const r = await page.evaluate(() => {
        const pad = document.querySelector(".pad"), area = document.querySelector(".pad-area");
        const vis = (el) => { const b = el.getBoundingClientRect(); return b.top >= -1 && b.left >= -1 && b.bottom <= innerHeight + 1 && b.right <= innerWidth + 1; };
        const ctrls = [...pad.querySelectorAll(".pad-tools button")];
        return {
          over: [document.scrollingElement.scrollHeight - innerHeight, document.scrollingElement.scrollWidth - innerWidth, pad.scrollHeight - pad.clientHeight, pad.scrollWidth - pad.clientWidth],
          allVisible: ctrls.every(vis) && vis(document.querySelector(".pad-prompt")),
          small: ctrls.filter((b) => { const x = b.getBoundingClientRect(); return x.width < 60 || x.height < 60; }).map((b) => b.getAttribute("aria-label") || b.textContent),
          area: [area.clientWidth, area.clientHeight],
          touch: getComputedStyle(document.querySelector(".pad-ink")).touchAction,
          prompt: document.querySelector(".pad-prompt").textContent.trim(),
          focus: document.activeElement && document.activeElement.textContent.trim(),
        };
      });
      if (r.over.some((v) => v > 1)) fail(`${label}: pad overflows ${JSON.stringify(r.over)}`);
      if (!r.allVisible) fail(`${label}: pad controls or prompt off screen`);
      if (r.small.length) fail(`${label}: pad targets under 60px ${JSON.stringify(r.small)}`);
      if (r.area[1] < 150) fail(`${label}: writing area only ${r.area[1]}px tall`);
      if (r.touch !== "none") fail(`${label}: canvas touch-action is ${r.touch}`);
      if (!r.prompt) fail(`${label}: prompt not shown on pad`);
      if (!/Done/.test(r.focus || "")) fail(`${label}: focus not in pad (${r.focus})`);
      await page.screenshot({ path: `/tmp/pad-${size}-${c.k}.png` });
      // draw two strokes
      const box = await page.$eval(".pad-ink", (e) => { const b = e.getBoundingClientRect(); return { x: b.left, y: b.top, w: b.width, h: b.height }; });
      for (const dy of [0.3, 0.6]) {
        await page.mouse.move(box.x + box.w * 0.2, box.y + box.h * dy);
        await page.mouse.down();
        for (let t = 1; t <= 8; t++) await page.mouse.move(box.x + box.w * (0.2 + t * 0.05), box.y + box.h * (dy + (t % 2 ? 0.04 : -0.04)));
        await page.mouse.up();
      }
      const inked = () => page.$eval(".pad-ink", (c) => { const d = c.getContext("2d").getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 3; i < d.length; i += 4) if (d[i]) n++; return n; });
      const two = await inked();
      if (!two) fail(`${label}: drawing left no ink`);
      await page.click(".pad-tools .btn:has-text('Undo')");
      const one = await inked();
      if (!(one > 0 && one < two)) fail(`${label}: Undo did not remove the last stroke (${two} -> ${one})`);
      await page.click(".pad-tools .btn:has-text('Clear')");
      if ((await inked()) !== 0) fail(`${label}: Clear left ink`);
      await page.click(".pad-tools .btn:has-text('Undo')");
      if ((await inked()) !== one) fail(`${label}: Undo after Clear did not bring the writing back`);
      // keyboard: Tab cycles inside the pad, a colour can be chosen, Escape closes
      for (let t = 0; t < 8; t++) {
        await page.keyboard.press("Tab");
        if (!(await page.evaluate(() => Boolean(document.activeElement.closest(".pad"))))) { fail(`${label}: Tab left the pad`); break; }
      }
      await page.focus(".swatch:nth-child(2)");
      await page.keyboard.press("Enter");
      if ((await page.getAttribute(".swatch:nth-child(2)", "aria-pressed")) !== "true") fail(`${label}: colour not chosen by keyboard`);
      await page.keyboard.press("Escape");
      if (await page.$(".pad")) fail(`${label}: Escape did not close the pad`);
      const after = await page.evaluate(() => ({ label: document.querySelector(".card .btn.write")?.textContent.trim(), focused: document.activeElement?.classList.contains("write"), keys: Object.keys(localStorage) }));
      if (after.label !== "Keep writing") fail(`${label}: button not updated after writing (${after.label})`);
      if (!after.focused) fail(`${label}: focus did not return to the Write here button`);
      if (after.keys.length) fail(`${label}: stored something with saving off: ${after.keys}`);
      if (!(await page.$(".selfcheck .btn"))) fail(`${label}: I did it self-check missing`);
      if (vp.height >= 600) await checkScreen(page, `${label} card after`);
    }
    if (errs.length) fail(`pad ${size}: ${errs.join(" | ")}`);
    await ctx.close();
  }

  // Saving on: the drawing is kept per lesson screen and comes back after a reload; turning saving off deletes it.
  const ctx = await browser.newContext({ viewport: SIZES["ipad-landscape"] });
  const page = await ctx.newPage();
  await page.goto(base + "#/");
  await page.evaluate(() => localStorage.setItem("vicenglish.v1", JSON.stringify({ save: true, level: "F" })));
  const c = cases[1];
  const go = async () => { await page.goto(base + "#/"); await page.reload(); await advance(page, c); };
  await go();
  await page.click(".card .btn.write");
  await page.waitForSelector(".pad-ink");
  const box = await page.$eval(".pad-ink", (e) => { const b = e.getBoundingClientRect(); return { x: b.left, y: b.top, w: b.width, h: b.height }; });
  await page.mouse.move(box.x + 100, box.y + 100); await page.mouse.down(); await page.mouse.move(box.x + 300, box.y + 140); await page.mouse.up();
  await page.click(".pad-tools .btn:has-text('Done')");
  const saved = await page.evaluate(() => Object.keys(localStorage).filter((k) => k.startsWith("vicenglish.pad.")));
  if (saved.length !== 1) fail(`pad save on: expected 1 saved drawing, found ${saved.length}`);
  await go();
  if ((await page.textContent(".card .btn.write")).trim() !== "Keep writing") fail("pad save on: drawing not restored after reload");
  await page.evaluate(async () => { const { store } = await import("./js/store.js"); store.set("save", false); });
  const left = await page.evaluate(() => Object.keys(localStorage));
  if (left.length) fail(`pad: turning saving off left ${left}`);
  await ctx.close();
}

const browser = await chromium.launch();
try {
  await testPad(browser);
  if (args.includes("--pad")) throw "pad-only";
  await testWelcome(browser);
  await testGate(browser);
  await testSpeech(browser);
  const sizes = Object.keys(SIZES);
  for (const size of sizes) {
    const page = await newPage(browser, size);
    for (const lv of ["F", "L1", "L3"]) {
      // choose level through the store's in-memory default: visit home via grown settings is gated, so use homes we can reach
      await page.goto(base + "#/");
      await page.waitForSelector(".level-tile");
      await page.click(`.level-tile[data-level="${lv}"]`);
      await page.waitForSelector(".home-head h1");
      await checkScreen(page, `${size} home`);
      break;
    }
    for (const s of cat.sequences) {
      await nav(page, `#/seq/${s.id}`);
      await page.waitForFunction((t) => document.querySelector(".home-head h1")?.textContent === t, s.title);
      await checkScreen(page, `${size} ${s.id} lessons`);
      const all = size === "phone" && childAll;
      const lessons = all ? s.lessons : [s.lessons[1] || s.lessons[0]];
      for (const l of lessons) await walk(page, `#/play/${l.id}`, `${size} ${l.id}`);
      if (s.hasQuiz && (all || s === cat.sequences.find((x) => x.hasQuiz))) await walk(page, `#/quiz/${s.id}`, `${size} ${s.id} quiz`);
    }
    await page.goto(base + "#/about");
    await page.waitForSelector(".g-main h1");
    await page.close();
  }
} catch (e) { if (e !== "pad-only") throw e; } finally {
  await browser.close();
}
console.log(`${screens} child screens checked; smallest scale ${minScale.toFixed(2)}; ${warnings.length} warnings`);
for (const w of warnings.slice(0, process.env.ALLWARN ? 999 : 15)) console.log("WARN", w);
if (failures.length) { console.log(`${failures.length} failures`); process.exit(1); }
console.log("All browser tests passed.");
