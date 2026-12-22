"""Letter-sound clips for the phonics tiles: "<sound> … <word>", e.g. "sss… sun".

  python3 -I tools/make_sounds.py fetch RAW_DIR        (needs AZURE_SPEECH_KEY; two requests in all)
  python3 -I tools/make_sounds.py build RAW_DIR site    (offline; needs numpy and ffmpeg)

fetch asks the Azure voice (en-AU-NatashaNeural) for every sound in one request, from its IPA
code, and every example word in a second request, each separated by a long pause. That keeps the
whole set to a few thousand characters of the free tier.

build cuts those two recordings at the pauses, evens out the loudness (single sounds like k and b
come out far quieter than words), replaces the soft hissy sounds f and th with a clean generated
hiss (turning the recorded ones up made static), and writes site/audio/sounds/<gpc>-<sound>.mp3
plus site/audio/sounds/index.json. See tools/sounds_table.py for the sounds and words.
"""
import json
import os
import subprocess
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sounds_table import PHONEMES, WORDS, key  # noqa: E402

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


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "fetch":
        fetch(sys.argv[2])
    elif len(sys.argv) >= 4 and sys.argv[1] == "build":
        build(sys.argv[2], sys.argv[3])  # noqa: F821  (defined below once written)
    else:
        sys.exit(__doc__)
