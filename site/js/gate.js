// Parental gate (Apple's recommended pattern): a multiplication question written in words,
// answered on a number keypad. Not a long press.
import { h, NUMBER_WORDS } from "./util.js";

export function parentGate() {
  return new Promise((resolve) => {
    const a = 12 + Math.floor(Math.random() * 8); // 12-19
    const b = 6 + Math.floor(Math.random() * 4);  // 6-9
    let typed = "";
    const out = h("output", { "aria-live": "polite", "aria-label": "Your answer" });
    const msg = h("div", { class: "msg", role: "status" });
    const dlg = h("dialog", { "aria-labelledby": "gate-title", class: "gate-dialog" });
    const done = (ok) => { dlg.close(); dlg.remove(); resolve(ok); };
    const key = (d) => { if (typed.length < 4) { typed += d; out.textContent = typed; } };
    const pad = h("div", { class: "keypad" },
      ["1", "2", "3", "4", "5", "6", "7", "8", "9"].map((d) => h("button", { type: "button", onclick: () => key(d) }, d)),
      h("button", { type: "button", "aria-label": "Delete", onclick: () => { typed = typed.slice(0, -1); out.textContent = typed; } }, "⌫"),
      h("button", { type: "button", onclick: () => key("0") }, "0"),
      h("button", { type: "button", "aria-label": "Clear", onclick: () => { typed = ""; out.textContent = ""; } }, "C"));
    const submit = () => {
      if (Number(typed) === a * b) done(true);
      else { msg.textContent = "That's not right. Please try again."; typed = ""; out.textContent = ""; }
    };
    dlg.append(h("div", { class: "gate" },
      h("h2", { id: "gate-title" }, "For grown-ups"),
      h("p", { class: "q" }, `What is ${NUMBER_WORDS[a]} multiplied by ${NUMBER_WORDS[b]}?`),
      out, pad, msg,
      h("div", { class: "actions" },
        h("button", { type: "button", class: "btn small", onclick: () => done(false) }, "Cancel"),
        h("button", { type: "button", class: "btn small primary", onclick: submit }, "Enter"))));
    dlg.addEventListener("cancel", (e) => { e.preventDefault(); done(false); });
    dlg.addEventListener("keydown", (e) => {
      if (/^[0-9]$/.test(e.key)) { key(e.key); e.preventDefault(); }
      else if (e.key === "Backspace") { typed = typed.slice(0, -1); out.textContent = typed; e.preventDefault(); }
      else if (e.key === "Enter" && typed) { submit(); e.preventDefault(); }
    });
    document.body.append(dlg);
    dlg.showModal();
    dlg.querySelector(".keypad button").focus();
  });
}
