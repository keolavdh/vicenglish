"""Write REVIEW.md: everything VicEnglish wrote or chose for the app, for a grown-up to check.

Usage: python3 -I tools/review_report.py [site/data] [REVIEW.md]
"""
import collections
import datetime
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
DATA = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "site", "data")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(REPO, "REVIEW.md")

cat = json.load(open(os.path.join(DATA, "catalogue.json"), encoding="utf-8"))
levels = {l["id"]: l for l in cat["levels"]}
seqs = []
for e in cat["sequences"]:
    seqs.append(json.load(open(os.path.join(DATA, "sequences", f"{e['id']}.json"), encoding="utf-8")))


def level_label(s):
    ids = s["levels"]
    if len(ids) > 1 and all(i.startswith("FL") for i in ids):
        return f"Foundation Levels {ids[0][-1]}–{ids[-1][-1]}"
    return levels[ids[0]]["title"]


def name(s):
    return s.get("bookTitle") or s["title"]


L = []
w = L.append
today = datetime.date.today().isoformat()
w("# VicEnglish review list")
w("")
w(f"Release built {today}. This lists everything VicEnglish wrote or chose for the app, so a grown-up can check it. "
  "Anything written for the app shows as \"not yet checked\" in grown-up mode until it is confirmed in `content/child-wording.json`.")
w("")

# ------------------------------------------------------------------ arrivals
w("## What arrived")
w("")
order = {l["id"]: i for i, l in enumerate(cat["levels"])}
by_level = collections.OrderedDict()
for s in sorted(seqs, key=lambda x: (order[x["levels"][0]], x["kind"] != "phonics", x["seq"], x["title"])):
    by_level.setdefault(level_label(s), []).append(s)
gap_lines = []
for lab, ss in by_level.items():
    nums = sorted(x["seq"] for x in ss)
    w(f"- **{lab}**: {len(ss)} sequence{'s' if len(ss) != 1 else ''}, {sum(len(x['lessons']) for x in ss)} lessons.")
    for x in ss:
        w(f"  - Seq {x['seq']:02d}: {name(x)} ({len(x['lessons'])} lessons) from `{x['pack']}`")
    if not lab.startswith("Foundation Levels"):
        missing = [n for n in range(1, max(nums) + 1) if n not in nums]
        dup = sorted({n for n in nums if nums.count(n) > 1})
        note = f"{lab}: sequence numbers {', '.join(map(str, sorted(set(nums))))}"
        note += f"; missing {', '.join(map(str, missing))}" if missing else "; no gaps"
        if dup:
            note += f" (number{'s' if len(dup) > 1 else ''} {', '.join(map(str, dup))} used by two different series, kept as separate sequences)"
        gap_lines.append(note + ".")
w("")
ad = sorted({x["seq"] for x in seqs if x["kind"] == "text"})
w("Gaps in sequence numbers:")
w("")
if ad:
    w(f"- Foundation Levels A–D: {', '.join(map(str, ad))}" + ("; no gaps." if ad == list(range(1, max(ad) + 1)) else ".")
      + " Seq 10 and Seq 11 are the same book (The world’s most pointless animals): Seq 11 is for Levels A–B and Seq 10 for Levels C–D.")
for g in gap_lines:
    w(f"- {g}")
have = {l for x in seqs for l in x["levels"]}
empty = [l["title"] for l in cat["levels"] if l["id"] not in have]
if empty:
    w(f"- No packs yet for {', '.join(empty)}; those tabs say \"coming soon\".")
w("")
w("Higher levels use the lighter touch from VicMath: Foundation and Level 1 get child wording rewritten by VicEnglish; Levels 2–6 use the department's own student wording (\"We are learning…\", \"I can…\") unchanged. "
  "Spelling, grammar and punctuation and the sentence and paragraph writing sequences have no quiz decks, so their child screens are: the learning objective, the vocabulary with the department's definitions, the department's independent practice task (\"Have a go\", self-checked) and the success criteria.")
w("")

# ------------------------------------------------------------------ 1 quiz answers
w("## 1. Quiz and question answers")
w("")
counts = collections.Counter()
for s in seqs:
    for l in s["lessons"]:
        for st in l["child"]:
            if st["type"] in ("yesno", "claps", "spell"):
                counts[(st["type"], st.get("mode"))] += 1
