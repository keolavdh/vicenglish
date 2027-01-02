// Child mode: one calm screen at a time, never scrolls.
import { h, svg, catalogue, sequence, announce, levelLabel, knownLevel } from "./util.js";
import { store } from "./store.js";
import { speak, stop, canSpeak, playSound } from "./speech.js";
import { openPad, loadDrawing, hasDrawing } from "./pad.js";

let resizeBound = false;

function fitNow() {
  const box = document.querySelector(".fit");
  const inner = document.querySelector(".fit-inner");
  if (!box || !inner) return;
  inner.style.transform = "none";
  const cs = getComputedStyle(box);
  const availH = box.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom);
  const availW = box.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
  const hgt = inner.scrollHeight;
  const wid = inner.scrollWidth;
  const s = Math.min(1, availH / hgt, availW / wid);
  if (s < 1) inner.style.transform = `scale(${Math.max(0.3, s)})`;
}

function scheduleFit() {
  requestAnimationFrame(() => { fitNow(); requestAnimationFrame(fitNow); });
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(fitNow);
}

export function childShell({ title, strand, body, foot, progress }) {
  document.body.className = "child";
  const app = document.getElementById("app");
  const head = h("header", { class: "c-head" },
    h("a", { href: "#/", "aria-label": "VicEnglish home" }, h("img", { class: "logo", src: "img/logo.svg", alt: "VicEnglish" })),
    h("div", { class: "title" }, title || ""),
    h("a", { class: "btn grown", href: "#/g", "aria-label": "Grown-up mode (asks a grown-up question first)" }, svg("lock"), "Grown-up mode"));
  const main = h("main", { class: "c-main", id: "main", tabindex: "-1" },
    progress !== undefined ? h("div", { class: "progress", role: "progressbar", "aria-label": "Progress", "aria-valuemin": "0", "aria-valuemax": "100", "aria-valuenow": String(Math.round(progress * 100)) },
      h("span", { style: null })) : null,
    h("div", { class: "fit" }, h("div", { class: "fit-inner" }, body)));
  const footer = h("footer", {},
    h("div", { class: "c-foot" }, foot || []),
    h("div", { class: "attrib" }, "Lessons from the Victorian Department of Education, CC BY 4.0. ", h("a", { href: "#/about" }, "About")));
  const shell = h("div", { class: "child-shell", "data-strand": strand || "literacy" }, head, main, footer);
  app.replaceChildren(shell);
  if (progress !== undefined) {
    const bar = shell.querySelector(".progress > span");
    bar.style.width = `${Math.round(progress * 100)}%`;
    if (progress > 0) main.querySelector(".progress").style.height = "10px";
    main.querySelector(".fit").style.top = "10px";
  }
  if (!resizeBound) { window.addEventListener("resize", fitNow); resizeBound = true; }
  scheduleFit();
  return shell;
}

function homeButton(to = "#/") {
  return h("a", { class: "btn icon", href: to, "aria-label": "Home" }, svg("home"));
}

function tilesPerPage() {
  const w = window.innerWidth, hgt = window.innerHeight;
  const cols = w >= 1000 ? 4 : w >= 640 ? 3 : 2;
  const avail = hgt - 64 - 100 - 130; // header, footer, heading + pager
  const rows = Math.max(1, Math.min(4, Math.floor(avail / 150)));
  return { cols, per: cols * rows };
}

function pagedTiles(tiles, page, hrefFor) {
  const { cols, per } = tilesPerPage();
  const pages = Math.max(1, Math.ceil(tiles.length / per));
  const p = Math.min(Math.max(0, page), pages - 1);
  const grid = h("div", { class: "tiles", style: null }, tiles.slice(p * per, p * per + per));
  grid.style.setProperty("--cols", String(cols));
  const pager = pages > 1 ? h("div", { class: "pager" },
    h("a", { class: "btn icon", href: hrefFor(p - 1), "aria-label": "Previous page", "aria-disabled": p === 0 ? "true" : null, hidden: p === 0 }, svg("back")),
    h("span", {}, `${p + 1} of ${pages}`),
    h("a", { class: "btn icon", href: hrefFor(p + 1), "aria-label": "Next page", hidden: p >= pages - 1 }, svg("next"))) : null;
  return [grid, pager];
}

const LEVEL_SUB = { F: "Prep", L1: "Year 1", L2: "Year 2", L3: "Year 3", L4: "Year 4", L5: "Year 5", L6: "Year 6" };

