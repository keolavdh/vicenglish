# VicEnglish

A free, static English lesson app for children, made from the Victorian Department of Education's English sequence packs. Sister app to VicMath: same look, same rules.

- **Welcome page**: on first load (nothing saved on the device) and after "Clear everything" the app opens on a welcome page where the child picks a level. "Change level" on the home screen goes back to it.
- **Child mode** (the default): one calm screen at a time, never scrolls. Big tiles, big buttons, read-aloud with an Australian English voice.
- **Writing pad**: writing screens (sentence and paragraph tasks, spelling and grammar practice, dictation) have a "Write here" button that opens a full-screen pad with handwriting lines (dotted midline for Foundation to Level 2, ruled lines from Level 3), Undo, Clear and four pen colours. Works with a finger, mouse or Apple Pencil (pressure changes the line width; the palm is ignored once a pen is used). No marking: the child still taps "I did it".
- **Grown-up mode**: the department's full lesson plans, success criteria, vocabulary, answers and where each answer came from. Behind a parental gate (a multiplication question written in words).

## Put it on GitHub Pages

1. Upload everything in this folder to a GitHub repository (including the hidden `.github/` folder and `.gitignore`).
2. In the repository: **Settings → Pages → Source: GitHub Actions**.
3. Every push to `main` runs `tools/validate.py` and then publishes the `site/` folder.

## Rules the app keeps

- Static site only: HTML, CSS and plain JavaScript modules. No server, no accounts, no build step to run it.
- No personal data, no tracking, nothing loaded from another site. Fonts are served from `site/vendor/fonts/`. A strict Content-Security-Policy enforces this and the validator checks it.
- Read-aloud plays MP3 files made at build time with Azure Speech (voice `en-AU-NatashaNeural`) and served from `site/audio/`. A line with no file is read by the device's own speech (`speechSynthesis`) with `lang = "en-AU"`. Devices never contact Azure.
- Saving is off by default. If turned on in Settings, it uses `localStorage` on that device only, including writing-pad drawings (one entry per lesson screen, `vicenglish.pad.*`). Turning saving off deletes them.
- Answers come from the department. Anything VicEnglish writes (child wording) carries `checked: false` and is listed in `REVIEW.md` until confirmed.
- Third-party pictures in the department's slides are never copied into the app. The Foundation Levels A–D picture-book sequences (built around published books) are left out: only the literacy and phonics, spelling, grammar, punctuation and writing sequences are included. A level with no sequences gets no tab.
- Department content © State of Victoria (Department of Education), CC BY 4.0, credited in every footer and on the About page.

## Read-aloud audio (Azure Speech, free tier)

1. In the Azure portal create a **Speech** resource (Create a resource → search "Speech" → Speech service), region **Australia East**, pricing tier **Free F0**. Under **Keys and Endpoint** copy **KEY 1**.
2. In the GitHub repository: **Settings → Secrets and variables → Actions → New repository secret**: `AZURE_SPEECH_KEY` (the key) and `AZURE_SPEECH_REGION` (`australiaeast`).
3. That's all. Deploys (`.github/workflows/pages.yml`) take about a minute and don't wait for audio. Once a night, and whenever you press **Run workflow** under **Actions → Make read-aloud audio**, `.github/workflows/audio.yml` runs `tools/make_audio.py`, saves any new clips and redeploys the site. `make_audio.py`:
   - lists every line the app can read aloud (`tools/speech_texts.py`) and makes an MP3 only for lines that don't have one yet (files are named after a hash of the voice and the text, so changed text gets new audio and nothing is made twice);
   - stays inside the free tier: at most 480,000 characters a calendar month (the free allowance is 500,000) and about 18 requests a minute, for up to 40 minutes a run;
   - saves the new files to `site/audio/` in the repository (commit "Add read-aloud audio [skip ci]") and updates `site/audio/index.json`.

All the current lessons need about 8,900 lines (about 580,000 characters), so full audio takes a couple of weeks of daily runs and spills into a second month; the youngest levels are done first. Until a line has audio, the device's own speech reads it. If the secrets are missing no audio is made and the site still deploys. Tune with the environment variables `AUDIO_MONTHLY_CHARS`, `AUDIO_PER_MINUTE`, `AUDIO_MINUTES`.

## Letter sounds (phonics tiles)

On "Say the sounds" and "New sound" screens each letter tile is a button: a tap plays the sound and then an example word spelt with those letters ("sss… sun", "ai… rain"). The 83 clips are in `site/audio/sounds/` and are made once, not nightly:

- `tools/sounds_table.py` lists every letter-and-sound pair the lessons use, the IPA code the Azure voice is given, and the example word. `tools/validate.py` fails if a lesson uses a pair with no clip.
- `python3 -I tools/make_sounds.py fetch RAW_DIR` asks Azure for all the sounds in one request and all the words in another (about 5,000 characters in all).
- `python3 -I tools/make_sounds.py build RAW_DIR site` (needs numpy and ffmpeg) cuts those recordings apart, evens out the loudness, takes p, t and k from the start of "pin", "tap" and "kid" (on their own they come out near silent), replaces f and th with a clean generated hiss, and writes the clips.
- `python3 -I tools/make_sounds.py add site` makes only the missing clips, offline, from recordings already in the site. It made "ow… cow" and "oo… book"; the short "oo" on its own is the vowel cut from "hood" and lengthened.

Some letters get a second sound in a later set ("ie" is *chief* in Set 15 and *tie* in Set 16). `SET_SOUNDS` in `tools/build_content.py` says which sound a tile plays there, and `tools/validate.py` fails if two sets teach the same letters with the same sound as new.

## Adding new packs

Department zips stay outside the repository.

```sh
pip install python-docx python-pptx jsonschema   # and poppler-utils for pdftotext
tools/build.sh /path/to/folder/of/zips
```

This unpacks each zip into its own folder (outside the repo), extracts it to `content/extracted/<pack>.json`, rebuilds `site/data/`, validates, and rewrites `REVIEW.md`. Running `tools/build.sh` with no folder rebuilds from the already extracted JSON. Bump `VERSION` in `site/sw.js` for each release.

### Confirming child wording

`content/child-wording.json` maps a wording key (shown in `REVIEW.md` and in `site/data`) to confirmed text:

```json
{ "E-LF-S01-phonics-plus-set-1/LP01/intro": { "text": "I'm learning to read the sounds ‘s’, ‘t’, ‘a’.", "checked": true } }
```

## Layout

| Path | What |
|---|---|
| `site/` | The app (published as-is) |
| `site/data/catalogue.json`, `site/data/sequences/*.json` | Built content |
| `content/extracted/` | One JSON per department pack (from the extractor) |
| `content/child-wording.json` | Confirmed child wording |
| `tools/unpack.py`, `extract.py`, `docx_blocks.py` | Pack reading |
| `tools/build_content.py` | Builds the site data and child screens |
| `tools/validate.py` | Schema, content and no-third-party checks (runs in CI) |
| `tools/review_report.py` | Writes `REVIEW.md` |
| `tools/speech_texts.py`, `tools/make_audio.py` | Read-aloud audio (build time only) |
| `tests/browser.mjs` | Playwright checks: every child screen fits at iPad and phone sizes, grown-up routes, the gate, read-aloud language |
| `logo/` | Logo sources (`logo/src/build.py` rebuilds the SVGs) |

To run the browser tests: serve `site/` (for example `npx http-server site -p 8123`) and run `node tests/browser.mjs`.
