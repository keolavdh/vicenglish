// Grown-up mode: the department's full lesson plans, answers and settings.
import { h, rich, plain, catalogue, sequence, levelLabel, knownLevel } from "./util.js";
import { store } from "./store.js";
import { speak, hasAustralianVoice, audioCount } from "./speech.js";

const NAV = [
  ["#/g", "Lessons"],
  ["#/g/curriculum", "Curriculum"],
  ["#/g/search", "Search"],
  ["#/g/review", "To check"],
  ["#/g/settings", "Settings"],
  ["#/g/about", "About"],
];

export function grownShell(active, body, { gated = true } = {}) {
  document.body.className = "grown";
  const nav = gated ? h("nav", { "aria-label": "Grown-up mode" }, NAV.map(([href, label]) => h("a", { href, "aria-current": active === href ? "page" : null }, label))) : h("nav", {});
  const app = document.getElementById("app");
  app.replaceChildren(h("div", { class: "g-shell" },
    h("header", { class: "g-head" }, h("div", { class: "bar" },
      h("a", { href: gated ? "#/g" : "#/", "aria-label": "VicEnglish" }, h("img", { class: "logo", src: "img/logo-full.svg", alt: "VicEnglish" })),
      nav,
      h("a", { class: "btn small", href: "#/" }, gated ? "Back to child mode" : "Back"))),
    h("main", { class: "g-main", id: "main", tabindex: "-1" }, body),
    h("footer", { class: "g-foot" },
      "Lesson content © State of Victoria (Department of Education), used under a Creative Commons Attribution 4.0 International licence. ",
      "VicEnglish is not made or endorsed by the department. ", h("a", { href: gated ? "#/g/about" : "#/about" }, "About and licences"))));
  window.scrollTo(0, 0);
}

function levelTabs(cat, current) {
  const have = new Set(cat.sequences.flatMap((s) => s.levels));
  return h("div", { class: "level-tabs", role: "navigation", "aria-label": "Levels" }, cat.levels.map((l) =>
    h("a", { href: `#/g/level/${l.id}`, "aria-current": l.id === current ? "page" : null, class: have.has(l.id) ? null : "soon", title: l.title }, l.label)));
}

export async function grownLevel(levelId) {
  const cat = await catalogue();
  const level = levelId || knownLevel(cat, store.get("level"));
  const seqs = cat.sequences.filter((s) => s.levels.includes(level));
  const body = [h("h1", {}, levelLabel(cat, level)), levelTabs(cat, level)];
  if (!seqs.length) body.push(h("div", { class: "g-card" }, h("p", {}, "Coming soon. No department packs for this level have been added yet.")));
  else {
    if (level.startsWith("FL")) body.push(h("p", { class: "muted" }, "Foundation Levels A–D packs are written for Levels A to D together. Each lesson has success criteria for each level; child mode shows the ones for the level chosen in Settings."));
    body.push(h("div", { class: "seq-list" }, seqs.map((s) => h("a", { class: "seq-item", href: `#/g/seq/${s.id}`, "data-strand": s.strand },
      h("h3", {}, s.title), h("p", {}, `${s.lessons.length} lessons · ${cat.strands[s.strand].label}${s.hasQuiz ? " · quick quiz" : ""}`),
      s.summary ? h("p", {}, s.summary) : null))));
  }
  grownShell("#/g", body);
}

function badgeChecked(item) {
  if (!item) return null;
  if (item.source === "department") return h("span", { class: "badge ok answer-src" }, "From the department");
  return item.checked ? h("span", { class: "badge ok answer-src" }, "Checked") : h("span", { class: "badge warn answer-src" }, "Written by VicEnglish, not yet checked");
}