// The welcome page: shown on first load (nothing saved) and after "Clear everything".
export async function childWelcome() {
  const cat = await catalogue();
  const have = new Set(cat.sequences.flatMap((s) => s.levels));
  const current = store.get("chosen") ? store.get("level") : null;
  const levels = cat.levels.filter((l) => have.has(l.id));
  const tiles = levels.map((l) => {
    const a = h("a", { class: "tile level-tile", href: "#/home", "data-level": l.id, "aria-current": l.id === current ? "true" : null },
      h("span", { class: "name" }, l.label), LEVEL_SUB[l.id] ? h("span", { class: "sub" }, LEVEL_SUB[l.id]) : null);
    a.addEventListener("click", (e) => {
      e.preventDefault();
      store.set("level", l.id);
      store.set("chosen", true);
      // "#/" may already be the address (first load), so go via "#/home" to be sure the page changes.
      if (location.hash === "#/home") childHome(); else location.hash = "#/home";
    });
    return a;
  });
  const cols = window.innerWidth >= 1000 ? 4 : window.innerWidth >= 640 ? 3 : 2;
  const grid = h("div", { class: "tiles levels" }, tiles);
  grid.style.setProperty("--cols", String(cols));
  const say = "Welcome to VicEnglish! Pick your level.";
  childShell({
    title: "Welcome",
    body: h("div", { class: "welcome" },
      h("div", { class: "home-head" }, h("img", { class: "welcome-logo", src: "img/logo.svg", alt: "" }), h("h1", {}, "Welcome to VicEnglish!"),
        h("p", { class: "welcome-ask" }, "Pick your level.", hearBtn(say, "Hear it"))),
      grid,
      h("p", { class: "made-by" }, "Grown-ups: you can change the level any time in Grown-up mode, Settings.")),
  });
  if (store.get("autoRead") && !current) speak(say);
}

export async function childHome(page = 0) {
  if (!store.get("chosen")) return childWelcome();
  const cat = await catalogue();
  const level = knownLevel(cat, store.get("level"));
  const seqs = cat.sequences.filter((s) => s.levels.includes(level));
  const title = levelLabel(cat, level);
  if (!seqs.length) {
    childShell({ title, body: h("div", { class: "empty" }, h("p", {}, `${title} is coming soon.`), h("p", { class: "made-by" }, "A grown-up can choose a level in Grown-up mode, Settings.")) });
    return;
  }
  const tiles = seqs.map((s, i) => h("a", { class: "tile", href: `#/seq/${s.id}`, "data-strand": s.strand },
    h("span", { class: "num" }, String(i + 1)),
    h("span", { class: "name" }, s.title),
    s.summary ? h("span", { class: "sub" }, s.summary) : null));
  childShell({
    title,
    body: [h("div", { class: "home-head" }, h("h1", {}, "What will we learn?")), ...pagedTiles(tiles, page, (p) => `#/home/${p}`)],
    foot: [h("a", { class: "btn", href: "#/welcome" }, "Change level")],
  });
}

export async function childSequence(id, page = 0) {
  const [cat, seq] = await Promise.all([catalogue(), sequence(id)]);
  const meta = cat.sequences.find((s) => s.id === id);
  const tiles = seq.lessons.map((l) => h("a", { class: "tile", href: `#/play/${l.id}`, "data-strand": l.strand, "aria-label": `Lesson ${l.n}${store.isDone(l.id) ? ", done" : ""}` },
    store.isDone(l.id) ? h("span", { class: "star", "aria-hidden": "true" }, "⭐") : null,
    h("span", { class: "num" }, String(l.n)),
    h("span", { class: "sub" }, l.assessment ? "Check-up" : "Lesson")));
  if (seq.quiz) {
    tiles.push(h("a", { class: "tile quiz", href: `#/quiz/${seq.id}` }, h("span", { class: "name" }, "Quick quiz")));
  }
  childShell({
    title: meta ? meta.title : seq.title,
    strand: seq.strand,
    body: [h("div", { class: "home-head" }, h("h1", {}, meta ? meta.title : seq.title), h("p", {}, "Pick a lesson")), ...pagedTiles(tiles, page, (p) => `#/seq/${id}/${p}`)],
    foot: [homeButton()],
  });
}

