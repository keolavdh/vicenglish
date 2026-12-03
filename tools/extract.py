"""Extract one department English sequence pack (already unpacked) into JSON.

Usage: python3 -I tools/extract.py <unpacked pack dir> <pack zip name> <out.json>

Two kinds of pack are understood:
  * Phonics Plus sets (LF_SeqNN_Phonics_Plus_Set_N): lesson plans + one slide deck per
    lesson (inside a nested zip) + overview / GPC / fluency key resources.
  * Foundation Levels A-D text studies (LFoundation-Level-X_SeqNN_<book>): lesson plans,
    slide decks (third-party images, used for reference only), sequence overview PDF.

Every oddity is logged in "issues" rather than crashing.
"""
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from docx_blocks import docx_blocks, blocks_text  # noqa: E402

from pptx import Presentation  # noqa: E402

CODE_RE = re.compile(r"\bVC2E[A-Z0-9]+\b")
Q = "‘’'\"“”"


def slug(s):
    s = re.sub(r"[’'`]", "", s.lower())
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s


def strip_md(s):
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    return s.replace("**", "").strip()


def norm_head(s):
    return re.sub(r"[^a-z ]", "", strip_md(s).lower()).strip()


# ---------------------------------------------------------------- lesson plan
KNOWN_HEADS = {"teaching considerations", "success criteria", "vocabulary", "lesson structure", "learning objective",
               "learning objectives", "learning intention", "prior knowledge", "materials required for the lesson",
               "lesson overview", "victorian curriculum  content descriptions"}


def split_sections(blocks):
    """Return (title, meta, sections) where sections = [{heading, level, blocks}]."""
    title = ""
    meta = {}
    sections = []
    cur = None
    for b in blocks:
        if b["t"] == "h" and b["level"] == 1 and not title:
            title = b["text"]
            continue
        if b["t"] == "p" and norm_head(b["text"]) in KNOWN_HEADS:
            b = {"t": "h", "level": 3, "text": strip_md(b["text"])}
        if b["t"] == "h" and b["level"] <= 3:
            cur = {"heading": b["text"], "level": b["level"], "blocks": []}
            sections.append(cur)
            continue
        if cur is None:
            if b["t"] == "p" and ":" in b["text"] and len(b["text"]) < 300:
                k, v = b["text"].split(":", 1)
                meta[strip_md(k)] = strip_md(v)
                last_key = strip_md(k)
            elif b["t"] == "li" and meta:
                k = list(meta)[-1]
                meta[k] = (meta[k] + "; " if meta[k] else "") + strip_md(b["text"])
            elif b["t"] == "p" and not title:
                title = strip_md(b["text"])
            else:
                cur = {"heading": "", "level": 3, "blocks": [b]}
                sections.append(cur)
            continue
        cur["blocks"].append(b)
    return title, meta, sections


def find_section(sections, *keys):
    for s in sections:
        h = norm_head(s["heading"])
        for k in keys:
            if h.startswith(k):
                return s
    return None


def items(section):
    if not section:
        return []
    return [b["text"] for b in section["blocks"] if b["t"] in ("li", "p")]


def parse_success(section):
    """Success criteria, possibly split by FLA/FLB/FLC/FLD sub-labels."""
    out = {}
    cur = "all"
    if not section:
        return out
    for b in section["blocks"]:
        if b["t"] in ("p", "h", "li") and re.fullmatch(r"\**\s*(FL[ABCD])\s*:?\s*\**\s*:?", b["text"].strip()):
            cur = re.search(r"FL[ABCD]", b["text"]).group(0)
            continue
        if b["t"] in ("li", "p"):
            t = strip_md(b["text"])
            m = re.match(r"^(FL[ABCD])\s*:\s*(.+)$", t)
            if m:
                out.setdefault(m.group(1), []).append(m.group(2))
                continue
            out.setdefault(cur, []).append(t)
    return out


