"""Validate the built site: JSON schema, content checks and the no-third-party rule.

Usage: python3 -I tools/validate.py [site dir]   (default: site)
Exit code 1 on any error. Runs in the GitHub Action before deploy.
"""
import glob
import json
import os
import re
import sys

import jsonschema

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
SITE = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "site")

errors = []
warnings = []


def err(msg):
    errors.append(msg)


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


# ------------------------------------------------------------------ schema + content
schema = load(os.path.join(REPO, "schema", "sequence.schema.json"))
validator = jsonschema.Draft202012Validator(schema)
cat = load(os.path.join(SITE, "data", "catalogue.json"))
level_ids = {l["id"] for l in cat["levels"]}
seen_ids = set()
US_SPELLINGS = re.compile(r"\b(color|center|organize|realize|favorite|behavior|practicing|mom)\b", re.I)

for entry in cat["sequences"]:
    p = os.path.join(SITE, "data", "sequences", f"{entry['id']}.json")
    if not os.path.exists(p):
        err(f"{entry['id']}: catalogue entry has no sequence file")
        continue
    seq = load(p)
    for e in validator.iter_errors(seq):
        err(f"{seq.get('id')}: schema: {'/'.join(map(str, e.path))}: {e.message[:200]}")
    if seq["id"] in seen_ids:
        err(f"{seq['id']}: duplicate id")
    seen_ids.add(seq["id"])
    for lv in seq["levels"]:
        if lv not in level_ids:
            err(f"{seq['id']}: unknown level {lv}")
    if len(entry["lessons"]) != len(seq["lessons"]):
        err(f"{seq['id']}: catalogue lesson count differs")
    nums = [l["n"] for l in seq["lessons"]]
    if len(set(nums)) != len(nums):
        err(f"{seq['id']}: repeated lesson numbers {nums}")
    if seq["kind"] == "text" and not (seq.get("mentorText") or {}).get("citation"):
        warnings.append(f"{seq['id']}: no mentor text citation")
    for l in seq["lessons"]:
        types = [s["type"] for s in l["child"]]
        if types[-1] != "end":
            err(f"{l['id']}: child mode does not finish with an end screen")
        for s in l["child"]:
            if s["type"] == "spell":
                if "".join(s["graphemes"]).lower() != s["word"].lower():
                    err(f"{l['id']}: spelling tiles {s['graphemes']} do not make '{s['word']}'")
                for g in s["graphemes"]:
                    if s["tiles"].count(g) < s["graphemes"].count(g):
                        err(f"{l['id']}: tile '{g}' missing for '{s['word']}'")
            if s["type"] == "claps":
                if s["answer"] != len(s["parts"]) or s["answer"] not in s["options"]:
                    err(f"{l['id']}: syllable answer does not match its parts for '{s['word']}'")
            if s["type"] == "yesno" and s.get("source") != "department":
                err(f"{l['id']}: yes/no item without a department answer")
            # app-written text must carry a checked flag (schema) and Australian spelling
            texts = []
            if isinstance(s.get("text"), dict):
                texts.append(s["text"]["text"])
            for lv, items in (s.get("ican") or {}).items():
                for it in items:
                    if "checked" not in it:
                        err(f"{l['id']}: 'I can' item without a checked flag")
                    if it.get("source") != "department":
                        texts.append(it["text"])
            for t in texts:
                if US_SPELLINGS.search(t):
                    err(f"{l['id']}: US spelling in app-written text: {t}")
            if s["type"] in ("fluency",) and len(s["lines"]) != len(s["speak"]):
                err(f"{l['id']}: fluency speak flags do not match lines")

# ------------------------------------------------------------------ third-party / CSP checks
index = open(os.path.join(SITE, "index.html"), encoding="utf-8").read()
m = re.search(r'http-equiv="Content-Security-Policy" content="([^"]+)"', index)
if not m:
    err("index.html: no Content-Security-Policy meta tag")
else:
    csp = m.group(1)
    for d in ("default-src 'self'", "script-src 'self'", "connect-src 'self'", "font-src 'self'", "img-src 'self'"):
        if d not in csp:
            err(f"CSP is missing {d}")
    if re.search(r"https?:", csp) or "unsafe-inline" in csp or "unsafe-eval" in csp:
        err("CSP allows another site or inline code")