export async function grownSequence(id) {
  const [cat, seq] = await Promise.all([catalogue(), sequence(id)]);
  const meta = cat.sequences.find((s) => s.id === id) || {};
  const body = [
    h("div", { class: "crumbs" }, h("a", { href: `#/g/level/${seq.levels[0]}` }, levelLabel(cat, seq.levels[0])), " › ", meta.title),
    h("h1", {}, meta.title || seq.title),
    h("p", {}, h("span", { class: "badge" }, cat.strands[seq.strand].label), " ",
      seq.levels.map((l) => levelLabel(cat, l)).join(", "), ` · ${seq.lessons.length} lessons`),
  ];
  if (seq.mentorText) {
    body.push(h("div", { class: "g-card" }, h("h2", {}, "You'll need"),
      h("p", {}, h("em", {}, seq.mentorText.title), seq.mentorText.citation ? ` (${seq.mentorText.citation})` : ""),
      h("p", { class: "muted" }, "This is a published book or text. It is not copied into VicEnglish: the child screens only use the department's own lesson material. You'll need your own copy (a library is a good place to look).")));
  }
  if (seq.kind === "phonics" && seq.overview) {
    const o = seq.overview;
    body.push(h("div", { class: "g-card" }, h("h2", {}, "In this set"),
      o.gpcs ? h("p", {}, h("strong", {}, "New sounds (GPCs): "), o.gpcs.join(", ")) : null,
      o.wordComposition ? h("p", {}, h("strong", {}, "Word composition: "), o.wordComposition) : null,
      o.hfw ? h("p", {}, h("strong", {}, "High-frequency words: "), o.hfw) : null));
  }
  body.push(h("div", { class: "g-card" }, h("h2", {}, "Lessons"), h("ul", { class: "lesson-list" }, seq.lessons.map((l) =>
    h("li", {}, h("a", { href: `#/g/lesson/${l.id}` }, h("span", { class: "n" }, `LP${String(l.n).padStart(2, "0")}`), h("span", {}, l.title, l.assessment ? " (includes assessment)" : "")))))));
  if (seq.quiz) {
    body.push(h("div", { class: "g-card" }, h("h2", {}, "Quick quiz answers"), h("p", { class: "muted" }, seq.quiz.note),
      h("ol", {}, seq.quiz.items.map((it) => h("li", {}, answerLine(it), " ", badgeChecked(it))))));
  }
  body.push(h("div", { class: "g-card" }, h("h2", {}, "Files in the department's pack"), h("p", { class: "muted" }, `From ${seq.pack}. Find them on the department's Arc site or in the pack.`),
    h("ul", {}, seq.resources.map((r) => h("li", {}, r.title, " ", h("span", { class: "muted" }, `(${r.kind})`))))));
  if (seq.issues.length) {
    body.push(h("div", { class: "g-card" }, h("h2", {}, "Notes on this pack"), h("ul", {}, seq.issues.map((t) => h("li", {}, t)))));
  }
  body.push(h("p", { class: "muted" }, seq.copyright, ". CC BY 4.0."));
  const wrap = h("div", { "data-strand": seq.strand }, body);
  grownShell("#/g", wrap);
}

function answerLine(it) {
  switch (it.type) {
    case "yesno": return `${it.mode === "rhyme" ? "Rhyme" : "Same first sound"}: ${it.words.join(" / ")} → ${it.answer ? "Yes" : "No"}${it.why ? ` (${it.why})` : ""}`;
    case "claps": return `Syllables: ${it.word} → ${it.answer} (${it.parts.join(" · ")})`;
    case "spell": return `Spell: ${it.word} (${it.graphemes.join(" + ")})`;
    default: return it.type;
  }
}

function renderBlocks(blocks) {
  const out = [];
  let list = null;
  for (const b of blocks) {
    if (b.t === "li") {
      if (!list) { list = h("ul", {}); out.push(list); }
      const li = h("li", {}, rich(b.text));
      if (b.depth) li.style.marginLeft = `${b.depth * 1.2}em`;
      list.append(li);
      continue;
    }
    list = null;
    if (b.t === "h") out.push(h("p", { class: "h-in-cell" }, plain(b.text)));
    else if (b.t === "p") out.push(h("p", {}, rich(b.text)));
    else if (b.t === "table") out.push(renderTable(b));
  }
  return out;
}