def parse_vocab(section):
    out = []
    for t in items(section):
        if re.match(r"(?i)^no new vocabulary", strip_md(t)):
            continue
        m = re.match(r"^\*\*(.+?)\*\*\s*[:\-–]?\s*(.*)$", t)
        if m:
            word = m.group(1).strip().rstrip(":").strip()
            out.append({"word": word, "def": strip_md(m.group(2)).lstrip(":").strip()})
        else:
            t2 = strip_md(t)
            if ":" in t2:
                w, d = t2.split(":", 1)
                out.append({"word": w.strip(), "def": d.strip()})
            elif t2:
                out.append({"word": t2, "def": ""})
    return out


def lesson_number(meta, title, issues, folder_n, where):
    raw = meta.get("Lesson number", "")
    m = re.search(r"Lesson\s*(\d+)\s*of\s*(\d+)", raw, re.I)
    if m:
        n, of = int(m.group(1)), int(m.group(2))
        if n != folder_n:
            issues.append(f"{where}: plan says Lesson {n} but its folder is LP{folder_n:02d}; using LP{folder_n:02d}.")
        return folder_n, of
    m = re.search(r"Lesson\s*(\d+)", title or "", re.I)
    if not raw:
        issues.append(f"{where}: no 'Lesson X of Y' line; using folder number LP{folder_n:02d}.")
    return folder_n, None


def parse_lesson_plan(path, folder_n, issues, where):
    blocks = docx_blocks(path)
    title, meta, sections = split_sections(blocks)
    n, of = lesson_number(meta, title, issues, folder_n, where)
    obj = items(find_section(sections, "learning objective", "learning intention"))
    sc = parse_success(find_section(sections, "success criteria"))
    vocab = parse_vocab(find_section(sections, "vocabulary"))
    codes = []
    for line in blocks_text(blocks):
        for c in CODE_RE.findall(line):
            if c not in codes:
                codes.append(c)
    cd = find_section(sections, "victorian curriculum")
    content_desc = []
    if cd:
        for t in items(cd):
            content_desc.append(strip_md(t))
    if not obj:
        issues.append(f"{where}: no learning objective found.")
    if not codes:
        issues.append(f"{where}: no curriculum codes found.")
    # Clean section list for grown-up mode (drop objective/sc/vocab: shown structured)
    return {
        "n": n,
        "of": of,
        "title": strip_md(title),
        "meta": meta,
        "objectives": [strip_md(o) for o in obj],
        "success": sc,
        "vocabulary": vocab,
        "codes": codes,
        "contentDescriptions": content_desc,
        "sections": sections,
    }


# ---------------------------------------------------------------- slides
def walk(shapes):
    for sh in shapes:
        yield sh
        if sh.shape_type == 6:
            yield from walk(sh.shapes)


def shape_texts(slide):
    out = []
    for sh in walk(slide.shapes):
        if sh.has_text_frame:
            t = sh.text_frame.text.strip()
            if t:
                out.append((sh.left or 0, sh.top or 0, t, sh.name))
        if getattr(sh, "has_table", False) and sh.has_table:
            cells = []
            for r in sh.table.rows:
                cells.append([c.text.strip() for c in r.cells])
            out.append((sh.left or 0, sh.top or 0, {"table": cells}, sh.name))
    return out


def notes_of(slide):
    if not slide.has_notes_slide:
        return ""
    return slide.notes_slide.notes_text_frame.text


QUOTED = re.compile(r"[‘'“\"]([^’'”\"]+)[’'”\"]")


def first_quoted(s):
    m = QUOTED.search(s)
    return m.group(1).strip() if m else None


def sounds_in(s):
    return re.findall(r"/[^/\s][^/]{0,6}/", s)


def tidy_word(w):
    return re.sub(r"\s+", " ", w.replace(" ", " ")).strip()


