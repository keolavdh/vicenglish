"""Build the site's data from extracted pack JSON.

Usage: python3 -I tools/build_content.py <extracted dir> <site/data dir>

Writes site/data/catalogue.json and site/data/sequences/<id>.json.

Child-mode wording written for the app comes from simple, predictable rewrites of the
department's own sentences. Each one carries checked: false until it is confirmed in
content/child-wording.json (key -> {"text": ..., "checked": true}).
"""
import glob
import hashlib
import json
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)

LEVELS = (
    [{"id": f"FL{c}", "label": f"Level {c}", "title": f"Foundation Level {c}", "group": "Foundation Levels A–D"} for c in "ABCD"]
    + [{"id": "F", "label": "Foundation", "title": "Foundation", "group": "Foundation"}]
    + [{"id": f"L{n}", "label": f"Level {n}", "title": f"Level {n}", "group": "Levels 1–6"} for n in range(1, 7)]
)

STRANDS = {"LA": "language", "LE": "literature", "LY": "literacy"}
CODE_PARTS = re.compile(r"VC2E(F[A-D]?|\d+A?)(LA|LE|LY)\d+")

YOUNG = {"F", "L1", "FLA", "FLB", "FLC", "FLD"}
MADE_BY = "Made by VicEnglish, not from the department"


def strip_md(s):
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s or "")
    return s.replace("**", "").strip()


def load_wording():
    p = os.path.join(REPO, "content", "child-wording.json")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return {}


WORDING = load_wording()
WORDING_USED = set()


def authored(key, text):
    """App-written text. Confirmed wording in content/child-wording.json wins."""
    if key in WORDING:
        WORDING_USED.add(key)
        w = WORDING[key]
        return {"text": w.get("text", text), "checked": bool(w.get("checked")), "key": key}
    return {"text": text, "checked": False, "key": key}


def strand_of(codes):
    counts = {}
    for c in codes:
        m = CODE_PARTS.match(c)
        if m:
            s = STRANDS[m.group(2)]
            counts[s] = counts.get(s, 0) + 1
    if not counts:
        return "literacy"
    return max(sorted(counts), key=lambda k: counts[k])


def child_learning(obj):
    t = strip_md(obj)
    t = re.sub(r"^We will learn to\s+", "I'm learning to ", t)
    t = re.sub(r"^We will\s+", "I will ", t)
    t = re.sub(r"^We are learning to\s+", "I'm learning to ", t)
    t = re.sub(r"^We are learning about\s+", "I'm learning about ", t)
    t = re.sub(r"^We are learning\s+", "I'm learning ", t)
    t = t.replace(" our ", " my ").replace(" we ", " I ")
    t = t.replace("independently", "on my own")
    return t


def child_ican(obj):
    t = strip_md(obj)
    t = re.sub(r"^We will learn to\s+", "I can ", t)
    t = re.sub(r"^We will\s+", "I can ", t)
    t = re.sub(r"^We are learning to\s+", "I can ", t)
    t = t.replace("independently", "on my own").replace(" our ", " my ")
    return t


def rng_for(*parts):
    h = hashlib.sha256("|".join(parts).encode()).hexdigest()
    return random.Random(int(h[:12], 16))


def guess_graphemes(word, pool):
    """Split a word into graphemes using known GPCs (longest match first)."""
    pool = sorted({g.lower() for g in pool if g and g.isalpha()}, key=len, reverse=True)
    w = word.lower()
    out = []
    i = 0
    while i < len(w):
        for g in pool:
            if w.startswith(g, i):
                out.append(word[i:i + len(g)])
                i += len(g)
                break
        else:
            out.append(word[i])
            i += 1
    return out


# The department's slides list every sound a grapheme has had so far, older sound first, and write
# both the short oo (book) and the long oo (moon) as /oo/. Taking the first sound is right except
# where a set teaches a second sound. (grapheme, first set, last set) -> the sound in those sets.
# "oo" is short from Set 18 until Set 23 teaches the long sound.
SET_SOUNDS = {("ie", 16, 16): "/ie/", ("ow", 21, 21): "/ou/", ("oo", 18, 22): "/uu/"}


def tile_sounds(seq, act):
    """The one sound a letter tile plays in this set, as a list (empty if the slide gives none)."""
    m = re.search(r"Set (\d+)$", seq["title"])
    n = int(m.group(1)) if m else 0
    for (gpc, first, last), sound in SET_SOUNDS.items():
        if act["gpc"] == gpc and first <= n <= last:
            return [sound]
    return act["sounds"][:1]