function renderTable(t) {
  const rows = t.rows.filter((r) => r.some((c) => c.b.length));
  if (!rows.length) return null;
  const table = h("table", {});
  rows.forEach((r, ri) => {
    const tr = h("tr", {});
    for (const c of r) {
      if (c.vcont) continue;
      const cell = h(ri === 0 ? "th" : "td", c.span ? { colspan: String(c.span) } : {}, renderBlocks(c.b));
      tr.append(cell);
    }
    table.append(tr);
  });
  return h("div", { style: null }, table);
}

const STRUCTURED = /^(learning objective|learning intention|success criteria|vocabulary)/i;

export async function grownLesson(lessonId) {
  const seqId = lessonId.split("/")[0];
  const [cat, seq] = await Promise.all([catalogue(), sequence(seqId)]);
  const l = seq.lessons.find((x) => x.id === lessonId);
  const meta = cat.sequences.find((s) => s.id === seqId) || {};
  if (!l) { grownShell("#/g", h("p", {}, "Lesson not found.")); return; }
  const idx = seq.lessons.indexOf(l);
  const intro = l.child.find((s) => s.type === "intro");
  const end = l.child.find((s) => s.type === "end");
  const body = [
    h("div", { class: "crumbs" }, h("a", { href: `#/g/level/${seq.levels[0]}` }, levelLabel(cat, seq.levels[0])), " › ", h("a", { href: `#/g/seq/${seq.id}` }, meta.title), ` › Lesson ${l.n}`),
    h("h1", {}, l.title),
    h("p", {}, h("span", { class: "badge" }, cat.strands[l.strand].label), " ", l.of ? `Lesson ${l.n} of ${l.of}` : `Lesson ${l.n}`, " · ",
      h("a", { href: `#/play/${l.id}` }, "Open in child mode")),
  ];
  if (seq.mentorText) body.push(h("div", { class: "g-card" }, h("strong", {}, "You'll need: "), h("em", {}, seq.mentorText.title), seq.mentorText.citation ? ` (${seq.mentorText.citation})` : ""));

  // Objective: original beside child wording
  const objCard = h("div", { class: "g-card" }, h("h2", {}, "Learning objective"));
  l.objectives.forEach((o, k) => {
    objCard.append(h("div", { class: "compare" },
      h("div", {}, h("div", { class: "lab" }, "Department"), h("p", {}, o)),
      h("div", {}, h("div", { class: "lab" }, "Child mode"), k === 0 && intro ? [h("p", {}, intro.text.text), badgeChecked(intro.text)] : h("p", { class: "muted" }, "Not shown"))));
  });
  body.push(objCard);

  // Success criteria / I can
  const sc = h("div", { class: "g-card" }, h("h2", {}, "Success criteria"));
  const levels = Object.keys(l.success);
  if (levels.length) {
    for (const lv of levels) {
      if (lv !== "all") sc.append(h("h3", {}, levelLabel(cat, lv)));
      sc.append(h("ul", {}, l.success[lv].map((t) => h("li", {}, t))));
    }
    if (seq.kind === "text") sc.append(h("p", { class: "muted" }, "Child mode shows these same department statements on the last screen, for the level chosen in Settings."));
  } else {
    sc.append(h("p", { class: "muted" }, "The department's plan has no success criteria for this lesson. Child mode turns the learning objectives into \"I can\" statements:"));
    if (end && end.ican.all) sc.append(h("ul", {}, end.ican.all.map((it) => h("li", {}, it.text, " ", badgeChecked(it)))));
  }
  body.push(sc);

  if (l.vocabulary.length) {
    body.push(h("div", { class: "g-card" }, h("h2", {}, "Vocabulary"), h("ul", {}, l.vocabulary.map((v) => h("li", {}, h("strong", {}, v.word), v.def ? `: ${v.def}` : "")))));
  }

  // Answers used in child mode
  const auto = l.child.filter((s) => ["yesno", "claps", "spell"].includes(s.type));
  const open = l.child.filter((s) => ["read", "sayWord", "dictation", "fluency", "hfw", "gpcs", "newGpc", "task"].includes(s.type));
  if (auto.length || open.length) {
    body.push(h("div", { class: "g-card" }, h("h2", {}, "Answers in child mode"),
      auto.length ? h("ol", {}, auto.map((it) => h("li", {}, answerLine(it), " ", badgeChecked(it)))) : null,
      open.length ? h("p", { class: "muted" }, `${open.length} more screens are open tasks (reading aloud, saying a word, writing a sentence). The child marks these themselves with "I did it" or "I got it / Not yet"; nothing is marked by the app.`) : null,
      l.child.some((s) => s.type === "dictation") ? h("p", {}, h("strong", {}, "Dictation: "), l.child.find((s) => s.type === "dictation").sentence) : null));
  }

  // The department's full plan
  const plan = h("div", { class: "g-card plan" }, h("h2", {}, "The department's lesson plan"));
  if (l.meta && Object.keys(l.meta).length) plan.append(h("ul", {}, Object.entries(l.meta).map(([k, v]) => h("li", {}, h("strong", {}, `${k}: `), v))));
  for (const s of l.sections) {
    if (STRUCTURED.test(plain(s.heading))) continue;
    plan.append(h("div", {}, s.heading ? h(s.level <= 2 ? "h2" : "h3", {}, plain(s.heading)) : null, renderBlocks(s.blocks)));
  }
  body.push(plan);
  if (l.summative) {
    const sm = h("div", { class: "g-card plan" }, h("h2", {}, "Summative assessment"), h("p", { class: "muted" }, l.summative.file));
    for (const s of l.summative.sections) sm.append(h("div", {}, s.heading ? h("h3", {}, plain(s.heading)) : null, renderBlocks(s.blocks)));
    body.push(sm);
  }
  if (l.resources.length) body.push(h("div", { class: "g-card" }, h("h2", {}, "Files for this lesson"), h("ul", {}, l.resources.map((r) => h("li", {}, r.title, " ", h("span", { class: "muted" }, `(${r.kind})`))))));
  body.push(h("p", {},
    idx > 0 ? h("a", { class: "btn small", href: `#/g/lesson/${seq.lessons[idx - 1].id}` }, "‹ Previous lesson") : null, " ",
    idx < seq.lessons.length - 1 ? h("a", { class: "btn small", href: `#/g/lesson/${seq.lessons[idx + 1].id}` }, "Next lesson ›") : null));
  body.push(h("p", { class: "muted" }, seq.copyright, ". CC BY 4.0. Shown as the department wrote it."));
  grownShell("#/g", h("div", { "data-strand": l.strand }, body));
}

