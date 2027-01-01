"""Pre-generate read-aloud audio with Azure Speech (free F0 tier), for serving from the site.

Usage (in the GitHub Action):
  AZURE_SPEECH_KEY=... AZURE_SPEECH_REGION=australiaeast python3 -I tools/make_audio.py site/data site/audio

- One MP3 per distinct text, named after a hash of the voice and the text, so only new or
  changed text is ever sent. Files that already exist are never re-made.
- Keeps to the free tier: at most AUDIO_MONTHLY_CHARS characters a calendar month (default
  480,000 of the 500,000 free), about AUDIO_PER_MINUTE requests a minute (default 18, under the
  F0 limit of 20), and stops after AUDIO_MINUTES minutes (default 40). Whatever is left is made on
  the next run (the workflow also runs once a day until everything has audio).
- Writes site/audio/index.json (voice + the files that exist). The app plays a file when it is
  listed and otherwise uses the device's own speech with lang en-AU.
- With no key set it does nothing and exits 0, so the site still deploys.
Devices never contact Azure: only this build step does.
"""
import datetime
import http.client
import json
import os
import sys
import time
import urllib.error
import urllib.request
from xml.sax.saxutils import escape

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from speech_texts import VOICE, all_texts, audio_name  # noqa: E402

DATA = sys.argv[1] if len(sys.argv) > 1 else "site/data"
OUT = sys.argv[2] if len(sys.argv) > 2 else "site/audio"
KEY = os.environ.get("AZURE_SPEECH_KEY", "").strip()
REGION = os.environ.get("AZURE_SPEECH_REGION", "australiaeast").strip() or "australiaeast"
MONTHLY = int(os.environ.get("AUDIO_MONTHLY_CHARS", "480000"))
PER_MIN = int(os.environ.get("AUDIO_PER_MINUTE", "18"))
MINUTES = float(os.environ.get("AUDIO_MINUTES", "40"))
RATE = os.environ.get("AUDIO_RATE", "-10%")


def write_index(texts):
    have = sorted(f[:-4] for f in os.listdir(OUT) if f.endswith(".mp3"))
    wanted = {audio_name(t) for t in texts}
    # remove audio for text that is no longer in the app
    for h in have:
        if h not in wanted:
            os.remove(os.path.join(OUT, f"{h}.mp3"))
    files = sorted(h for h in have if h in wanted)
    with open(os.path.join(OUT, "index.json"), "w", encoding="utf-8") as f:
        json.dump({"voice": VOICE, "files": files}, f, separators=(",", ":"))
    return len(files), len(wanted)


def synth(text):
    ssml = (f"<speak version='1.0' xml:lang='en-AU'><voice name='{VOICE}'>"
            f"<prosody rate='{RATE}'>{escape(text)}</prosody></voice></speak>")
    req = urllib.request.Request(
        f"https://{REGION}.tts.speech.microsoft.com/cognitiveservices/v1",
        data=ssml.encode("utf-8"), method="POST",
        headers={"Ocp-Apim-Subscription-Key": KEY, "Content-Type": "application/ssml+xml",
                 "X-Microsoft-OutputFormat": "audio-24khz-48kbitrate-mono-mp3", "User-Agent": "vicenglish-build"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def main():
    os.makedirs(OUT, exist_ok=True)
    texts = all_texts(DATA)
    if not KEY:
        n, total = write_index(texts)
        print(f"AZURE_SPEECH_KEY not set: skipping audio generation ({n} of {total} texts already have audio).")
        return
    usage_path = os.path.join(OUT, "usage.json")
    usage = {}
    if os.path.exists(usage_path):
        usage = json.load(open(usage_path, encoding="utf-8"))
    month = datetime.date.today().strftime("%Y-%m")
    used = usage.get(month, 0)
    todo = [t for t in texts if not os.path.exists(os.path.join(OUT, f"{audio_name(t)}.mp3"))]
    print(f"{len(todo)} texts need audio ({sum(len(t) for t in todo)} characters); {used} characters used this month.")
    start = time.time()
    gap = 60.0 / max(1, PER_MIN)
    made = 0
    failures = 0
    try:
        for t in todo:
            if time.time() - start > MINUTES * 60:
                print("Time budget reached; the rest will be made on the next run.")
                break
            if used + len(t) > MONTHLY:
                print(f"Monthly character budget reached ({used}); the rest will be made next month.")
                break
            t0 = time.time()
            for attempt in range(4):
                try:
                    audio = synth(t)
                    break
                except urllib.error.HTTPError as e:
                    if e.code in (429, 503):
                        wait = int(e.headers.get("Retry-After") or 30)
                        time.sleep(min(120, wait * (attempt + 1)))
                        continue
                    if e.code in (401, 403):
                        print(f"Azure refused the key (HTTP {e.code}); check AZURE_SPEECH_KEY and AZURE_SPEECH_REGION.")
                        write_index(texts)
                        return
                    print(f"HTTP {e.code} for a text of {len(t)} characters; skipped.")
                    audio = None
                    break
                # A dropped connection mid-download (IncompleteRead, reset) is retried like a timeout.
                except (urllib.error.URLError, http.client.HTTPException, ConnectionError, TimeoutError):
                    time.sleep(10)
                    audio = None
            else:
                audio = None
            if audio:
                with open(os.path.join(OUT, f"{audio_name(t)}.mp3"), "wb") as f:
                    f.write(audio)
                used += len(t)
                made += 1
            else:
                failures += 1
                if failures > 20:
                    print("Too many failures; stopping.")
                    break
            usage[month] = used
            if made % 50 == 0:
                json.dump(usage, open(usage_path, "w"), indent=1)
            time.sleep(max(0.0, gap - (time.time() - t0)))
    finally:
        # Save progress and the clip list even if the run stops on an unexpected error,
        # so the clips already made are played by the app.
        json.dump(usage, open(usage_path, "w"), indent=1)
        n, total = write_index(texts)
    print(f"Made {made} files this run. {n} of {total} texts now have audio. {used} characters used in {month}.")


if __name__ == "__main__":
    main()