def phonics_steps(seq, lesson, gpc_pool, set_pool, issues):
    sid = seq["id"]
    lid = lesson["id"]
    acts = lesson.get("slides", [])
    steps = []
    auto = []

    objs = lesson["objectives"]
    young = any(lv in YOUNG for lv in seq["levels"])
    if objs:
        if young:
            steps.append({"type": "intro", "text": authored(f"{lid}/intro", child_learning(objs[0]))})
        else:
            steps.append({"type": "intro", "text": {"text": strip_md(objs[0]), "checked": True, "key": f"{lid}/intro", "source": "department"}})

    read_g = [a for a in acts if a["kind"] == "readGpc"]
    if read_g:
        gp = []
        for a in read_g:
            if a["gpc"] not in gp:
                gp.append(a["gpc"])
        steps.append({"type": "gpcs", "gpcs": gp, "sounds": [" ".join(tile_sounds(seq, a)) for a in read_g]})
    for a in [a for a in acts if a["kind"] == "newGpc"]:
        steps.append({"type": "newGpc", "gpc": a["gpc"], "sounds": tile_sounds(seq, a)})

    for mode in ("rhyme", "alliteration"):
        allp = [a for a in acts if a["kind"] == f"{mode}Pair"]
        ups = [a for a in allp if a["answer"]]
        downs = [a for a in allp if not a["answer"]]
        pairs = sorted(ups[:3] + downs[:2], key=lambda a: a["slide"])
        if downs:  # mix them so the answer is not always the same
            r = rng_for(lid, mode)
            r.shuffle(pairs)
        for a in pairs:
            item = {"type": "yesno", "mode": mode, "words": a["words"], "answer": a["answer"],
                    "source": "department", "why": a.get("why", ""), "id": f"{lid}/s{a['slide']}"}
            steps.append(item)
            auto.append(item)
        ones = [a for a in acts if a["kind"] == f"{mode}Word"][:2]
        for a in ones:
            steps.append({"type": "sayWord", "mode": mode, "word": a["word"]})

    for a in [a for a in acts if a["kind"] == "syllables"][:4]:
        n = len(a["parts"])
        if "".join(a["parts"]).lower() != a["word"].lower():
            issues.append(f"LP{lesson['n']:02d} slide {a['slide']}: syllable word '{a['word']}' does not match its split '{' '.join(a['parts'])}' (looks like a typo); left out of child mode.")
            continue
        if not (1 <= n <= 4):
            issues.append(f"LP{lesson['n']:02d} slide {a['slide']}: '{a['word']}' has {n} syllables; left out of child mode.")
            continue
        item = {"type": "claps", "word": a["word"], "parts": a["parts"], "answer": n, "options": [1, 2, 3, 4],
                "source": "department", "id": f"{lid}/s{a['slide']}"}
        steps.append(item)
        auto.append(item)

    words = []
    seen = set()
    for a in acts:
        if a["kind"] in ("word", "spellWord", "readWord"):
            k = a["word"].lower()
            if k in seen:
                continue
            seen.add(k)
            words.append(a)
    is_assess = bool(lesson.get("assessment"))
    main_words = [a for a in words if a["kind"] == "word"]
    limit = 6 if is_assess else 4
    for a in main_words[:limit]:
        steps.append({"type": "read", "word": a["word"], "graphemes": a.get("graphemes") or list(a["word"])})
    for a in main_words[:limit]:
        gps = a.get("graphemes") or []
        if not gps:
            gps = guess_graphemes(a["word"], gpc_pool)
            if len(gps) != len(a.get("sounds") or gps):
                continue
        r = rng_for(lid, a["word"])
        extra = [g for g in sorted(set_pool) if g.lower() not in {x.lower() for x in gps} and g.isalpha()]
        r.shuffle(extra)
        tiles = list(gps) + extra[:3]
        r.shuffle(tiles)
        item = {"type": "spell", "word": a["word"], "graphemes": gps, "tiles": tiles,
                "source": "department", "id": f"{lid}/spell-{a['word'].lower()}"}
        steps.append(item)
        auto.append(item)

    hfw = []
    for a in acts:
        if a["kind"] in ("hfwNew", "hfwRead") and a["word"] not in hfw:
            hfw.append(a["word"])
    if hfw:
        steps.append({"type": "hfw", "words": hfw[:8]})

    dic = [a for a in acts if a["kind"] == "dictation"]
    if dic:
        steps.append({"type": "dictation", "sentence": dic[0]["sentence"]})

    flu = lesson.get("fluencyText") or next((a["lines"] for a in acts if a["kind"] == "fluency"), None)
    if flu:
        steps.append({"type": "fluency", "lines": flu, "speak": [line_speakable(l) for l in flu]})

    if young:
        ican = [authored(f"{lid}/ican{i + 1}", child_ican(o)) for i, o in enumerate(objs)]
    else:
        ican = [{"text": strip_md(o), "checked": True, "source": "department"} for o in objs]
    steps.append({"type": "end", "ican": {"all": ican}})
    return steps, auto


