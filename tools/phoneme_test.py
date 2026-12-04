"""Test batch: can the Azure voice say single phonics sounds from IPA codes?
Writes MP3s to the folder given (default phoneme-test/). Build-time only, never shipped."""
import os, sys, urllib.request

KEY = os.environ.get("AZURE_SPEECH_KEY", "")
REGION = os.environ.get("AZURE_SPEECH_REGION") or "australiaeast"
if not KEY:
    sys.exit("AZURE_SPEECH_KEY is empty in this job: the secret is not available here.")
VOICE = "en-AU-NatashaNeural"
OUT = sys.argv[1] if len(sys.argv) > 1 else "phoneme-test"

# (letter, IPA, example word, stretchy?)
SOUNDS = [("s", "s", "sun", True), ("m", "m", "mat", True), ("f", "f", "fish", True), ("a", "æ", "ant", True),
          ("t", "t", "tap", False), ("b", "b", "bat", False), ("k", "k", "kite", False)]


def ph(ipa, letter):
    return f"<phoneme alphabet='ipa' ph='{ipa}'>{letter}</phoneme>"


def variants(letter, ipa, word, stretchy):
    v = {"1-plain": ph(ipa, letter)}
    if stretchy:
        v["2-long"] = ph(ipa + "ːː", letter)
    v["3-sound-then-word"] = f"{ph(ipa + 'ː' if stretchy else ipa, letter)}<break time='500ms'/>{word}"
    v["4-sound-sound-word"] = f"{ph(ipa, letter)}<break time='350ms'/>{ph(ipa, letter)}<break time='500ms'/>{word}"
    return v


def synth(inner, path):
    ssml = (f"<speak version='1.0' xml:lang='en-AU'><voice name='{VOICE}'>"
            f"<prosody rate='-10%'>{inner}</prosody></voice></speak>")
    req = urllib.request.Request(
        f"https://{REGION}.tts.speech.microsoft.com/cognitiveservices/v1", data=ssml.encode("utf-8"), method="POST",
        headers={"Ocp-Apim-Subscription-Key": KEY, "Content-Type": "application/ssml+xml",
                 "X-Microsoft-OutputFormat": "audio-24khz-48kbitrate-mono-mp3", "User-Agent": "vicenglish-build"})
    with urllib.request.urlopen(req, timeout=60) as r, open(path, "wb") as f:
        f.write(r.read())


os.makedirs(OUT, exist_ok=True)
for letter, ipa, word, stretchy in SOUNDS:
    for name, inner in variants(letter, ipa, word, stretchy).items():
        path = os.path.join(OUT, f"{letter}-{name}.mp3")
        synth(inner, path)
        print("made", path)
