"""Letter-sound clips for the phonics tiles: "<sound> … <word>", e.g. "sss… sun".

  python3 -I tools/make_sounds.py fetch RAW_DIR        (needs AZURE_SPEECH_KEY; two requests in all)
  python3 -I tools/make_sounds.py build RAW_DIR site    (offline; needs numpy and ffmpeg)
  python3 -I tools/make_sounds.py add site              (offline; only clips that are missing)

fetch asks the Azure voice (en-AU-NatashaNeural) for every sound in one request, from its IPA
code, and every example word in a second request, each separated by a long pause. That keeps the
whole set to a few thousand characters of the free tier.

build cuts those two recordings at the pauses, evens out the loudness (single sounds like k and b
come out far quieter than words), replaces the soft hissy sounds f and th with a clean generated
hiss (turning the recorded ones up made static), and writes site/audio/sounds/<gpc>-<sound>.mp3
plus site/audio/sounds/index.json. See tools/sounds_table.py for the sounds and words.

add makes clips for new pairs in the table without Azure, from recordings already in the site: the
sound from another tile's clip (or, for the short oo, the vowel of "hood") and the word from the
read-aloud audio. A later fetch and build replaces them with fresh recordings.
"""
import json
import os
import subprocess
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sounds_table import PHONEMES, WORDS, key  # noqa: E402
from speech_texts import audio_name  # noqa: E402

VOICE = "en-AU-NatashaNeural"
GAP_MS = 1500
SR = 24000


def ssml(items):
    gap = f"<break time='{GAP_MS}ms'/>"
    body = gap.join(items)
    return (f"<speak version='1.0' xml:lang='en-AU'><voice name='{VOICE}'><prosody rate='-10%'>"
            f"{gap}{body}{gap}</prosody></voice></speak>")


def order():
    sounds = list(PHONEMES)
    words = list(dict.fromkeys(WORDS.values()))
    return sounds, words


def fetch(raw):
    k = os.environ.get("AZURE_SPEECH_KEY", "")
    region = os.environ.get("AZURE_SPEECH_REGION") or "australiaeast"
    if not k:
        sys.exit("AZURE_SPEECH_KEY is not set.")
    os.makedirs(raw, exist_ok=True)
    sounds, words = order()
    jobs = {
        "sounds": [f"<phoneme alphabet='ipa' ph='{PHONEMES[s]}'>{s}</phoneme>" for s in sounds],
        "words": words,
    }
    for name, items in jobs.items():
        doc = ssml(items)
        print(f"{name}: {len(items)} items, {len(doc)} characters of SSML")
        req = urllib.request.Request(
            f"https://{region}.tts.speech.microsoft.com/cognitiveservices/v1", data=doc.encode("utf-8"), method="POST",
            headers={"Ocp-Apim-Subscription-Key": k, "Content-Type": "application/ssml+xml",
                     "X-Microsoft-OutputFormat": "audio-24khz-96kbitrate-mono-mp3", "User-Agent": "vicenglish-build"})
        with urllib.request.urlopen(req, timeout=120) as r, open(os.path.join(raw, f"{name}.mp3"), "wb") as f:
            f.write(r.read())
    with open(os.path.join(raw, "order.json"), "w", encoding="utf-8") as f:
        json.dump({"sounds": sounds, "words": words}, f, ensure_ascii=False, indent=1)


# ---------------------------------------------------------------------------------- build
STOPS_FROM_WORD = {"p": "pin", "t": "tap", "k": "kid"}  # recorded alone these are near silent
GENERATED_HISS = {"f": (900, 11000, 2400), "th": (1400, 11500, 5500)}  # low, high, a little body at
LEVEL = {"stop": 0.6, "hiss": 0.45, "other": 0.8}  # share of a typical word's loudness
MAX_BOOST = 10.0  # about +20 dB; more than this turns up recording noise (static)


def _np():
    import numpy as np  # build only
    return np