def line_speakable(line):
    toks = [t for t in re.split(r"[,\s]+", line) if t]
    if not toks:
        return False
    # speak only if most tokens are real words (2+ letters, not a single grapheme list)
    longish = [t for t in toks if len(re.sub(r"[^A-Za-z]", "", t)) >= 2]
    return len(longish) >= max(1, len(toks) // 2) and not all(len(t) <= 2 for t in toks)


def text_steps(seq, lesson):
    lid = lesson["id"]
    steps = []
    objs = lesson["objectives"]
    if objs:
        steps.append({"type": "intro", "text": authored(f"{lid}/intro", child_learning(objs[0]))})
    steps.append({"type": "book", "title": seq["bookTitle"],
                  "text": authored(f"{seq['id']}/book", "Get the book. Read it with your grown-up.")})
    for v in lesson["vocabulary"]:
        if not v["word"]:
            continue
        steps.append({"type": "vocab", "word": v["word"], "def": v["def"]})
    ican = {}
    for lv, items in lesson["success"].items():
        ican[lv] = [{"text": strip_md(t), "checked": True, "source": "department"} for t in items]
    steps.append({"type": "end", "ican": ican})
    return steps


LEVEL_ORDER = {l["id"]: i for i, l in enumerate(LEVELS)}


def skills_steps(seq, lesson):
    """Lighter touch: the department's own student wording, with child rewrites only for the youngest levels."""
    lid = lesson["id"]
    young = any(lv in YOUNG for lv in seq["levels"])
    steps = []
    objs = lesson["objectives"]
    if objs:
        if young:
            steps.append({"type": "intro", "text": authored(f"{lid}/intro", child_learning(objs[0]))})
        else:
            steps.append({"type": "intro", "text": {"text": strip_md(objs[0]), "checked": True, "key": f"{lid}/intro", "source": "department"}})
    for v in lesson["vocabulary"]:
        if v["word"]:
            steps.append({"type": "vocab", "word": v["word"], "def": v["def"]})
    for lines in (lesson.get("practice") or [])[:2]:
        steps.append({"type": "task", "title": lines[0], "lines": lines[1:], "source": "department"})
    sc = lesson["success"].get("all") or [t for v in lesson["success"].values() for t in v]
    if sc:
        ican = {"all": [{"text": strip_md(t), "checked": True, "source": "department"} for t in sc]}
    else:
        ican = {"all": [authored(f"{lid}/ican{i + 1}", child_ican(o)) for i, o in enumerate(objs)]}
    steps.append({"type": "end", "ican": ican})
    return steps


BOOK_TITLES = {}


def book_title(seq):
    # Title from the pack name, as the department names the sequence.
    t = seq["title"]
    t = t.replace("Little Birds day", "Little Bird’s day").replace("The worlds most", "The world’s most")
    return t[0].upper() + t[1:]


def main(src, out):
    os.makedirs(os.path.join(out, "sequences"), exist_ok=True)
    packs = []
    for f in sorted(glob.glob(os.path.join(src, "*.json"))):
        with open(f, encoding="utf-8") as fh:
            packs.append(json.load(fh))
    packs.sort(key=lambda d: (LEVEL_ORDER[d["levels"][0]], d["kind"] != "phonics", d["seq"], d["title"]))

    # GPC pools for phonics, cumulative by set
    phon = [p for p in packs if p["kind"] == "phonics"]
    cum = []
    pools = {}
    for p in phon:
        this = []
        for l in p["lessons"]:
            for a in l.get("slides", []):
                if a["kind"] in ("newGpc", "readGpc", "spellGpc") and a.get("gpc"):
                    for g in re.split(r"[/\s]+", a["gpc"]):
                        if g and g.isalpha() and g.lower() not in [x.lower() for x in cum]:
                            cum.append(g.lower())
                        if g and g.isalpha() and g.lower() not in this:
                            this.append(g.lower())
            for a in l.get("slides", []):
                if a["kind"] == "word":
                    for g in a.get("graphemes") or []:
                        if g.lower() not in cum:
                            cum.append(g.lower())
        pools[p["id"]] = (list(cum), this or list(cum)[-8:])

    codes = {}
    for p in packs:
        for l in p["lessons"]:
            for line in l.get("contentDescriptions", []):
                for m in re.finditer(r"(.+?)\s*\((VC2E[A-Z0-9]+)\)", line):
                    codes.setdefault(m.group(2), m.group(1).strip(" ;,"))
            for c in l["codes"]:
                codes.setdefault(c, "")
    have_levels = {lv for p in packs for lv in p["levels"]}
    catalogue = {"levels": [l for l in LEVELS if l["id"] in have_levels], "codes": codes, "sequences": [], "strands": {
        "language": {"label": "Language"}, "literature": {"label": "Literature"}, "literacy": {"label": "Literacy"}}}
    quiz_seen = set()
    for p in packs:
        issues = list(p["issues"])
        seq = {k: p[k] for k in ("id", "kind", "seq", "title", "levels", "pack", "copyright", "codes", "mentorText", "overview", "resources")}
        seq["strand"] = strand_of(p["codes"])
        if p["kind"] == "text":
            seq["bookTitle"] = book_title(p)
            mt = p.get("mentorText") or {}
            seq["mentorText"] = {"title": seq["bookTitle"], "citation": mt.get("citation", ""),
                                 "note": "Published text: not copied into the app. Grown-ups need their own copy."}
        lessons = []
        quiz = []
        for l in p["lessons"]:
            L = {k: l[k] for k in ("id", "n", "title", "objectives", "success", "vocabulary", "codes", "contentDescriptions", "sections", "resources", "meta", "summative") if k in l}
            L["of"] = l.get("of")
            L["strand"] = strand_of(l["codes"]) if l["codes"] else seq["strand"]
            if l.get("summative"):
                L["summative"] = l["summative"]
            if l.get("assessment"):
                L["assessment"] = True
            if p["kind"] == "phonics":
                cumpool, setpool = pools[p["id"]]
                steps, auto = phonics_steps(seq, l, cumpool, setpool, issues)
                for it in auto:
                    key = (it["type"], it.get("mode"), json.dumps(it.get("words") or it.get("word"), ensure_ascii=False).lower())
                    if key in quiz_seen:
                        continue
                    quiz_seen.add(key)
                    quiz.append(it)
            elif p["kind"] == "skills":
                steps = skills_steps(seq, l)
            else:
                steps = text_steps(seq, l)
            L["child"] = steps
            lessons.append(L)
        if quiz:
            r = rng_for(p["id"], "quiz")
            by = {}
            for it in quiz:
                by.setdefault(it["type"], []).append(it)
            pick = []
            # a balanced mix of up to 10, from the department's own questions
            order = ["spell", "yesno", "claps"]
            while len(pick) < 10 and any(by.get(t) for t in order):
                for t in order:
                    if by.get(t) and len(pick) < 10:
                        lst = by[t]
                        pick.append(lst.pop(r.randrange(len(lst))))
            seq["quiz"] = {"items": pick, "note": "A mix of this set's own questions (rhyme, syllables and spelling) chosen by VicEnglish."}
        seq["lessons"] = lessons
        seq["issues"] = issues
        with open(os.path.join(out, "sequences", f"{p['id']}.json"), "w", encoding="utf-8") as fh:
            json.dump(seq, fh, ensure_ascii=False, separators=(",", ":"))
        catalogue["sequences"].append({
            "id": p["id"], "kind": p["kind"], "seq": p["seq"], "title": seq.get("bookTitle") or p["title"],
            "levels": p["levels"], "strand": seq["strand"], "lessons": [
                {"id": l["id"], "n": l["n"], "title": l["title"], "strand": l["strand"], "assessment": bool(l.get("assessment")),
                 "codes": l["codes"]} for l in lessons],
            "hasQuiz": bool(quiz), "copyright": p["copyright"], "pack": p["pack"],
            "mentor": (seq["mentorText"] or {}).get("citation") if p["kind"] == "text" else None,
            "summary": summary(p),
        })
    with open(os.path.join(out, "catalogue.json"), "w", encoding="utf-8") as fh:
        json.dump(catalogue, fh, ensure_ascii=False, indent=1)
    unused = set(WORDING) - WORDING_USED
    if unused:
        print(f"warning: {len(unused)} entries in content/child-wording.json match nothing", file=sys.stderr)
    print(f"built {len(catalogue['sequences'])} sequences")


def summary(p):
    if p["kind"] == "phonics":
        g = p["overview"].get("gpcs")
        if g:
            # The overview table sometimes runs on into the next headings ("… Lesson overview Activation of …"): cut them off.
            text = re.split(r"\s+Lesson overview\b", ", ".join(g))[0].strip(" ,;")
            return "New sounds: " + text
        wc = p["overview"].get("wordComposition")
        if wc:
            return "Words: " + wc
        return ""
    if p["kind"] == "skills":
        return f"{len(p['lessons'])} lessons"
    return f"{len(p['lessons'])} lessons with the picture book"


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