// ------------------------------------------------------------------ the player
function selfCheck(state, labels = ["I did it", null]) {
  const yes = h("button", { type: "button", class: "btn", "aria-pressed": state.self === true ? "true" : "false" }, svg("tick"), labels[0]);
  const no = labels[1] ? h("button", { type: "button", class: "btn notyet", "aria-pressed": state.self === false ? "true" : "false" }, labels[1]) : null;
  yes.addEventListener("click", () => { state.self = true; yes.setAttribute("aria-pressed", "true"); if (no) no.setAttribute("aria-pressed", "false"); announce(labels[0]); });
  if (no) no.addEventListener("click", () => { state.self = false; no.setAttribute("aria-pressed", "true"); yes.setAttribute("aria-pressed", "false"); announce(labels[1]); });
  return h("div", { class: "selfcheck" }, yes, no);
}

function hearBtn(text, label = "Hear it") {
  if (!canSpeak()) return null;
  return h("button", { type: "button", class: "btn", onclick: () => speak(text) }, svg("speaker"), label);
}

function choiceGroup(options, state, onChange) {
  const btns = options.map((o) => {
    const b = h("button", { type: "button", class: "choice", "aria-pressed": state.pick === o.value ? "true" : "false", "data-value": String(o.value) }, o.icon ? svg(o.icon) : null, o.label);
    b.addEventListener("click", () => {
      if (state.checked) return;
      state.pick = o.value;
      for (const x of btns) x.setAttribute("aria-pressed", x === b ? "true" : "false");
      onChange();
    });
    return b;
  });
  return { el: h("div", { class: "choices", role: "group" }, btns), btns };
}

const PROMPTS = {
  rhyme: "Do these words rhyme?",
  alliteration: "Do these words start with the same sound?",
  sayRhyme: "Say a word that rhymes with",
  sayAlliteration: "Say a word that starts with the same sound as",
};

function promptFor(step) {
  switch (step.type) {
    case "intro": return step.text.text;
    case "book": return `${step.title}. ${step.text.text}`;
    case "vocab": return step.def ? `${step.word}. ${step.def}` : step.word;
    case "gpcs": return "Say the sounds.";
    case "newGpc": return "A new sound. Say the sound, then write it in the air.";
    case "yesno": return `${PROMPTS[step.mode]} ${step.words.join(", ")}.`;
    case "sayWord": return `${step.mode === "rhyme" ? PROMPTS.sayRhyme : PROMPTS.sayAlliteration} ${step.word}.`;
    case "claps": return `How many claps in ${step.word}?`;
    case "read": return "Read the word.";
    case "spell": return `Spell the word. ${step.word}.`;
    case "hfw": return "Read these tricky words.";
    case "dictation": return `Listen, then write. ${step.sentence}`;
    case "fluency": return "Read with me.";
    case "task": return `Have a go. ${step.title}`;
    case "end": return "Well done!";
    default: return "";
  }
}

// A letter tile. With read-aloud on it is a button that plays the sound, then an example word.
// How a sound is written for grown-ups. The data's /uu/ is the short oo, which the department writes /oo/.
const soundLabel = (s) => (s === "/uu/" ? "/oo/ (as in book)" : s);

function soundTile(gpc, sound, cls = "gp") {
  if (!store.get("readAloud") || !sound) return h("span", { class: cls }, gpc);
  return h("button", { type: "button", class: `${cls} gp-sound`, "aria-label": `${gpc}. Tap to hear the sound.`, onclick: () => playSound(gpc, sound) },
    h("span", {}, gpc), h("span", { class: "gp-ear", "aria-hidden": "true" }, svg("speaker")));
}

function padButton(st, ctx, prompt) {
  loadDrawing(st, ctx.padKey);
  const b = h("button", { type: "button", class: "btn write" }, svg("pencil"), hasDrawing(st) ? "Keep writing" : "Write here");
  b.addEventListener("click", () => { stop(); openPad({ st, key: ctx.padKey, level: ctx.level, prompt: prompt(), opener: b }); });
  return b;
}

const AUTO = new Set(["yesno", "claps", "spell"]);