def decode(path):
    np = _np()
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(float)


def encode(x, path):
    np = _np()
    pcm = np.clip(x, -30000, 30000).astype(np.int16).tobytes()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-",
                    "-b:a", "64k", path], input=pcm, check=True)


def frames_db(x, fr):
    np = _np()
    n = len(x) // fr
    f = x[:n * fr].reshape(n, fr)
    return 20 * np.log10(np.sqrt((f ** 2).mean(axis=1)) / 32768 + 1e-9)


def split(x, min_gap=0.8, thr=-62.0):
    """Cut a recording at pauses of min_gap seconds or more."""
    fr = 240
    act = frames_db(x, fr) > thr
    gapf = int(min_gap * SR / fr)
    segs, i = [], 0
    while i < len(act):
        if not act[i]:
            i += 1
            continue
        j, quiet = i, 0
        while j < len(act):
            quiet = 0 if act[j] else quiet + 1
            if quiet >= gapf:
                break
            j += 1
        end = j - quiet + 1
        segs.append(x[max(0, i - 2) * fr:min(len(x), (end + 2) * fr)])
        i = j
    return segs


def rms(x):
    return float(_np().sqrt((x ** 2).mean()))


def fade(x, ms_in=8, ms_out=8):
    np = _np()
    x = x.copy()
    a, b = int(SR * ms_in / 1000), int(SR * ms_out / 1000)
    if a:
        x[:a] *= np.sin(np.linspace(0, np.pi / 2, a)) ** 2
    if b:
        x[-b:] *= np.cos(np.linspace(0, np.pi / 2, b)) ** 2
    return x


def hiss(dur, low, high, body, seed=7):
    """A clean soft hiss for f and th: shaped noise with a smooth rise and fall."""
    np = _np()
    n = int(dur * SR)
    noise = np.random.default_rng(seed).standard_normal(n + 4096)
    f = np.fft.rfftfreq(len(noise), 1 / SR)
    shape = np.clip((f - low) / 700, 0, 1) * np.clip((high - f) / 2000, 0, 1)
    shape *= 1 + 0.5 * np.exp(-((f - body) / 900) ** 2)
    y = np.fft.irfft(np.fft.rfft(noise) * shape)[2048:2048 + n]
    return fade(y, 60, 120)


def onset_before_voicing(word):
    """The start of a word up to where the voice comes in: the p in "pin", without the "i"."""
    np = _np()
    fr = 240
    db = frames_db(word, fr)
    start = int(np.argmax(db > db.max() - 40))
    for i in range(start, len(db)):
        w = word[i * fr:(i + 1) * fr]
        sp = np.abs(np.fft.rfft(w * np.hanning(fr)))
        f = np.fft.rfftfreq(fr, 1 / SR)
        voiced = sp[(f > 80) & (f < 900)].sum() > 2.5 * sp[f > 2500].sum()
        if voiced and db[i] > db.max() - 25:
            return fade(word[max(0, start - 1) * fr:max(start + 3, i - 1) * fr], 2, 12)
    return word[:int(0.08 * SR)]