w("No answers were worked out by VicEnglish. Every marked question in child mode uses an answer the department gives:")
w("")
w(f"- Rhyme yes/no: {counts[('yesno', 'rhyme')]} (from the department's \"thumbs up\" and \"thumbs down\" rhyming slides)")
w(f"- Same first sound yes/no: {counts[('yesno', 'alliteration')]} (from the alliteration thumbs up/down slides)")
w(f"- How many claps: {counts[('claps', None)]} (the count of the department's own syllable split, for example ‘bro · ther’ = 2)")
w(f"- Spelling with letter tiles: {counts[('spell', None)]} (the department's own word and grapheme boxes; the tiles are the word's graphemes plus up to 3 other letters from the set, added by VicEnglish)")
w("")
w("Each Phonics Plus set also has a **Quick quiz** of up to 10 of these department questions, picked by VicEnglish. A question that appears in several sets is used only once, in the earliest set. Foundation Levels A–D packs have no quiz decks, so they have no Quick quiz.")
w("")
w("**Left out of child mode** (shown in grown-up mode only):")
w("")
w("- Spoken-only tasks with no single answer: \"say a word that rhymes with…\" and \"…starts with the same sound as…\" become \"I did it\" self-checks; reading words, tricky words, dictation and fluency reading are self-checked (\"I got it / Not yet\"). Nothing is marked by the app.")
if ad: w("- Foundation Levels A–D lessons: these are shared, observed activities with the book (AAC, sensory experiences), so child mode shows the learning objective, the book reference, the department's vocabulary with definitions and the department's \"I can\" statements for the chosen level. Nothing is marked.")
w("- Manipulation chains, morphology (suffixes) and the handwriting component of Phonics Plus.")
w("- Summative assessments (shown in full in grown-up mode on the assessment lesson).")
w("")

# ------------------------------------------------------------------ 2 department oddities
w("## 2. Things that looked wrong in the department's material")
w("")
odd = []
for s in seqs:
    for i in s["issues"]:
        if re.search(r"do not spell|typo", i):
            odd.append(f"- {level_label(s)}: {name(s)}: {i}")
w("\n".join(odd) if odd else "- None found.")
w("")

# ------------------------------------------------------------------ 3 worked examples
w("## 3. Worked examples written for the app")
w("")
w("None. VicEnglish did not write worked examples or model answers.")
w("")

# ------------------------------------------------------------------ 4 child wording
w("## 4. Child wording")
w("")
uniq = collections.OrderedDict()
n_items = 0
for s in seqs:
    for l in s["lessons"]:
        for st in l["child"]:
            items = []
            if isinstance(st.get("text"), dict):
                items.append((st["text"], "intro" if st["type"] == "intro" else st["type"]))
            for it in (st.get("ican") or {}).get("all", []):
                if "key" in it:
                    items.append((it, "I can"))
            for it, kind in items:
                n_items += 1
                if it.get("checked"):
                    continue
                k = (level_label(s), name(s), kind, it["text"])
                uniq.setdefault(k, []).append(l["n"])
w(f"{n_items} pieces of child wording, {len(uniq)} different. All are rewrites of the department's own sentence by simple rules "
  "(\"We will learn to…\" → \"I'm learning to…\" on the first screen and \"I can…\" on the last; \"independently\" → \"on my own\"). "
  "Each lesson keeps the same number of \"I can\" points as the department's objectives. Grown-up mode shows the department's original beside each one."
  + (" Foundation Levels A–D success criteria are already written as \"I can…\" by the department, so child mode uses them unchanged (not listed here)." if ad else ""))
w("")
w("Also written by VicEnglish: " + ("\"Get the book. Read it with your grown-up.\" (Levels A–D book screens) and " if ad else "") + "\"Use paper or a whiteboard. Show a grown-up.\" (practice task screens).")
w("")
cur = None
for (lab, nm, kind, text), ns in uniq.items():
    if (lab, nm) != cur:
        cur = (lab, nm)
        w(f"### {lab}: {nm}")
        w("")
    w(f"- LP{', LP'.join(f'{n:02d}' for n in sorted(set(ns)))} ({kind}): {text}")
w("")

# ------------------------------------------------------------------ 5 mentor texts
w("## 5. Published texts (not copied into the app)")
w("")
w(("The Foundation Levels A–D sequences are built around published books. Their text and pictures are not CC BY, so VicEnglish never shows them: "
  "grown-up mode names the book (\"You'll need…\"), and child screens only use the department's own words. " if ad else
  "The Foundation Levels A–D picture-book sequences are not included in this release. ") +
  "The department's slide decks also contain third-party photos and sounds under other licences (some CC BY-NC-ND), so no slide pictures are used anywhere.")
w("")
for s in seqs:
    if s["kind"] == "text":
        mt = s.get("mentorText") or {}
        extra = ""
        if re.search(r"https?://", mt.get("citation", "")):
            extra = " **Note: this one is a web page, not a book.**"
        w(f"- {level_label(s)}: {name(s)}: {mt.get('citation') or 'no citation found'}{extra}")
w("")

# ------------------------------------------------------------------ 6 pack notes
w("## 6. Notes on each pack")
w("")
for s in seqs:
    w(f"### {level_label(s)}: {name(s)}")
    w("")
    w(f"`{s['pack']}`, {len(s['lessons'])} lessons, {s['copyright']}.")
    w("")
    if s["issues"]:
        for i in s["issues"]:
            w(f"- {i}")
    else:
        w("- No problems found.")
    w("")

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(L).rstrip() + "\n")
print(f"wrote {OUT}: {len(uniq)} wording items to check")