export async function grownCurriculum() {
  const cat = await catalogue();
  const byCode = new Map();
  for (const s of cat.sequences) for (const l of s.lessons) for (const c of l.codes) {
    if (!byCode.has(c)) byCode.set(c, []);
    byCode.get(c).push({ s, l });
  }
  const strandOf = (c) => ({ LA: "language", LE: "literature", LY: "literacy" }[(c.match(/(LA|LE|LY)\d+$/) || [])[1]] || "literacy");
  const groups = {};
  for (const c of [...byCode.keys()].sort()) (groups[strandOf(c)] = groups[strandOf(c)] || []).push(c);
  const body = [h("h1", {}, "Curriculum"), h("p", { class: "muted" }, "Victorian Curriculum 2.0 English content descriptions used by these lessons, and where they are taught.")];
  for (const st of ["language", "literature", "literacy"]) {
    if (!groups[st]) continue;
    body.push(h("div", { class: "g-card", "data-strand": st }, h("h2", {}, cat.strands[st].label),
      groups[st].map((c) => h("details", {},
        h("summary", {}, h("span", { class: "mono" }, c), cat.codes[c] ? ` ${cat.codes[c]}` : "", ` (${byCode.get(c).length} lessons)`),
        h("ul", {}, byCode.get(c).map(({ s, l }) => h("li", {}, h("a", { href: `#/g/lesson/${l.id}` }, `${s.title}: Lesson ${l.n}`))))))));
  }
  grownShell("#/g/curriculum", body);
}

let allSeqs = null;
async function loadAll() {
  if (allSeqs) return allSeqs;
  const cat = await catalogue();
  allSeqs = await Promise.all(cat.sequences.map((s) => sequence(s.id)));
  return allSeqs;
}