def parse_phonics_slides(path, issues, where):
    """Ordered list of activities found on a Phonics Plus lesson deck."""
    p = Presentation(path)
    acts = []

    def add(kind, **kw):
        kw["kind"] = kind
        acts.append(kw)

    pending_reading = {}
    for idx, s in enumerate(p.slides, 1):
        L = s.slide_layout.name.strip()
        Ll = L.lower()
        texts = shape_texts(s)
        plain = [t for (_, _, t, _) in texts if isinstance(t, str)]
        notes = notes_of(s)
        nflat = re.sub(r"[ \t\n\u00a0]+", " ", notes)
        try:
            if Ll == "read gpcs":
                if plain:
                    add("readGpc", gpc=tidy_word(plain[0]), sounds=sounds_in(nflat)[:2], slide=idx)
            elif Ll == "spell gpcs":
                snd = sounds_in(nflat)
                gp = tidy_word(plain[0]) if plain else None
                # the grapheme is often only in the notes: "The letter is 'x'."
                if not gp:
                    m = re.search(r"letters? (?:is|are) [‘']([^’']+)[’']", nflat)
                    gp = m.group(1) if m else None
                if gp or snd:
                    add("spellGpc", gpc=gp, sounds=snd[:2], slide=idx)
            elif Ll == "intro new gpc":
                if plain:
                    add("newGpc", gpc=tidy_word(plain[0]), sounds=sounds_in(nflat)[:2], slide=idx)
            elif "rhyming thumbs" in Ll or "alliteration thumbs" in Ll:
                ws = [t for t in sorted(texts, key=lambda x: (x[1], x[0])) if isinstance(t[2], str)]
                ws = [tidy_word(t[2]) for t in ws]
                if len(ws) >= 2:
                    why = ""
                    m = re.search(r"(These words (?:do not |don’t |don't )?(?:rhyme|show alliteration)[^.]*\.)", nflat)
                    if m:
                        why = m.group(1)
                    add("rhymePair" if "rhym" in Ll else "alliterationPair",
                        words=ws[:2], answer=("up" in Ll), why=why, slide=idx)
                else:
                    issues.append(f"{where} slide {idx}: '{L}' without two words; skipped.")
            elif "rhyming one word" in Ll or "alliteration one word" in Ll:
                if plain:
                    add("rhymeWord" if "rhym" in Ll else "alliterationWord", word=tidy_word(plain[0]), slide=idx)
            elif Ll == "syllables":
                word = split = None
                m = re.search(r"The word is [‘']([^’']+)[’'].*?as you say them in [‘'][^’']+[’']\. [‘']([^’']+)[’']", nflat)
                if not m:
                    m = re.search(r"[‘']([^’'\s]+)[’'] [–-] [‘']([^’']+)[’']", nflat)
                if m:
                    word, split = m.group(1).strip(), m.group(2).strip()
                    parts = split.split()
                    if "".join(parts).lower() != word.lower():
                        issues.append(f"{where} slide {idx}: syllables '{split}' do not join up to '{word}'; kept as written.")
                    add("syllables", word=word, parts=parts, slide=idx)
                else:
                    issues.append(f"{where} slide {idx}: syllable slide could not be read; skipped.")
            elif re.match(r"reading \d (sounds|syllables)", Ll):
                gs = [t for t in sorted(texts, key=lambda x: x[0]) if isinstance(t[2], str)]
                gps = [tidy_word(t[2]) for t in gs if len(tidy_word(t[2])) <= 4]
                word = None
                m = re.search(r"(?:sounds|syllable) in [‘']([^’']+)[’']", nflat)
                if m:
                    word = m.group(1).strip()
                if word and gps and "".join(gps).lower() != word.lower():
                    issues.append(f"{where} slide {idx}: tiles {'+'.join(gps)} do not spell '{word}'; using the word only.")
                    gps = []
                if word:
                    add("word", word=word, graphemes=gps, sounds=sounds_in(nflat.split("I will read")[0]), slide=idx)
            elif re.match(r"spelling \d sounds", Ll):
                pass  # same word as the Reading slide before it
            elif re.match(r"oral \d sounds", Ll):
                pass
            elif ll_startswith(Ll, "read words"):
                if plain and "title" not in Ll:
                    add("readWord", word=tidy_word(plain[0]), slide=idx)
            elif re.match(r"spell words \d sounds", Ll):
                if plain:
                    add("spellWord", word=tidy_word(plain[0]), sounds=sounds_in(nflat.split("Spell")[0]), slide=idx)
            elif Ll.startswith("hfws reading review") or ("read hfws" in Ll and "title" not in Ll):
                if plain:
                    add("hfwRead", word=tidy_word(plain[0]), slide=idx)
            elif Ll.startswith("intro of hfw") and Ll != "intro of hfw":
                m = re.search(r"The word is [‘']([^‘]+?)[’'](?=[.?,!\s]|$)", nflat)
                m2 = re.search(r"The words are [‘']([^’']+)[’'] [‘']([^’']+)[’']", nflat)
                if m:
                    add("hfwNew", word=m.group(1).strip(), slide=idx)
                elif m2:
                    m3 = re.search(r"[‘']([^’'\s]+[’'][a-z]+)[’'] is short for", nflat)
                    add("contraction", words=[m2.group(1), m2.group(2)], word=(m3.group(1) if m3 else None), slide=idx)
            elif Ll == "dictation sentences":
                ss = [tidy_word(t) for t in plain]
                m = re.search(r"DICTATION SENTENCE: [‘']([^’]+)[’']\)", nflat)
                m2 = re.search(r"EXTEND SENTENCE: [‘']([^’]+)[’']\)", nflat)
                sent = m.group(1) if m else (ss[0] if ss else None)
                ext = m2.group(1) if m2 else (ss[1] if len(ss) > 1 else None)
                if sent:
                    add("dictation", sentence=sent.strip(), extend=(ext.strip() if ext else None), slide=idx)
            elif Ll.startswith("modelled sentences") and "title" not in Ll:
                if plain:
                    add("modelled", sentence=tidy_word(plain[0]), slide=idx)
            elif "choral reading" in Ll:
                lines = []
                for (_, _, t, _) in sorted(texts, key=lambda x: (x[1], x[0])):
                    if isinstance(t, dict):
                        for r in t["table"]:
                            r = [c for c in r if c]
                            if r:
                                lines.append(", ".join(r))
                    else:
                        if "Choral" in t or "Fluency" in t:
                            continue
                        for ln in t.split("\n"):
                            if ln.strip():
                                lines.append(tidy_word(ln))
                if lines:
                    add("fluency", lines=lines, slide=idx)
        except Exception as e:  # never crash on one slide
            issues.append(f"{where} slide {idx}: could not read '{L}' ({e.__class__.__name__}); skipped.")
    return acts


