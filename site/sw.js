// Service worker: caches the app shell for offline use. Bump VERSION every release.
const VERSION = "2026-12-22-6";
const SHELL = [
  "./",
  "index.html",
  "css/app.css",
  "js/app.js",
  "js/util.js",
  "js/store.js",
  "js/speech.js",
  "js/gate.js",
  "js/child.js",
  "js/grown.js",
  "js/pad.js",
  "data/catalogue.json",
  "img/logo.svg",
  "img/logo-full.svg",
  "img/icon-180.png",
  "img/icon-512.png",
  "vendor/fonts/lexend.woff2",
  "vendor/fonts/inter.woff2",
  "vendor/fonts/jetbrains-mono.woff2",
  "manifest.webmanifest",
];
const CACHE = `vicenglish-${VERSION}`;

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k.startsWith("vicenglish-") && k !== CACHE).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== self.location.origin) return;
  // Network first for data (so new packs show up), cache first for everything else.
  if (url.pathname.includes("/data/") || url.pathname.endsWith("/audio/index.json") || url.pathname.endsWith("/audio/sounds/index.json")) {
    e.respondWith(fetch(e.request).then((r) => {
      const copy = r.clone();
      if (r.ok) caches.open(CACHE).then((c) => c.put(e.request, copy));
      return r;
    }).catch(() => caches.match(e.request)));
    return;
  }
  e.respondWith(caches.match(e.request).then((hit) => hit || fetch(e.request).then((r) => {
    const copy = r.clone();
    if (r.ok) caches.open(CACHE).then((c) => c.put(e.request, copy));
    return r;
  })));
});
