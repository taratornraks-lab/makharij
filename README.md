# Teacher audio for the Makharij / Tajweed website (step by step)

What this does: Gemini listens to each lecture and returns a list of timestamps with titles. The Python script cuts the MP3 into short clips, sorts them into folders and connects them to `index.html`. On every rule, sifah and letter page a button **🎧 ฟังอาจารย์อับดุลวาริสสอน** then appears, with the clips, the Arabic examples, the mistakes the teacher warns about and the correct way he teaches.

---

## Step 0: Set up the folder (once)

Unzip this package into your website folder so it looks like this:

```
Makharaj file\
  index.html                       <- the updated website (replace your old one)
  cut_tajweed_audio.py             <- the cutting script
  Gemini_System_Prompt_Tajweed.md  <- the prompt for Gemini
  README.md                        <- this guide
  lectures\                        <- put the lecture MP3s here
  gemini_json\                     <- put Gemini's answers here
```

Copy (don't move) your MP3s from `C:\Users\manyd\Downloads\Telegram Desktop` into `lectures\`.
Keep the number at the start of each file name (`01_...mp3`, `02_...mp3`): the script uses it to match the JSON to the MP3.

## Step 1: Install Python and ffmpeg (once)

1. **Python:** download from https://www.python.org/downloads/ and run the installer. On the first screen tick **"Add python.exe to PATH"**.
2. **ffmpeg:** open **PowerShell** (Start menu → type `powershell`) and run:
   ```
   winget install Gyan.FFmpeg
   ```
   Close PowerShell and open it again.
3. Check both work:
   ```
   python --version
   ffmpeg -version
   ```
   Each should print a version number. If `ffmpeg` is "not recognized", restart the computer and try again.

No extra Python packages are needed.

## Step 2: Let Gemini listen to a lecture (repeat for each lecture)

1. Go to **https://aistudio.google.com** and sign in.
2. Click **Create prompt** / new chat.
3. Open `Gemini_System_Prompt_Tajweed.md` in Notepad, select all (Ctrl+A), copy, and paste it into **System instructions** (at the top of the chat).
4. On the right, choose the strongest model available (a "Pro" model if you have it). Set **Temperature** to about **0.2**.
5. In the message box, attach the MP3 (the ➕ / upload button) and type:
   ```
   Lecture 01
   ```
6. Click **Run** and wait. A 1-hour file can take a few minutes.
7. Copy Gemini's whole answer (the JSON that starts with `{`).
8. In Notepad, paste it and **Save As** → `gemini_json\L01.json`, with **Encoding: UTF-8**.
   (If Gemini wrapped it in ```json … ```, that's fine: the script removes it.)

Repeat for lecture 02 → `L02.json`, and so on.

**If a file is too big or the answer gets cut off:** split the lecture into parts (for example 0–30 min and 30–60 min) and send each part separately. Write in the message: `Lecture 01, part 2, starts at 00:30:00`. Save it as `L01_p2.json` and add this line near the top of the JSON, after the first `{`:
```
"part_start": "00:30:00",
```
The script then shifts the times and joins the parts by itself.

## Step 3: Check Gemini's answer

In PowerShell, go to your folder and run the check:
```
cd "C:\Users\manyd\OneDrive\Desktop\Makharaj file"
python cut_tajweed_audio.py --check
```
It lists problems, for example:
- `end … is after the audio ends`: Gemini got a time wrong. Fix it in the JSON.
- `overlaps the previous segment`: two segments overlap. Adjust the times.
- `unknown section id`: Gemini invented an id. The clip still appears, under "✦ หัวข้อที่ยังไม่มีในเว็บ". Fix it if you know the right id.
- `low confidence`: listen to that clip carefully later.

Edit the JSON in Notepad, save, and run the check again.

## Step 4: Cut the audio and link it to the website

```
python cut_tajweed_audio.py
```
This creates:
```
audio\
  clips\L01\L01_001_topic-intro_explain.mp3
  clips\L01\L01_002_sifa-hams_explain.mp3
  ...
  manifest.js      <- what index.html reads (don't edit by hand)
  manifest.json    <- the same data, easy to read
  review.csv       <- a list of all clips; open it in Excel to check
```
The cut points are moved automatically to the nearest small pause, so clips don't start or end mid-word.

Other options:
```
python cut_tajweed_audio.py 1 3      # only lectures 1 and 3
python cut_tajweed_audio.py --force  # cut again even if the clips exist
```
After you fix a JSON, just run the script again. It replaces only that lecture's clips and keeps the others.

## Step 5: Open the website

Double-click `index.html`. You'll see:
- **🎧 บทเรียนเสียง** in the top menu: every clip grouped by lecture, with search and filters (explanation, examples, common mistakes, correct way…).
- On a rule, sifah or letter page: the button **🎧 ฟังอาจารย์อับดุลวาริสสอน** opens:
  - ⚠ the mistakes the teacher warns about and ✓ the correct way he teaches, each with a ▶ button that jumps to that clip
  - each clip with a player, speed buttons (0.75× / 1× / 1.25×), the Arabic examples, and a summary
  - **AI notes** in a dashed box, labelled as not the teacher's words
- On the home page and in the Tajweed learning path, links showing how many clips each chapter has.

Before the `audio` folder exists, the site works as before, without the buttons.

## Step 6: Teacher check (recommended)

1. Open `audio\review.csv` in Excel and listen to the clips.
2. To fix a title, time or label, edit `gemini_json\L01.json`, then run `python cut_tajweed_audio.py` again.
3. When the teacher has checked a segment, add `"approved": true,` inside that segment in the JSON. The site then shows **✓ อาจารย์ตรวจแล้ว** on that clip.
4. Delete any `ai_notes_th` the teacher disagrees with.

## Settings

Open `cut_tajweed_audio.py` in Notepad. The **SETTINGS** block at the top holds:
- `TEACHER` / `BUTTON`: the teacher's name and the button text. Check the spelling of the name.
- `BITRATE`: `64k` is clear for speech. Use `96k` for better quality but bigger files.
- `MIN_SECONDS`: segments shorter than this are skipped.
- `SNAP_WINDOW`: how far, in seconds, a cut may move to find a pause.
- `LECTURE_DIR` / `JSON_DIR`: change these if your folders are elsewhere.

## Share the website

Share the whole folder: `index.html` + the `audio` folder. `lectures\` and `gemini_json\` are only needed to re-cut.
Size: about 0.5 MB per minute of clips, so 16 one-hour lectures come to roughly 300–450 MB.

## Section ids (what Gemini can link to)

| id | links to |
|---|---|
| `rule:izh_halq` … | a Tajweed rule page |
| `sifa:hams` … | a sifah on the Sifat page |
| `letter:sin` … | a letter page |
| `region:throat` / `jawf` / `tongue` / `lips` | a makhraj region (shown on letter pages) |
| `chapter:izh` … | a Tajweed chapter (shown on its rule pages) |
| `topic:intro`, `topic:lahn`, `topic:adab`, `topic:waqf` … | general topics (Audio lessons page) |
| `new:something` | a topic not yet on the site (Audio lessons → ✦) |

The full list is at the bottom of `Gemini_System_Prompt_Tajweed.md`.