def ll_startswith(s, pre):
    return s.startswith(pre)


# ---------------------------------------------------------------- packs
def find_files(root, pred):
    out = []
    for d, ds, fs in os.walk(root):
        ds.sort()
        for f in sorted(fs):
            if pred(f, d):
                out.append(os.path.join(d, f))
    return out


def is_docx(path):
    import zipfile
    try:
        with zipfile.ZipFile(path) as z:
            return "word/document.xml" in z.namelist()
    except Exception:
        return False


def lp_folders(root):
    out = {}
    for name in sorted(os.listdir(root)):
        m = re.match(r"(?i)LP\s*0*(\d+)", name)
        if m and os.path.isdir(os.path.join(root, name)):
            out[int(m.group(1))] = name
    return out


def pdf_text(path, layout=True):
    try:
        return subprocess.run(["pdftotext"] + (["-layout"] if layout else []) + [path, "-"], capture_output=True, text=True, timeout=60).stdout
    except Exception:
        return ""


def footer_copyright(docx_path):
    import zipfile
    try:
        with zipfile.ZipFile(docx_path) as z:
            for n in z.namelist():
                if re.match(r"word/footer\d*\.xml$", n):
                    x = re.sub(r"<[^>]+>", "", z.read(n).decode("utf-8", "ignore"))
                    m = re.search(r"©\s*State of Victoria[^<\n]*?\d{4}", x)
                    if m:
                        return re.sub(r"\s+", " ", m.group(0)).strip()
    except Exception:
        return None
    return None


def copyright_line(text_lines):
    for t in text_lines:
        m = re.search(r"©\s*State of Victoria[^.\n]*", t)
        if m:
            return m.group(0).strip()
    return None


