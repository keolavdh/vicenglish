// Read-aloud. First choice: audio files made at build time (Azure Speech, en-AU-NatashaNeural)
// and served from this site, listed in audio/index.json. If a line has no file, the device's own
// built-in speech (speechSynthesis) reads it with lang en-AU. Devices never contact Azure.
import { store } from "./store.js";

const synth = typeof window !== "undefined" && "speechSynthesis" in window ? window.speechSynthesis : null;
let voice = null;
let audioIndex = null; // { voice, files: Set }
let player = null;
let seq = 0;

function pickVoice() {
  if (!synth) return;
  const vs = synth.getVoices() || [];
  voice = vs.find((v) => v.lang === "en-AU" && v.localService)
    || vs.find((v) => v.lang === "en-AU")
    || vs.find((v) => /en[-_]AU/i.test(v.lang))
    || null;
}
if (synth) {
  pickVoice();
  if (typeof synth.addEventListener === "function") synth.addEventListener("voiceschanged", pickVoice);
}

const ready = fetch("audio/index.json", { credentials: "same-origin" })
  .then((r) => (r.ok ? r.json() : null))
  .then((j) => { if (j && Array.isArray(j.files)) audioIndex = { voice: j.voice, files: new Set(j.files) }; })
  .catch(() => {});

// Letter sounds for the phonics tiles ("sss… sun"), made by tools/make_sounds.py.
let soundClips = null; // Set of "<gpc>-<sound>" keys
const soundsReady = fetch("audio/sounds/index.json", { credentials: "same-origin" })
  .then((r) => (r.ok ? r.json() : null))
  .then((j) => { if (j && j.clips) soundClips = new Set(Object.keys(j.clips)); })
  .catch(() => {});

export function soundKey(gpc, sound) {
  return `${gpc}-${String(sound || "").replace(/\//g, "")}`;
}

// Play the sound for a letter tile, then its example word. Returns false if there is no clip.
export async function playSound(gpc, sound) {
  if (!store.get("readAloud")) return false;
  stop();
  const my = ++seq;
  await soundsReady;
  if (my !== seq) return false;
  const k = soundKey(gpc, sound);
  if (!soundClips || !soundClips.has(k)) return false;
  player = new Audio(`audio/sounds/${encodeURIComponent(k)}.mp3`);
  player.play().catch(() => {});
  return true;
}

export function canSpeak() {
  return store.get("readAloud") && (Boolean(synth) || Boolean(audioIndex && audioIndex.files.size));
}

export function hasAustralianVoice() {
  return Boolean(voice) || Boolean(audioIndex && audioIndex.files.size);
}

export function audioCount() {
  return audioIndex ? audioIndex.files.size : 0;
}

// Must match tools/speech_texts.py clean().
function clean(text) {
  return String(text).replace(/\/[^/\s]{1,6}\//g, "").replace(/[‘’“”]/g, "").trim();
}

async function nameFor(text) {
  if (!audioIndex || !crypto || !crypto.subtle) return null;
  const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(`${audioIndex.voice}|${text}`));
  const hex = [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("").slice(0, 20);
  return audioIndex.files.has(hex) ? hex : null;
}

function speakDevice(text, opts) {
  if (!synth) return;
  synth.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.lang = "en-AU";
  if (voice) u.voice = voice;
  u.rate = opts.rate || store.get("rate") || 0.9;
  u.pitch = 1;
  synth.speak(u);
}

export async function speak(text, opts = {}) {
  if (!store.get("readAloud") || !text) return;
  // Never speak phoneme notation like /p/: it would come out as letter names.
  const c = clean(text);
  if (!c) return;
  stop();
  const my = ++seq;
  await ready;
  const name = await nameFor(c).catch(() => null);
  if (my !== seq) return; // something newer was asked for
  if (name) {
    player = new Audio(`audio/${name}.mp3`);
    player.play().catch(() => speakDevice(c, opts));
    return;
  }
  speakDevice(c, opts);
}

export function stop() {
  seq++;
  if (player) { player.pause(); player = null; }
  if (synth) synth.cancel();
}