function renderStep(step, st, ctx) {
  const card = h("div", { class: "card" });
  // Optional parts (no speech, no score, no list) come through as null: skip them, never print "null".
  const add = (...parts) => card.append(...parts.filter((x) => x != null && x !== false));
  const kick = (t) => h("div", { class: "kicker" }, t);
  const fb = h("div", { class: "feedback", role: "status", "aria-live": "polite" });

  const finishAuto = (correct, answerText, extra) => {
    st.checked = true;
    st.correct = correct;
    if (st.first === undefined) st.first = correct;
    fb.className = `feedback ${correct ? "ok" : "no"}`;
    fb.textContent = correct ? "Yes! Well done." : `Not this time. The answer was ${answerText}.`;
    if (extra) add(h("p", { class: "hint" }, extra));
    if (canSpeak()) speak(correct ? "Well done!" : `Not this time. The answer was ${answerText}.`);
    ctx.update();
  };

  switch (step.type) {
    case "intro":
      add(kick("Today"), h("p", { class: "say" }, step.text.text), h("div", { class: "row" }, hearBtn(step.text.text, "Hear it")));
      break;
    case "book":
      add(kick("You need the book"), h("div", { class: "big", "aria-hidden": "true" }, svg("book")), h("p", { class: "say" }, step.title), h("p", { class: "def" }, step.text.text));
      card.querySelector(".big svg").setAttribute("width", "96");
      card.querySelector(".big svg").setAttribute("height", "96");
      break;
    case "vocab":
      add(kick("A new word"), h("div", { class: "word" }, step.word), step.def ? h("p", { class: "def" }, step.def) : null,
        h("div", { class: "row" }, hearBtn(step.def ? `${step.word}. ${step.def}` : step.word)), selfCheck(st, ["I know it", null]));
      break;
    case "gpcs":
      add(kick("Say the sounds"), h("div", { class: "gp-tiles" }, step.gpcs.map((g, k) => soundTile(g, step.sounds[k]))),
        store.get("readAloud") ? h("p", { class: "def" }, "Tap a letter to hear its sound.") : null,
        selfCheck(st, ["I did it", null]),
        h("p", { class: "hint" }, `For grown-ups: the sounds are ${step.sounds.filter(Boolean).map(soundLabel).join(" ")}`));
      break;
    case "newGpc":
      add(kick("New sound"), soundTile(step.gpc, step.sounds[0], "big"), h("p", { class: "say" }, "Say the sound. Write it in the air."),
        selfCheck(st, ["I did it", null]),
        step.sounds.length ? h("p", { class: "hint" }, `For grown-ups: the sound is ${step.sounds.map(soundLabel).join(" ")}`) : null);
      break;
    case "yesno": {
      const words = h("div", { class: "row" }, step.words.map((w) => h("span", { class: "gp" }, w)), hearBtn(step.words.join(". "), "Hear them"));
      const g = choiceGroup([{ value: true, label: "Yes", icon: "up" }, { value: false, label: "No", icon: "down" }], st, ctx.update);
      ctx.check = () => {
        const right = st.pick === step.answer;
        for (const b of g.btns) {
          b.disabled = true;
          const v = b.dataset.value === "true";
          if (v === step.answer) b.classList.add(right ? "right" : "answer");
          if (v === st.pick && !right) b.classList.add("wrong");
        }
        finishAuto(right, step.answer ? "Yes" : "No", step.why || null);
      };
      add(kick(PROMPTS[step.mode]), words, g.el, fb);
      break;
    }
    case "sayWord":
      add(kick(step.mode === "rhyme" ? PROMPTS.sayRhyme : PROMPTS.sayAlliteration), h("div", { class: "word" }, step.word),
        h("div", { class: "row" }, hearBtn(step.word)), h("p", { class: "def" }, "Tell a grown-up."), selfCheck(st, ["I did it", null]));
      break;
    case "claps": {
      const g = choiceGroup(step.options.map((n) => ({ value: n, label: String(n) })), st, ctx.update);
      ctx.check = () => {
        const right = st.pick === step.answer;
        for (const b of g.btns) {
          b.disabled = true;
          const v = Number(b.dataset.value);
          if (v === step.answer) b.classList.add(right ? "right" : "answer");
          if (v === st.pick && !right) b.classList.add("wrong");
        }
        finishAuto(right, String(step.answer), step.parts.join(" · "));
      };
      add(kick("How many claps?"), h("div", { class: "word" }, step.word), h("div", { class: "row" }, hearBtn(step.word)), g.el, fb);
      break;
    }
    case "read": {
      const reveal = h("div", { class: "reveal", hidden: !st.revealed }, step.word);
      const show = h("button", { type: "button", class: "btn primary", onclick: () => { st.revealed = true; reveal.hidden = false; speak(step.word); ctx.update(); } }, svg("speaker"), "Show the answer");
      add(kick("Read the word"), h("div", { class: "gp-tiles" }, step.graphemes.map((g) => h("span", { class: "gp" }, g))),
        h("div", { class: "row" }, show), reveal, selfCheck(st, ["I got it", "Not yet"]));
      break;
    }
    case "spell": {
      st.slots = st.slots || [];
      const n = step.graphemes.length;
      const slots = h("div", { class: "slots", "aria-label": `${n} boxes` });
      const tileBtns = step.tiles.map((t, i) => h("button", { type: "button", class: "gp", "data-i": String(i) }, t));
      const draw = () => {
        slots.replaceChildren(...Array.from({ length: n }, (_, k) => {
          const ti = st.slots[k];
          const b = h("button", { type: "button", class: "slot", "aria-label": ti === undefined ? `Box ${k + 1}, empty` : `Box ${k + 1}, ${step.tiles[ti]}. Tap to take it out.` }, ti === undefined ? "" : step.tiles[ti]);
          b.addEventListener("click", () => { if (st.checked || ti === undefined) return; st.slots.splice(k, 1); draw(); });
          b.disabled = Boolean(st.checked);
          return b;
        }));
        tileBtns.forEach((b, i) => { b.disabled = Boolean(st.checked) || st.slots.includes(i); });
        st.pick = st.slots.length === n ? st.slots.map((i) => step.tiles[i]).join("") : undefined;
        ctx.update();
      };
      tileBtns.forEach((b, i) => b.addEventListener("click", () => { if (st.slots.length < n && !st.checked) { st.slots.push(i); draw(); } }));
      ctx.check = () => {
        const right = (st.pick || "").toLowerCase() === step.word.toLowerCase();
        finishAuto(right, step.word);
        draw();
        slots.classList.add(right ? "ok" : "no");
      };
      add(kick("Spell the word"), h("div", { class: "row" }, hearBtn(step.word, "Hear the word")), slots, h("div", { class: "gp-tiles" }, tileBtns), fb);
      draw();
      break;
    }
    case "hfw":
      add(kick("Tricky words"), h("div", { class: "gp-tiles" }, step.words.map((w) => canSpeak()
        ? h("button", { type: "button", class: "gp", onclick: () => speak(w), "aria-label": `${w}. Tap to hear it.` }, w)
        : h("span", { class: "gp" }, w))),
      h("p", { class: "def" }, canSpeak() ? "Read each word. Tap a word to hear it." : "Read each word."), selfCheck(st, ["I read them", null]));
      break;
    case "dictation": {
      const reveal = h("div", { class: "reveal", hidden: !st.revealed }, step.sentence);
      add(kick("Listen, then write"),
        h("div", { class: "row" }, hearBtn(step.sentence, "Hear the sentence") || h("p", { class: "def" }, "Ask a grown-up to read the sentence to you.")),
        h("p", { class: "def" }, "Write it here, or on paper or a whiteboard."),
        h("div", { class: "row" }, padButton(st, ctx, () => [h("div", { class: "kicker" }, "Listen, then write the sentence"),
          h("div", { class: "row" }, hearBtn(step.sentence, "Hear the sentence") || h("span", {}, "Ask a grown-up to read the sentence to you."))]),
        h("button", { type: "button", class: "btn primary", onclick: () => { st.revealed = true; reveal.hidden = false; ctx.update(); } }, "Show the sentence")),
        reveal, selfCheck(st, ["I got it", "Not yet"]));
      break;
    }
    case "fluency":
      add(kick("Read with me"), h("div", { class: "fluency" }, step.lines.map((ln, i) => h("p", {},
        h("span", { style: null }, ln), step.speak[i] ? hearBtn(ln, "") : null))), selfCheck(st, ["I read it", null]));
      card.querySelectorAll(".fluency .btn").forEach((b) => { b.classList.add("icon"); b.setAttribute("aria-label", "Hear this line"); });
      break;
    case "task":
      add(kick("Have a go"), h("p", { class: "say" }, step.title),
        h("div", { class: "fluency" }, step.lines.map((ln) => h("p", {}, h("span", {}, ln)))),
        h("div", { class: "row" }, padButton(st, ctx, () => [h("div", { class: "kicker" }, step.title),
          hearBtn([step.title, ...step.lines].join(". ").replace(/_{2,}/g, "blank"), "Hear it"),
          step.lines.length ? h("div", { class: "pad-lines" }, step.lines.map((ln) => h("p", {}, ln))) : null]), hearBtn([step.title, ...step.lines].join(". ").replace(/_{2,}/g, "blank"), "Hear it")),
        h("p", { class: "def" }, "Write here, or use paper or a whiteboard. Show a grown-up."), selfCheck(st, ["I did it", null]));
      break;
    case "end": {
      const level = store.get("level");
      const list = (step.ican && (step.ican[level] || step.ican.all)) || [];
      const { score, total } = ctx.score();
      add(h("div", { class: "celebrate", "aria-hidden": "true" }, "🎉"), h("p", { class: "say" }, "Well done!"),
        total ? h("p", { class: "score" }, `${score} of ${total} right first time ⭐`) : null,
        list.length ? h("ul", { class: "ican", "aria-label": "Tick what you can do" }, list.map((it, i) => {
          const b = h("button", { type: "button", "aria-pressed": st[`i${i}`] ? "true" : "false" }, h("span", { class: "box", "aria-hidden": "true" }, st[`i${i}`] ? "✓" : ""), it.text);
          b.addEventListener("click", () => { st[`i${i}`] = !st[`i${i}`]; b.setAttribute("aria-pressed", st[`i${i}`] ? "true" : "false"); b.querySelector(".box").textContent = st[`i${i}`] ? "✓" : ""; });
          return h("li", {}, b);
        })) : null);
      break;
    }
    default:
      add(h("p", {}, ""));
  }
  return card;
}