export async function grownSearch(q = "") {
  const input = h("input", { class: "search-box", type: "search", value: q, placeholder: "Search lessons, words, sounds or codes", "aria-label": "Search" });
  const results = h("div", { role: "status", "aria-live": "polite" });
  const run = async () => {
    const term = input.value.trim().toLowerCase();
    if (term.length < 2) { results.replaceChildren(h("p", { class: "muted" }, "Type at least 2 letters.")); return; }
    results.replaceChildren(h("p", { class: "muted" }, "Searching…"));
    const seqs = await loadAll();
    const hits = [];
    for (const s of seqs) for (const l of s.lessons) {
      const hay = [s.title, s.bookTitle || "", l.title, ...l.objectives, ...l.codes, ...l.vocabulary.map((v) => `${v.word} ${v.def}`),
        ...l.child.flatMap((c) => [c.word || "", (c.words || []).join(" "), c.sentence || ""])].join(" \n ").toLowerCase();
      if (hay.includes(term)) hits.push({ s, l });
    }
    results.replaceChildren(h("p", {}, `${hits.length} lesson${hits.length === 1 ? "" : "s"} found`),
      h("ul", { class: "lesson-list" }, hits.slice(0, 200).map(({ s, l }) => h("li", {}, h("a", { href: `#/g/lesson/${l.id}` },
        h("span", { class: "n" }, `LP${String(l.n).padStart(2, "0")}`), h("span", {}, `${s.bookTitle || s.title}: ${l.title}`))))));
  };
  let t;
  input.addEventListener("input", () => { clearTimeout(t); t = setTimeout(run, 250); });
  grownShell("#/g/search", [h("h1", {}, "Search"), input, results]);
  input.focus();
  if (q) run();
}

export async function grownReview() {
  const seqs = await loadAll();
  const cat = await catalogue();
  const body = [h("h1", {}, "To check"), h("p", {}, "Everything VicEnglish wrote for child mode starts as not checked. The full list, with notes, is in REVIEW.md that comes with each release. Answers taken from the department are not listed.")];
  let n = 0;
  for (const s of seqs) {
    const items = [];
    for (const l of s.lessons) for (const st of l.child) {
      const texts = [];
      if (st.text && st.text.key) texts.push(st.text);
      if (st.ican && st.ican.all) texts.push(...st.ican.all.filter((x) => x.key));
      for (const tx of texts) if (!tx.checked) items.push(h("div", { class: "review-item" }, h("span", { class: "mono muted" }, `LP${String(l.n).padStart(2, "0")} `), tx.text));
    }
    const seen = new Set();
    const uniq = items.filter((el) => { const k = el.textContent; if (seen.has(k)) return false; seen.add(k); return true; });
    n += uniq.length;
    if (uniq.length) body.push(h("details", { class: "g-card" }, h("summary", {}, h("strong", {}, `${s.levels.map((x) => levelLabel(cat, x)).join(", ")}: ${s.bookTitle || s.title}`), ` (${uniq.length})`), uniq));
  }
  body.splice(2, 0, h("p", { class: "muted" }, `${n} pieces of child wording to check.`));
  grownShell("#/g/review", body);
}