EXT = re.compile(r"""(?:src|href)\s*=\s*["']\s*(https?:)?//""", re.I)
FETCH_EXT = re.compile(r"""(fetch|import|importScripts|new\s+(?:Worker|EventSource|WebSocket))\s*\(\s*["'`](?:https?:)?//""")
CSS_EXT = re.compile(r"""(url\(\s*["']?(?:https?:)?//|@import\s+(?:url\()?["']?(?:https?:)?//)""", re.I)
for path in glob.glob(os.path.join(SITE, "**", "*"), recursive=True):
    if os.path.isdir(path):
        continue
    rel = os.path.relpath(path, SITE)
    if rel.startswith("data/"):
        continue  # data holds the department's own links, shown as plain links only
    if path.endswith((".html", ".js", ".css", ".webmanifest")):
        txt = open(path, encoding="utf-8").read()
        if path.endswith(".html") and EXT.search(txt):
            err(f"{rel}: loads something from another site")
        if path.endswith(".js") and FETCH_EXT.search(txt):
            err(f"{rel}: requests another site")
        if path.endswith(".css") and CSS_EXT.search(txt):
            err(f"{rel}: CSS loads from another site")
        if path.endswith(".js") and re.search(r"\.innerHTML\s*=|insertAdjacentHTML|document\.write", txt):
            err(f"{rel}: uses innerHTML-style insertion")
    if path.lower().endswith(".zip") or path.lower().endswith((".pptx", ".docx", ".xlsx")):
        err(f"{rel}: raw department files must not be in the site")

# speech must always ask for en-AU
sp = open(os.path.join(SITE, "js", "speech.js"), encoding="utf-8").read()
if 'u.lang = "en-AU"' not in sp:
    err("speech.js: utterances must set lang en-AU")

# every phonics letter tile has its sound clip ("sss… sun"), made by tools/make_sounds.py
snd_dir = os.path.join(SITE, "audio", "sounds")
if os.path.exists(os.path.join(snd_dir, "index.json")):
    clips = load(os.path.join(snd_dir, "index.json")).get("clips", {})
    missing = set()
    for f in glob.glob(os.path.join(SITE, "data", "sequences", "*.json")):
        for lesson in load(f)["lessons"]:
            for st in lesson.get("child", []):
                pairs = []
                if st["type"] == "gpcs":
                    pairs = list(zip(st["gpcs"], st["sounds"]))
                elif st["type"] == "newGpc":
                    pairs = [(st["gpc"], s) for s in st.get("sounds", [])[:1]]
                for g, s in pairs:
                    k = f"{g}-{s.strip('/')}"
                    if k not in clips or not os.path.exists(os.path.join(snd_dir, f"{k}.mp3")):
                        missing.add(k)
    if missing:
        err(f"letter sounds: no clip for {', '.join(sorted(missing))} (add them to tools/sounds_table.py and run tools/make_sounds.py)")
else:
    warnings.append("no letter-sound clips (site/audio/sounds/index.json)")

# each "New sound" screen teaches something new: the same letters with the same sound twice means a
# later set is playing an earlier set's sound (ie in chief for ie in tie)
taught = {}
for s in cat["sequences"]:
    for lesson in load(os.path.join(SITE, "data", "sequences", f"{s['id']}.json"))["lessons"]:
        for st in lesson.get("child", []):
            if st["type"] == "newGpc":
                k = (st["gpc"], *st["sounds"][:1])
                if k in taught:
                    err(f"{lesson['id']}: teaches {' '.join(k)} as new, but {taught[k]} already did (see SET_SOUNDS in tools/build_content.py)")
                taught.setdefault(k, lesson["id"])

# service worker version present
sw = open(os.path.join(SITE, "sw.js"), encoding="utf-8").read()
if not re.search(r'const VERSION = "[^"]+"', sw):
    err("sw.js: no VERSION")

for w in warnings:
    print("warning:", w)
if errors:
    for e in errors[:200]:
        print("error:", e)
    print(f"{len(errors)} errors")
    sys.exit(1)
print(f"OK: {len(cat['sequences'])} sequences, {sum(len(s['lessons']) for s in cat['sequences'])} lessons valid.")