def resource_title(fname):
    base = os.path.splitext(fname)[0]
    base = re.sub(r"_(E_)?FL[A-D]([_-]FL[A-D])?_S\d+$", "", base)
    base = re.sub(r"_?Phonics_Plus_LF_Set\d+(_LP\d+)?$", "", base)
    base = re.sub(r"_?P_LF_Set\d+$", "", base)
    base = base.replace("_", " ").strip()
    base = re.sub(r"(?i)^key ?resource ?(\d)", r"Key resource \1:", base)
    base = re.sub(r"(?i)^resource ?(\d)", r"Resource \1:", base)
    return re.sub(r"\s+", " ", base)


def resource_kind(fname):
    f = fname.lower()
    if f.endswith(".pptx"):
        return "slides"
    if f.endswith(".xlsx"):
        return "observation record"
    if "summative" in f:
        return "assessment"
    if "fluency" in f:
        return "fluency text"
    if "vocab" in f:
        return "vocabulary bank"
    if "overview" in f or "_so_" in f:
        return "overview"
    return "document"


def extract(root, zipname):
    issues = []
    base = zipname[:-4] if zipname.lower().endswith(".zip") else zipname
    m_ph = re.match(r"L(F|\d+A?)_Seq(\d+)_Phonics_Plus_Set_(\w+)$", base)
    m_ad = re.match(r"LFoundation-Level-([A-D])_Seq(\d+)_(.+)$", base)
    m_sk = re.match(r"L(F|\d+A?)_Seq(\d+)_(.+)$", base)
    if m_ph:
        kind = "phonics"
        lv = m_ph.group(1)
        seq = int(m_ph.group(2))
        set_n = m_ph.group(3).replace("_", " ")
        levels = ["F"] if lv == "F" else [f"L{int(re.sub('A$', '', lv))}"]
        tag = "LF" if lv == "F" else f"L{int(re.sub('A$', '', lv)):02d}" + ("A" if lv.endswith("A") else "")
        title = f"Phonics Plus Set {set_n}" if set_n[0].isdigit() else f"Phonics Plus {set_n.replace('Set ', '')}"
        sid = f"E-{tag}-S{seq:02d}-{slug(title)}"
    elif m_ad:
        kind = "text"
        seq = int(m_ad.group(2))
        rest = m_ad.group(3)
        rng = None
        mr = re.search(r"_?(FL([A-D])[-_]?FL([A-D]))$", rest)
        if mr:
            rng = (mr.group(2), mr.group(3))
            rest = rest[: mr.start()]
        title = rest.replace("_", " ").strip()
        if rng is None:
            rng = ("A", "D")
        levels = ["FL" + chr(c) for c in range(ord(rng[0]), ord(rng[1]) + 1)]
        tag = "FA" + rng[1] if rng[0] == "A" else "F" + rng[0] + rng[1]
        sid = f"E-{tag}-S{seq:02d}-{slug(title)}"
    elif m_sk:
        kind = "skills"
        lv = m_sk.group(1)
        seq = int(m_sk.group(2))
        title = m_sk.group(3).replace("_", " ").strip()
        levels = ["F"] if lv == "F" else [f"L{int(re.sub('A$', '', lv))}"]
        tag = "LF" if lv == "F" else f"L{int(re.sub('A$', '', lv)):02d}" + ("A" if lv.endswith("A") else "")
        sid = f"E-{tag}-S{seq:02d}-{slug(title)}"
    else:
        raise SystemExit(f"Unknown pack name: {zipname}")

    lps = lp_folders(root)
    if not lps:
        issues.append("No LPnn lesson folders found.")
    lessons = []
    slides_by_n = {}
    if kind == "phonics":
        for f in find_files(root, lambda f, d: f.lower().endswith(".pptx") and "_nested" in d):
            m = re.search(r"(?i)lesson\s*0*(\d+)", os.path.basename(f))
            if m:
                n = int(m.group(1))
                if n in slides_by_n:
                    issues.append(f"Two slide decks for lesson {n}; using the first.")
                else:
                    slides_by_n[n] = f
    all_lines = []
    for n, folder in sorted(lps.items()):
        fdir = os.path.join(root, folder)
        plans = [f for f in sorted(os.listdir(fdir)) if re.match(r"(?i)lesson[\s_]*0*\d+.*\.docx$", f)]
        if not plans:
            odd = [f for f in sorted(os.listdir(fdir)) if re.match(r"(?i)lesson[\s_]*0*\d+.*\.doc$", f) and is_docx(os.path.join(fdir, f))]
            if odd:
                issues.append(f"LP{n:02d}: lesson plan is named '.DOC' but is a normal Word document; read it anyway.")
                plans = odd
        where = f"LP{n:02d}"
        if not plans:
            alt = [f for f in sorted(os.listdir(fdir)) if f.lower().endswith(".docx") and not re.match(r"(?i)(key)?resource|summative|.*fluency", f)]
            if alt:
                issues.append(f"{where}: lesson plan is not named 'LessonNN' ({alt[0]}); used it anyway.")
                plans = alt[:1]
        if not plans:
            issues.append(f"{where}: no lesson plan .docx found; lesson skipped.")
            continue
        if len(plans) > 1:
            issues.append(f"{where}: several lesson plans ({', '.join(plans)}); using {plans[0]}.")
        lp = parse_lesson_plan(os.path.join(fdir, plans[0]), n, issues, where)
        lp["id"] = f"{sid}/LP{n:02d}"
        lp["folder"] = folder
        lp["resources"] = [
            {"file": f, "title": resource_title(f), "kind": resource_kind(f)}
            for f in sorted(os.listdir(fdir)) if f != plans[0] and not f.startswith(".")
        ]
        all_lines.extend(blocks_text([b for s in lp["sections"] for b in s["blocks"]]))
        if kind == "phonics":
            deck = slides_by_n.get(n)
            if deck:
                lp["slides"] = parse_phonics_slides(deck, issues, where)
                lp["resources"].append({"file": os.path.basename(deck), "title": f"Lesson {n} slides", "kind": "slides"})
            else:
                lp["slides"] = []
                issues.append(f"{where}: no slide deck found for this lesson.")
            if re.search(r"(?i)assessment", folder):
                lp["assessment"] = True
        lessons.append(lp)

    # Lesson count checks
    ofs = {l["of"] for l in lessons if l.get("of")}
    if len(ofs) > 1:
        issues.append(f"Plans disagree on the lesson count: {sorted(ofs)}.")
    if ofs and max(ofs) != len(lessons):
        issues.append(f"Plans say {max(ofs)} lessons but the pack has {len(lessons)}.")
    nums = [l["n"] for l in lessons]
    if nums and nums != list(range(1, len(nums) + 1)):
        issues.append(f"Lesson folders are not numbered 1..{len(nums)}: {nums}.")

    # Top-level resources
    top = [f for f in sorted(os.listdir(root)) if os.path.isfile(os.path.join(root, f)) and not f.startswith(".")]
    resources = [{"file": f, "title": resource_title(f), "kind": resource_kind(f)} for f in top]
    for r in resources:
        if re.match(r"PP_LF_S\d+_SR\d", r["file"]) and r["file"].lower().endswith(".docx"):
            try:
                t = strip_md(blocks_text(docx_blocks(os.path.join(root, r["file"])))[0])
                r["title"] = t
                r["kind"] = resource_kind(t.lower())
            except Exception:
                pass

    # Overview cross-check (A-D: PDF; phonics: KeyResource3 docx)
    overview = {}
    if kind == "skills":
        for l in lessons:
            fdir = os.path.join(root, l["folder"])
            decks = [f for f in sorted(os.listdir(fdir)) if f.lower().endswith(".pptx")]
            if decks:
                try:
                    l["practice"] = skills_practice(os.path.join(fdir, decks[0]))
                except Exception as e:
                    issues.append(f"LP{l['n']:02d}: slide deck could not be read ({e.__class__.__name__}).")
            else:
                issues.append(f"LP{l['n']:02d}: no slide deck.")
        st = next((l["meta"].get("Sequence title") for l in lessons if l["meta"].get("Sequence title")), None)
        if st:
            title = st
    if kind in ("text", "skills"):
        pdfs = [f for f in top if f.lower().endswith(".pdf") and ("overview" in f.lower() or "_so_" in f.lower())]
        if not pdfs:
            issues.append("No sequence overview PDF found.")
        else:
            txt = pdf_text(os.path.join(root, pdfs[0]))
            all_lines.extend(txt.splitlines())
            objs = re.findall(r"We are learning[^\n]*(?:\n(?!\s*\d+\s)[^\n]*){0,2}", txt)
            overview["file"] = pdfs[0]
            # Compare objectives loosely
            txt2 = pdf_text(os.path.join(root, pdfs[0]), layout=False)
            flat = re.sub(r"[^a-z]", "", (txt + txt2).lower())
            flat2 = re.sub(r"[^a-z]", "", txt2.lower())
            for l in lessons:
                for o in l["objectives"]:
                    words = {w for w in re.findall(r"[a-z]{3,}", o.lower())}
                    owords = set(re.findall(r"[a-z]{3,}", (txt + " " + txt2).lower()))
                    if words - owords:
                        issues.append(f"LP{l['n']:02d}: objective '{o}' is not worded the same in the sequence overview (Check 2).")
            mcount = re.findall(r"(?m)^\s{0,6}(\d{1,2})\s{2,}\S", txt)
            nums_o = sorted({int(x) for x in mcount if 0 < int(x) <= 30})
            if nums_o and max(nums_o) != len(lessons):
                issues.append(f"Sequence overview appears to list {max(nums_o)} lessons; the pack has {len(lessons)} (Check 1).")
    else:
        def first_line(f):
            try:
                b = docx_blocks(os.path.join(root, f))
                return " ".join(blocks_text(b)[:1]).lower()
            except Exception:
                return ""
        heads = {f: first_line(f) for f in top if f.lower().endswith(".docx")}
        ov = [f for f in top if "overview" in f.lower() and f.lower().endswith(".docx")]
        if not ov:
            ov = [f for f, h in heads.items() if "overview" in h]
            if ov:
                issues.append(f"Overview file has a generic name ({ov[0]}); found it by its title.")
        if not ov:
            issues.append("No Phonics Plus overview (Key resource 3) found.")
        else:
            ob = docx_blocks(os.path.join(root, ov[0]))
            lines = blocks_text(ob)
            all_lines.extend(lines)
            head = " ".join(lines[:6])
            m = re.search(r"Grapheme.phoneme correspondences \(GPCs\):\s*(.+?)(?:High-frequency|$)", strip_md(head))
            if m:
                overview["gpcs"] = [g.strip() for g in m.group(1).split(",") if g.strip()]
            m = re.search(r"Word composition:\s*(.+?)(?:High-frequency|$)", strip_md(head))
            if m:
                overview["wordComposition"] = m.group(1).strip()
            m = re.search(r"High-frequency words:?\s*(.+?)(?:Lesson overview|$)", strip_md(head))
            if m:
                overview["hfw"] = m.group(1).strip()
            overview["file"] = ov[0]
            # lesson rows begin "N. "
            rows = [ln for ln in lines if re.match(r"^\d{1,2}\.\s", strip_md(ln))]
            if rows and len(rows) != len(lessons):
                issues.append(f"Overview lists {len(rows)} lessons; the pack has {len(lessons)} (Check 1).")
        # Fluency key resource (full texts)
        fl = [f for f in top if "fluency" in f.lower() and f.lower().endswith(".docx")] or [f for f, h in heads.items() if "fluency" in h]
        if fl:
            overview["fluencyFile"] = fl[0]
        # Per-lesson fluency text docs
        for l in lessons:
            fdir = os.path.join(root, l["folder"])
            ft = [f for f in os.listdir(fdir) if "fluency" in f.lower() and f.lower().endswith(".docx")]
            if ft:
                l["fluencyText"] = fluency_from_doc(os.path.join(fdir, ft[0]))
            summ = [f for f in os.listdir(fdir) if "summative" in f.lower() and f.lower().endswith(".docx")]
            if summ:
                sb = docx_blocks(os.path.join(fdir, summ[0]))
                l["summative"] = {"file": summ[0], "sections": split_sections(sb)[2]}

    cr = None
    for l in lessons:
        fdir = os.path.join(root, l["folder"])
        for f in sorted(os.listdir(fdir)):
            if f.lower().endswith(".docx"):
                cr = footer_copyright(os.path.join(fdir, f))
                if cr:
                    break
        if cr:
            break
    cr = cr or copyright_line(all_lines)
    if not cr:
        issues.append("No copyright line found; using the default '© State of Victoria (Department of Education)'.")
        cr = "© State of Victoria (Department of Education)"

    mentor = None
    if kind == "text":
        mentor = find_mentor(lessons, issues)

    codes = []
    for l in lessons:
        for c in l["codes"]:
            if c not in codes:
                codes.append(c)

    return {
        "id": sid,
        "kind": kind,
        "seq": seq,
        "title": title,
        "levels": levels,
        "pack": zipname,
        "copyright": cr,
        "codes": codes,
        "mentorText": mentor,
        "overview": overview,
        "resources": resources,
        "lessons": lessons,
        "issues": issues,
    }


