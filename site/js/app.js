import { h } from "./util.js";
import { childHome, childSequence, childPlayer, childWelcome } from "./child.js";
import { grownLevel, grownSequence, grownLesson, grownCurriculum, grownSearch, grownReview, grownSettings, grownAbout } from "./grown.js";
import { parentGate } from "./gate.js";
import { stop } from "./speech.js";

let grownUnlocked = false; // memory only: a reload goes back to child mode
let lastChildHash = "#/";

async function route() {
  const hash = location.hash || "#/";
  const parts = hash.replace(/^#\/?/, "").split("/").map(decodeURIComponent);
  stop();
  try {
    if (parts[0] === "g") {
      if (!grownUnlocked) {
        const ok = await parentGate();
        if (!ok) { location.hash = lastChildHash; return; }
        grownUnlocked = true;
      }
      const [, view, ...rest] = parts;
      if (!view) return grownLevel();
      if (view === "level") return grownLevel(rest[0]);
      if (view === "seq") return grownSequence(rest[0]);
      if (view === "lesson") return grownLesson(rest.join("/"));
      if (view === "curriculum") return grownCurriculum();
      if (view === "search") return grownSearch(rest.join("/"));
      if (view === "review") return grownReview();
      if (view === "settings") return grownSettings();
      if (view === "about") return grownAbout(true);
      return grownLevel();
    }
    // Leaving grown-up mode needs no gate, but re-entering asks again.
    grownUnlocked = false;
    lastChildHash = hash;
    const [view, a, b] = parts;
    if (!view || view === "home") return childHome(Number(a) || 0);
    if (view === "welcome") return childWelcome();
    if (view === "seq") return childSequence(a, Number(b) || 0);
    if (view === "play") return childPlayer({ seqId: a, lessonId: `${a}/${b}` });
    if (view === "quiz") return childPlayer({ seqId: a, quiz: true });
    if (view === "about") return grownAbout(false);
    location.hash = "#/";
  } catch (err) {
    console.error(err);
    document.getElementById("app").replaceChildren(h("div", { class: "g-main" }, h("h1", {}, "Something went wrong"),
      h("p", {}, "That page could not be loaded. "), h("a", { class: "btn", href: "#/" }, "Go home")));
  }
}

window.addEventListener("hashchange", route);
route();

if ("serviceWorker" in navigator && location.protocol !== "file:") {
  window.addEventListener("load", () => { navigator.serviceWorker.register("sw.js").catch(() => {}); });
}