export async function grownSettings() {
  const cat = await catalogue();
  const have = new Set(cat.sequences.flatMap((s) => s.levels));
  const toggle = (key, label, help, onChange) => {
    const id = `set-${key}`;
    const input = h("input", { type: "checkbox", id, class: "switch", role: "switch" });
    input.checked = Boolean(store.get(key));
    input.addEventListener("change", () => { store.set(key, input.checked); if (onChange) onChange(input.checked); });
    return h("div", { class: "setting" }, h("div", {}, h("label", { for: id }, label), h("div", { class: "help" }, help)), input);
  };
  const levelSel = h("select", { id: "set-level" }, cat.levels.map((l) => h("option", { value: l.id }, `${l.title}${have.has(l.id) ? "" : " (coming soon)"}`)));
  levelSel.value = knownLevel(cat, store.get("level"));
  levelSel.addEventListener("change", () => { store.set("level", levelSel.value); store.set("chosen", true); });
  const voiceNote = h("div", { class: "help" }, audioCount()
    ? `${audioCount()} lines have recorded Australian audio (Natasha, made when the site was built). Other lines use the device's own speech.`
    : "speechSynthesis" in window
    ? (hasAustralianVoice() ? "An Australian English voice was found on this device." : "No Australian English voice was found on this device yet. The device will use its closest English voice. You can add an Australian voice in the device's speech settings.")
    : "This browser has no built-in speech, so read-aloud buttons are hidden.");
  const body = [h("h1", {}, "Settings"),
    h("div", { class: "g-card" },
      h("div", { class: "setting" }, h("div", {}, h("label", { for: "set-level" }, "Child's level"), h("div", { class: "help" }, "Child mode shows this level's lessons.")), levelSel),
      toggle("readAloud", "Read aloud", "Plays recorded Australian English audio served from this site, or the device's own speech with an Australian English voice. Nothing is sent anywhere."),
      toggle("autoRead", "Read each screen out when it opens", "Turn off if your child prefers to tap the speaker button."),
      h("div", { class: "setting" }, h("div", {}, h("label", {}, "Test the voice"), voiceNote), h("button", { type: "button", class: "btn small", onclick: () => speak("G'day! Let's read together.") }, "Play")),
      toggle("save", "Save on this device", "Off by default. When on, the level, settings, finished lessons and writing-pad drawings are kept in this browser's storage on this device only. Turning it off deletes them.")),
    h("div", { class: "g-card" }, h("h2", {}, "Clear"), h("p", {}, "Forget finished lessons and settings on this device. VicEnglish goes back to the welcome page, where your child picks a level."),
      h("button", { type: "button", class: "btn small", onclick: () => { store.clear(); location.hash = "#/"; } }, "Clear everything"))];
  grownShell("#/g/settings", body);
}

export async function grownAbout(gated = true) {
  const cat = await catalogue();
  const years = [...new Set(cat.sequences.map((s) => s.copyright))];
  const body = [h("h1", {}, "About VicEnglish"),
    h("div", { class: "g-card" },
      h("p", {}, "VicEnglish is a free app that turns the Victorian Department of Education's English teaching sequences into calm, one-screen-at-a-time lessons for children, with the department's full lesson plans for grown-ups."),
      h("p", {}, "It is a sister app to VicMath and works the same way. It is not made or endorsed by the department.")),
    h("div", { class: "g-card" }, h("h2", {}, "Attribution"),
      h("p", {}, "The lesson plans, slides text, word lists and success criteria are by the State of Victoria (Department of Education), provided under a ",
        h("a", { href: "https://creativecommons.org/licenses/by/4.0/", target: "_blank", rel: "noopener noreferrer" }, "Creative Commons Attribution 4.0 International licence"), "."),
      h("ul", {}, years.map((y) => h("li", {}, y))),
      h("p", {}, "Changes made by VicEnglish: the department's text is shown as written in grown-up mode. For child mode, VicEnglish rewrites \"We will learn to…\" into \"I'm learning to…\" and \"I can…\" (marked as not yet checked), picks a mix of the department's own questions for the Quick quiz, and adds a few extra letter tiles to spelling screens."),
      h("p", {}, "Third-party pictures, sounds and videos in the department's slides keep their own licences and are not copied into VicEnglish.")),
    h("div", { class: "g-card" }, h("h2", {}, "Privacy"),
      h("p", {}, "No accounts, no tracking, no advertising. The app never contacts any other website while it runs. Read-aloud plays audio files served from this site (recorded when the site is built), or the device's own built-in speech. Saving is off unless you turn it on in Settings, and then it stays on this device. Writing-pad drawings are never sent anywhere, and are forgotten when the lesson closes unless saving is on.")),
    h("div", { class: "g-card" }, h("h2", {}, "Fonts"),
      h("p", {}, "Lexend, Inter and JetBrains Mono, served from this site under the SIL Open Font License 1.1 (see vendor/fonts/LICENSES.txt)."))];
  grownShell("#/g/about", body, { gated });
}