STAGES = ("activation of prior knowledge", "modelling, demonstration and explanation", "guided practice",
          "independent practice", "independent/supported application", "independent application", "review and reflect",
          "reflect and review", "end of slides")


def skills_practice(path):
    """Text of the department's 'Independent practice' slides (the student task)."""
    p = Presentation(path)
    section = ""
    out = []
    for s in p.slides:
        texts = []
        for (_, _, t, _) in sorted(shape_texts(s), key=lambda x: (x[1], x[0])):
            if isinstance(t, str):
                texts.append(t)
        joined = " ".join(texts).strip().lower()
        if joined in STAGES or (len(texts) == 1 and texts[0].strip().lower() in STAGES):
            section = joined
            continue
        if texts and texts[0].strip().lower() in ("reflect and review", "review and reflect", "end of slides"):
            section = "review"
        if section.startswith("independent") and texts:
            lines = []
            for t in texts:
                for ln in t.split("\n"):
                    ln = re.sub(r"\s+", " ", ln).strip()
                    if not ln or re.search(r"(?i)licen[cs]e|images? from|©|creative commons|supporting resource|copyright|end of slides|DE logo", ln):
                        continue
                    lines.append(ln)
            if lines and not any(re.search(r"(?i)delete when read|click to add|^add text$|instructions only", x) for x in lines):
                out.append(lines[:8])
        if len(out) >= 2:
            break
    return out


