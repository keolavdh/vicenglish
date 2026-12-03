"""Every piece of text the app can read aloud, in the same form site/js/speech.js speaks it.

Used by tools/make_audio.py. Keep in step with promptFor() and the "Hear it" buttons in
site/js/child.js: a text that differs simply has no audio file and falls back to the
device's own speech, so a mismatch is never an error.
"""
import hashlib
import json
import os
import re

VOICE = "en-AU-NatashaNeural"


def clean(text):
    t = re.sub(r"/[^/\s]{1,6}/", "", str(text))
    t = re.sub(r"[‘’“”]", "", t)
    return t.strip()


def audio_name(text, voice=VOICE):
    return hashlib.sha256(f"{voice}|{clean(text)}".encode("utf-8")).hexdigest()[:20]


PROMPTS = {
    "rhyme": "Do these words rhyme?",
    "alliteration": "Do these words start with the same sound?",
    "sayRhyme": "Say a word that rhymes with",
    "sayAlliteration": "Say a word that starts with the same sound as",
}


def step_texts(step):
    t = step["type"]
    out = []
    if t == "intro":
        out += [step["text"]["text"]]
    elif t == "book":
        out += [f"{step['title']}. {step['text']['text']}"]
    elif t == "vocab":
        out += [f"{step['word']}. {step['def']}" if step.get("def") else step["word"]]
    elif t == "gpcs":
        out += ["Say the sounds."]
    elif t == "newGpc":
        out += ["A new sound. Say the sound, then write it in the air."]
    elif t == "yesno":
        out += [f"{PROMPTS[step['mode']]} {', '.join(step['words'])}.", ". ".join(step["words"]),
                f"Not this time. The answer was {'Yes' if step['answer'] else 'No'}."]
    elif t == "sayWord":
        p = PROMPTS["sayRhyme"] if step["mode"] == "rhyme" else PROMPTS["sayAlliteration"]
        out += [f"{p} {step['word']}.", step["word"]]
    elif t == "claps":
        out += [f"How many claps in {step['word']}?", step["word"], f"Not this time. The answer was {step['answer']}."]
    elif t == "read":
        out += ["Read the word.", step["word"]]
    elif t == "spell":
        out += [f"Spell the word. {step['word']}.", step["word"], f"Not this time. The answer was {step['word']}."]
    elif t == "hfw":
        out += ["Read these tricky words."] + list(step["words"])
    elif t == "dictation":
        out += [f"Listen, then write. {step['sentence']}", step["sentence"]]
    elif t == "fluency":
        out += ["Read with me."] + [ln for ln, sp in zip(step["lines"], step["speak"]) if sp]
    elif t == "task":
        out += [f"Have a go. {step['title']}", re.sub(r"_{2,}", "blank", ". ".join([step["title"]] + step["lines"]))]
    elif t == "end":
        out += ["Well done!"]
    return out


FIXED = ["Well done!", "G'day! Let's read together."]


def all_texts(data_dir):
    """Texts in priority order (youngest levels first), without repeats."""
    with open(os.path.join(data_dir, "catalogue.json"), encoding="utf-8") as f:
        cat = json.load(f)
    order = {l["id"]: i for i, l in enumerate(cat["levels"])}
    seen = set()
    out = []

    def add(t):
        c = clean(t)
        if c and c not in seen:
            seen.add(c)
            out.append(c)

    for t in FIXED:
        add(t)
    for s in sorted(cat["sequences"], key=lambda s: (min(order[l] for l in s["levels"]) if not s["levels"][0].startswith("FL") else 4, s["seq"])):
        with open(os.path.join(data_dir, "sequences", f"{s['id']}.json"), encoding="utf-8") as f:
            seq = json.load(f)
        for l in seq["lessons"]:
            for st in l["child"]:
                for t in step_texts(st):
                    add(t)
        for st in (seq.get("quiz") or {}).get("items", []):
            for t in step_texts(st):
                add(t)
    return out


if __name__ == "__main__":
    import sys
    texts = all_texts(sys.argv[1] if len(sys.argv) > 1 else "site/data")
    print(f"{len(texts)} texts, {sum(len(t) for t in texts)} characters")