def build(raw, site):
    np = _np()
    with open(os.path.join(raw, "order.json"), encoding="utf-8") as f:
        o = json.load(f)
    sounds = split(decode(os.path.join(raw, "sounds.mp3")))
    words = split(decode(os.path.join(raw, "words.mp3")))
    if len(sounds) != len(o["sounds"]) or len(words) != len(o["words"]):
        sys.exit(f"Could not cut the recordings cleanly: {len(sounds)} sounds for {len(o['sounds'])}, "
                 f"{len(words)} words for {len(o['words'])}.")
    word = {w: fade(x, 4, 30) for w, x in zip(o["words"], words)}
    typical = float(np.median([rms(x) for x in word.values()]))
    sound = {}
    for label, x in zip(o["sounds"], sounds):
        if label in GENERATED_HISS:
            y, kind = hiss(0.6, *GENERATED_HISS[label]), "hiss"
        elif label in STOPS_FROM_WORD:
            y, kind = onset_before_voicing(word[STOPS_FROM_WORD[label]]), "stop"
        else:
            y, kind = fade(x, 4, 25), ("stop" if label in ("b", "d", "g") else "other")
        gain = LEVEL[kind] * typical / max(rms(y), 1.0)
        if kind != "hiss":
            gain = min(gain, MAX_BOOST)
        sound[label] = y * gain
    out = os.path.join(site, "audio", "sounds")
    os.makedirs(out, exist_ok=True)
    silence = lambda s: np.zeros(int(s * SR))
    index = {}
    for (gpc, label), w in WORDS.items():
        k = key(gpc, f"/{label}/")
        encode(np.concatenate([silence(0.08), sound[label], silence(0.5), word[w], silence(0.15)]),
               os.path.join(out, f"{k}.mp3"))
        index[k] = w
    with open(os.path.join(out, "index.json"), "w", encoding="utf-8") as f:
        json.dump({"voice": VOICE, "clips": index}, f, ensure_ascii=False, indent=1, sort_keys=True)
    print(f"Wrote {len(index)} letter-sound clips to {out}")


VOWEL_FROM_WORD = {"uu": ("hood", 0.272, 0.382)}  # word, start and end in seconds of its steady vowel


def stretch(x, times):
    """Lengthen a voiced sound without changing its pitch."""
    np = _np()
    pcm = np.clip(x, -30000, 30000).astype(np.int16).tobytes()
    raw = subprocess.run(["ffmpeg", "-v", "error", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-",
                          "-af", f"atempo={1 / times}", "-f", "s16le", "-"], input=pcm, check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(float)


def add(site):
    np = _np()
    out = os.path.join(site, "audio", "sounds")
    with open(os.path.join(out, "index.json"), encoding="utf-8") as f:
        doc = json.load(f)
    clips = doc["clips"]

    def parts(k):
        """An existing tile clip cut into its sound and its word."""
        p = split(decode(os.path.join(out, f"{k}.mp3")), min_gap=0.3)
        if len(p) != 2:
            sys.exit(f"Could not cut {k}.mp3 into a sound and a word.")
        return p

    def spoken(w):
        return decode(os.path.join(site, "audio", f"{audio_name(w)}.mp3"))

    new = [(g, s) for g, s in WORDS if key(g, s) not in clips]
    silence = lambda s: np.zeros(int(s * SR))
    for g, s in new:
        like = next((k for k in clips if k.endswith(f"-{s}")), None)
        if like:
            sound = parts(like)[0]
        elif s in VOWEL_FROM_WORD:
            w, a, b = VOWEL_FROM_WORD[s]
            sound = fade(stretch(spoken(w)[int(a * SR):int(b * SR)], 2.0), 12, 60)
            sound *= rms(parts("u-u")[0]) / rms(sound)  # as loud as the other short vowels
        else:
            sys.exit(f"No recording to make /{s}/ from: use fetch and build.")
        word = fade(split(spoken(WORDS[g, s]), min_gap=0.3)[0], 4, 30)
        word *= rms(parts("u-u")[1]) / rms(word)
        k = key(g, s)
        encode(np.concatenate([silence(0.08), sound, silence(0.5), word, silence(0.15)]), os.path.join(out, f"{k}.mp3"))
        clips[k] = WORDS[g, s]
        print(f"Added {k}.mp3 ({WORDS[g, s]})")
    with open(os.path.join(out, "index.json"), "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1, sort_keys=True)


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "fetch":
        fetch(sys.argv[2])
    elif len(sys.argv) >= 4 and sys.argv[1] == "build":
        build(sys.argv[2], sys.argv[3])
    elif len(sys.argv) >= 3 and sys.argv[1] == "add":
        add(sys.argv[2])
    else:
        sys.exit(__doc__)