def fluency_from_doc(path):
    """Partner A copy of a lesson's Fluency Text: list of lines."""
    blocks = docx_blocks(path)
    lines = []
    started = False
    for b in blocks:
        if b["t"] == "h" and "partner a" in b["text"].lower():
            started = True
            continue
        if b["t"] == "h" and "partner b" in b["text"].lower():
            break
        if not started:
            continue
        if b["t"] == "table":
            for row in b["rows"]:
                cells = [" ".join(x["text"] for x in c["b"]) for c in row]
                cells = [strip_md(c) for c in cells if c.strip()]
                if cells:
                    lines.append(", ".join(cells))
        elif b["t"] in ("p", "li"):
            t = strip_md(b["text"])
            if t:
                lines.append(t)
    return lines


def find_mentor(lessons, issues):
    pat = re.compile(r"(?i)the (?:text|book|texts) used in this sequence (?:is|are)\s*:?\s*(.+)")
    for l in lessons:
        for s in l["sections"]:
            for line in blocks_text(s["blocks"]):
                m = pat.search(strip_md(line))
                if m:
                    cit = m.group(1).strip()
                    return {"citation": cit}
    issues.append("No 'text used in this sequence' line found; mentor text citation missing.")
    return None


if __name__ == "__main__":
    root, zipname, out = sys.argv[1], sys.argv[2], sys.argv[3]
    data = extract(root, zipname)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(f"{data['id']}: {len(data['lessons'])} lessons, {len(data['issues'])} issues")
