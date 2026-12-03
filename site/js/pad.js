// "Write here" pad: a full-screen writing canvas for open writing tasks.
// Works with a finger, mouse or stylus (pointer events, pressure when the pen reports it).
// Drawings live in memory for the lesson. They are only written to this device's
// storage when a grown-up has turned on "Save on this device" in Settings.
import { h, svg, announce } from "./util.js";
import { store } from "./store.js";

const COLOURS = [
  { name: "Black", value: "#1B1F2A" },
  { name: "Blue", value: "#2445C4" },
  { name: "Red", value: "#DC2626" },
  { name: "Green", value: "#15803D" },
];
const YOUNG = new Set(["F", "FLA", "FLB", "FLC", "FLD", "L1", "L2"]);

// Strokes are stored with x and y as fractions of the pad's width, so they survive a resize or rotation.
function round(n) { return Math.round(n * 10000) / 10000; }

export function hasDrawing(st) { return Boolean(st.strokes && st.strokes.length); }

export function loadDrawing(st, key) {
  if (st.strokes === undefined) st.strokes = store.padGet(key) || [];
}

export function openPad({ st, key, level, prompt, opener }) {
  loadDrawing(st, key);
  let colour = st.colour || COLOURS[0].value;
  const young = YOUNG.has(level);

  const guide = h("canvas", { class: "pad-guide", "aria-hidden": "true" });
  const ink = h("canvas", { class: "pad-ink", role: "img", "aria-label": "Writing area. Write with your finger or a pen." });
  const area = h("div", { class: "pad-area" }, guide, ink);

  const status = h("div", { class: "sr-only", role: "status", "aria-live": "polite" });
  const say = (t) => { status.textContent = t; };

  const undoBtn = h("button", { type: "button", class: "btn" }, svg("undo"), "Undo");
  const clearBtn = h("button", { type: "button", class: "btn" }, svg("clear"), "Clear");
  const doneBtn = h("button", { type: "button", class: "btn primary" }, svg("tick"), "Done");
  const swatches = COLOURS.map((c) => {
    const b = h("button", { type: "button", class: "swatch", "aria-label": `${c.name} pen`, "aria-pressed": c.value === colour ? "true" : "false" },
      h("span", { "aria-hidden": "true", style: null }));
    b.firstChild.style.background = c.value;
    b.addEventListener("click", () => {
      colour = c.value; st.colour = colour;
      for (const x of swatches) x.setAttribute("aria-pressed", x === b ? "true" : "false");
      say(`${c.name} pen`);
    });
    return b;
  });

  const tools = h("div", { class: "pad-tools" },
    h("div", { class: "pad-colours", role: "group", "aria-label": "Pen colour" }, swatches),
    h("div", { class: "spacer" }), undoBtn, clearBtn, doneBtn);
  const pad = h("div", { class: "pad", role: "dialog", "aria-modal": "true", "aria-label": "Write here" },
    h("div", { class: "pad-prompt", tabindex: "0", role: "region", "aria-label": "The task" }, prompt), area, tools, status);
  const shell = document.querySelector(".child-shell");
  if (shell) pad.dataset.strand = shell.dataset.strand || "literacy";
  document.body.append(pad);
  document.body.classList.add("pad-open");

  // ---- drawing
  let W = 0, H = 0, dpr = 1;
  const gctx = guide.getContext("2d");
  const ictx = ink.getContext("2d");

  function size() {
    const r = area.getBoundingClientRect();
    W = Math.max(1, Math.floor(r.width)); H = Math.max(1, Math.floor(r.height));
    dpr = Math.min(3, window.devicePixelRatio || 1);
    for (const c of [guide, ink]) {
      c.width = Math.round(W * dpr); c.height = Math.round(H * dpr);
      c.style.width = `${W}px`; c.style.height = `${H}px`;
    }
    gctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ictx.setTransform(dpr, 0, 0, dpr, 0, 0);
    drawGuide();
    redraw();
  }

  function line(y, colourStr, width, dash) {
    gctx.beginPath();
    gctx.setLineDash(dash || []);
    gctx.strokeStyle = colourStr; gctx.lineWidth = width;
    gctx.moveTo(12, y + 0.5); gctx.lineTo(W - 12, y + 0.5); gctx.stroke();
  }

  function drawGuide() {
    gctx.clearRect(0, 0, W, H);
    if (young) {
      // Handwriting rows: top line, dotted midline, baseline (darker), with a gap between rows.
      const row = Math.max(84, Math.min(150, H / 3.2));
      const gap = row * 0.45;
      for (let top = 20; top + row <= H - 6; top += row + gap) {
        line(top, "#C7CDD8", 2);
        line(top + row / 2, "#9AA3B5", 2, [3, 9]);
        line(top + row, "#5A6170", 3);
      }
    } else {
      // Ruled lines for older writers.
      const step = Math.max(46, Math.min(64, H / 8));
      for (let y = step; y <= H - 8; y += step) line(y, "#B9C1D0", 2);
    }
  }

  function baseWidth() { return Math.max(3, Math.min(9, W / (young ? 140 : 200))); }

  function paint(s) {
    const pts = s.p;
    const bw = s.w * W;
    ictx.strokeStyle = s.c; ictx.fillStyle = s.c;
    ictx.lineCap = "round"; ictx.lineJoin = "round"; ictx.setLineDash([]);
    if (pts.length === 1) {
      ictx.beginPath(); ictx.arc(pts[0][0] * W, pts[0][1] * W, (bw * (pts[0][2] || 1)) / 2, 0, Math.PI * 2); ictx.fill();
      return;
    }
    for (let k = 1; k < pts.length; k++) {
      const a = pts[k - 1], b = pts[k];
      ictx.beginPath();
      ictx.lineWidth = bw * ((a[2] || 1) + (b[2] || 1)) / 2;
      ictx.moveTo(a[0] * W, a[1] * W); ictx.lineTo(b[0] * W, b[1] * W); ictx.stroke();
    }
  }

  function redraw() {
    ictx.clearRect(0, 0, W, H);
    for (const s of st.strokes) paint(s);
  }

  function save() { store.padSet(key, st.strokes); }

  let cur = null, curId = null, penSeen = false;
  const pt = (e) => {
    const r = ink.getBoundingClientRect();
    const p = e.pointerType === "pen" && e.pressure > 0 ? Math.max(0.35, Math.min(1.8, 0.3 + e.pressure * 1.4)) : 1;
    return [round((e.clientX - r.left) / W), round((e.clientY - r.top) / W), round(p)];
  };
  ink.addEventListener("pointerdown", (e) => {
    if (e.pointerType === "pen") penSeen = true;
    if (penSeen && e.pointerType === "touch") return; // palm or resting hand while using a pen
    if (cur || (e.pointerType === "mouse" && e.button !== 0)) return;
    e.preventDefault();
    try { ink.setPointerCapture(e.pointerId); } catch (_) { /* ignore */ }
    curId = e.pointerId;
    cur = { c: colour, w: round(baseWidth() / W), p: [pt(e)] };
    st.strokes.push(cur);
    st.cleared = null;
    paint(cur);
  });
  ink.addEventListener("pointermove", (e) => {
    if (!cur || e.pointerId !== curId) return;
    e.preventDefault();
    const events = e.getCoalescedEvents ? e.getCoalescedEvents() : [e];
    const start = Math.max(0, cur.p.length - 1);
    for (const ev of (events.length ? events : [e])) cur.p.push(pt(ev));
    // paint just the new segments
    const part = { c: cur.c, w: cur.w, p: cur.p.slice(start) };
    if (part.p.length > 1) paint(part);
  });
  const end = (e) => {
    if (!cur || e.pointerId !== curId) return;
    cur = null; curId = null;
    save();
  };
  ink.addEventListener("pointerup", end);
  ink.addEventListener("pointercancel", end);
  ink.addEventListener("contextmenu", (e) => e.preventDefault());

  undoBtn.addEventListener("click", () => {
    if (st.cleared && st.cleared.length && !st.strokes.length) {
      st.strokes = st.cleared; st.cleared = null; say("Writing back");
    } else if (st.strokes.length) {
      st.strokes.pop(); say("Undone");
    } else { say("Nothing to undo"); }
    redraw(); save();
  });
  clearBtn.addEventListener("click", () => {
    if (!st.strokes.length) { say("The page is already clear"); return; }
    st.cleared = st.strokes; st.strokes = [];
    redraw(); save(); say("Cleared. Press Undo to bring it back.");
  });

  const ro = "ResizeObserver" in window ? new ResizeObserver(() => size()) : null;
  if (ro) ro.observe(area); else window.addEventListener("resize", size);

  function close() {
    if (ro) ro.disconnect(); else window.removeEventListener("resize", size);
    document.removeEventListener("keydown", onKey, true);
    pad.remove();
    document.body.classList.remove("pad-open");
    if (opener && opener.isConnected) {
      opener.replaceChildren(svg("pencil"), hasDrawing(st) ? "Keep writing" : "Write here");
      opener.focus();
    }
    announce(hasDrawing(st) ? "Writing kept" : "Writing pad closed");
  }
  doneBtn.addEventListener("click", close);

  // Keep keyboard focus inside the pad; Escape closes it.
  function onKey(e) {
    if (e.key === "Escape") { e.preventDefault(); close(); return; }
    if (e.key === "z" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); undoBtn.click(); return; }
    if (e.key !== "Tab") return;
    const f = [...pad.querySelectorAll("button:not([disabled]), a[href], [tabindex=\"0\"]")];
    if (!f.length) return;
    const first = f[0], last = f[f.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    else if (!pad.contains(document.activeElement)) { e.preventDefault(); first.focus(); }
  }
  document.addEventListener("keydown", onKey, true);

  size();
  doneBtn.focus({ preventScroll: true });
  return { close };
}