export async function childPlayer({ seqId, lessonId, quiz }) {
  const seq = await sequence(seqId);
  let steps, title, doneId;
  if (quiz) {
    steps = [...(seq.quiz ? seq.quiz.items : []), { type: "end", ican: {} }];
    title = "Quick quiz";
    doneId = `${seqId}/quiz`;
  } else {
    const lesson = seq.lessons.find((l) => l.id === lessonId);
    if (!lesson) { location.hash = `#/seq/${seqId}`; return; }
    steps = lesson.child;
    title = `Lesson ${lesson.n}`;
    doneId = lesson.id;
  }
  const states = steps.map(() => ({}));
  let i = 0;
  const strand = seq.strand;
  const ctx = { level: (seq.levels && seq.levels[0]) || store.get("level") };
  ctx.score = () => {
    let score = 0, total = 0;
    steps.forEach((s, k) => { if (AUTO.has(s.type)) { total++; if (states[k].first) score++; } });
    return { score, total };
  };

  const show = (speakIt = true) => {
    stop();
    const step = steps[i];
    const st = states[i];
    ctx.check = null;
    ctx.padKey = `${doneId}/${i}`;
    const nextBtn = h("button", { type: "button", class: "btn primary" });
    const backBtn = h("button", { type: "button", class: "btn icon", "aria-label": "Back", disabled: i === 0 }, svg("back"));
    ctx.update = () => {
      if (AUTO.has(step.type) && !st.checked) {
        nextBtn.replaceChildren("Check");
        nextBtn.disabled = st.pick === undefined;
        nextBtn.setAttribute("aria-label", "Check my answer");
      } else if (step.type === "end") {
        nextBtn.replaceChildren(svg("tick"), "Finish");
        nextBtn.disabled = false;
        nextBtn.removeAttribute("aria-label");
      } else {
        nextBtn.replaceChildren("Next", svg("next"));
        nextBtn.disabled = false;
        nextBtn.removeAttribute("aria-label");
      }
    };
    const card = renderStep(step, st, ctx);
    nextBtn.addEventListener("click", () => {
      if (AUTO.has(step.type) && !st.checked) { if (ctx.check && st.pick !== undefined) ctx.check(); setTimeout(fitNow, 0); return; }
      if (step.type === "end") {
        const { score, total } = ctx.score();
        store.markDone(doneId, score, total);
        stop();
        location.hash = `#/seq/${seqId}`;
        return;
      }
      i = Math.min(steps.length - 1, i + 1);
      show();
    });
    backBtn.addEventListener("click", () => { if (i > 0) { i--; show(false); } });
    childShell({
      title: `${title} · ${i + 1} of ${steps.length}`,
      strand,
      progress: (i + 1) / steps.length,
      body: card,
      foot: [h("a", { class: "btn icon", href: `#/seq/${seqId}`, "aria-label": "Stop and go back to the lessons" }, svg("home")), h("div", { class: "spacer" }), backBtn, nextBtn],
    });
    ctx.update();
    const focusTarget = document.querySelector(".card button, .card .choice") || nextBtn;
    if (focusTarget && document.activeElement !== focusTarget) document.getElementById("main").focus({ preventScroll: true });
    if (speakIt && store.get("autoRead")) speak(promptFor(step));
  };
  show();
}
