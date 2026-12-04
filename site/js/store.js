// Settings and progress. Saving is OFF by default: everything lives in memory only.
// When the grown-up turns saving on, it is written to localStorage on this device only.

const KEY = "vicenglish.v1";
const defaults = {
  save: false,
  level: "F",
  chosen: false, // false until a level is picked: the app opens on the welcome page
  readAloud: true,
  autoRead: true,
  rate: 0.9,
  done: {},     // lessonId -> { score, total, at }
  checked: {},  // review keys the grown-up has looked at (device only)
};

let state = { ...defaults };
try {
  const raw = localStorage.getItem(KEY);
  if (raw) {
    const saved = JSON.parse(raw);
    // Saved before the welcome page existed: the level was already picked.
    if (saved && saved.save) state = { ...defaults, chosen: Boolean(saved.level), ...saved };
  }
} catch (_) { /* storage blocked: stay in memory */ }

const PAD = "vicenglish.pad.";

function dropPads() {
  try {
    const keys = [];
    for (let i = 0; i < localStorage.length; i++) { const k = localStorage.key(i); if (k && k.startsWith(PAD)) keys.push(k); }
    keys.forEach((k) => localStorage.removeItem(k));
  } catch (_) { /* ignore */ }
}

function persist() {
  try {
    if (state.save) localStorage.setItem(KEY, JSON.stringify(state));
    else { localStorage.removeItem(KEY); dropPads(); }
  } catch (_) { /* ignore */ }
}

// Saving was never turned on (or was turned off): make sure no old drawings linger.
if (!state.save) dropPads();

export const store = {
  get(k) { return state[k]; },
  set(k, v) { state[k] = v; persist(); },
  markDone(lessonId, score, total) {
    state.done = { ...state.done, [lessonId]: { score, total, at: Date.now() } };
    persist();
  },
  // Writing-pad drawings: only kept when saving is on, one entry per lesson screen.
  padGet(key) {
    if (!state.save) return null;
    try { const raw = localStorage.getItem(PAD + key); return raw ? JSON.parse(raw) : null; } catch (_) { return null; }
  },
  padSet(key, strokes) {
    if (!state.save) return;
    try {
      if (strokes && strokes.length) localStorage.setItem(PAD + key, JSON.stringify(strokes));
      else localStorage.removeItem(PAD + key);
    } catch (_) { /* storage full or blocked: keep it in memory only */ }
  },
  isDone(lessonId) { return Boolean(state.done[lessonId]); },
  clear() {
    const keepSave = false;
    state = { ...defaults, save: keepSave };
    try { localStorage.removeItem(KEY); } catch (_) { /* ignore */ }
    dropPads();
  },
};
