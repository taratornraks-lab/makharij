#!/usr/bin/env python3
"""
cut_tajweed_audio.py: cut the teacher's lecture MP3s into short clips using Gemini's JSON,
sort them into folders, and build audio/manifest.js so index.html shows a
"🎧 ฟังอาจารย์สอน" button on every matching rule / sifah / letter page.

Folder layout (put this script in your website folder, next to index.html):

    Makharaj file/
      index.html
      cut_tajweed_audio.py        <- this file
      lectures/                   <- the original MP3s: 01_....mp3, 02_....mp3 ...
      gemini_json/                <- Gemini's answers: L01.json, L02.json ... (any name with the number)
      audio/                      <- CREATED by this script: clips/L01/*.mp3 + manifest.js

Run:   python cut_tajweed_audio.py            (all lectures that have a JSON)
       python cut_tajweed_audio.py 1 3        (only lectures 1 and 3)
       python cut_tajweed_audio.py --check    (only check the JSON, cut nothing)
       python cut_tajweed_audio.py --force    (re-cut even clips that already exist)
Needs: Python 3.8+ and ffmpeg (https://www.gyan.dev/ffmpeg/builds/ or  winget install Gyan.FFmpeg)
"""
import argparse, csv, json, re, shutil, subprocess, sys
from datetime import datetime
from pathlib import Path

# ============================== SETTINGS (edit these) ==============================
HERE = Path(__file__).resolve().parent
LECTURE_DIR = HERE / "lectures"          # original MP3 files, names start with the lecture number
JSON_DIR    = HERE / "gemini_json"       # Gemini's JSON answers
SITE_DIR    = HERE                       # folder that contains index.html
TEACHER     = {"th": "อาจารย์อับดุลวาริส", "en": "Ustadh Abdul Waris"}
BUTTON      = {"th": "ฟังอาจารย์อับดุลวาริสสอน", "en": "Listen to Ustadh Abdul Waris"}
COURSE      = "วิชาตัจญ์วีด อัลกุรอาน 101"
BITRATE     = "48k"      # 48k mono is clear for speech (~0.36 MB per minute); keeps all 16 lectures well under GitHub Pages' 1 GB
AUDIO_BASE  = ""         # leave "" if the audio folder sits next to index.html. If the clips live in another GitHub Pages repo, put its address here, e.g. "https://YOURNAME.github.io/tajweed-audio/"
MONO        = True
MIN_SECONDS = 6          # shorter segments are skipped
SNAP_WINDOW = 4.0        # move cut points up to this many seconds to the nearest pause
PAD         = 0.25       # keep this much of the pause around each clip
FADE        = 0.3        # fade in/out in seconds
SKIP_TYPES  = {"skip"}   # segment types that are not cut
# ===================================================================================

VALID_IDS = set(["topic:intro", "topic:hukm", "topic:lahn", "topic:adab", "topic:istiadha_basmala", "topic:letters_names", "topic:makharij_overview", "topic:sifat_overview", "topic:strength", "topic:waqf", "topic:practice", "region:throat", "region:jawf", "region:tongue", "region:lips", "letter:alif", "letter:ba", "letter:ta", "letter:tha", "letter:jim", "letter:ha", "letter:kha", "letter:dal", "letter:dhal", "letter:ra", "letter:zay", "letter:sin", "letter:shin", "letter:sad", "letter:dad", "letter:ta_emphatic", "letter:dha", "letter:ayn", "letter:ghayn", "letter:fa", "letter:qaf", "letter:kaf", "letter:lam", "letter:mim", "letter:nun", "letter:waw", "letter:ha_throat", "letter:hamza", "letter:ya", "sifa:hams", "sifa:jahr", "sifa:shiddah", "sifa:rakhawah", "sifa:tawassut", "sifa:istila", "sifa:istifal", "sifa:itbaq", "sifa:infitah", "sifa:ismat", "sifa:dhalaqah", "sifa:qalqalah", "sifa:lin", "sifa:takrir", "sifa:tafashshi", "sifa:istitalah", "sifa:safir", "sifa:inhiraf", "chapter:hr", "chapter:izh", "chapter:idg", "chapter:ikh", "chapter:iql", "chapter:gh", "chapter:md", "chapter:ra", "chapter:lam", "chapter:sk", "rule:fatha", "rule:kasra", "rule:damma", "rule:tanwin", "rule:sukun", "rule:shadda", "rule:izh_halq", "rule:izh_shaf", "rule:izh_ashadd", "rule:izh_mutlaq", "rule:izh_qamar", "rule:izh_am", "rule:izh_jaiz", "rule:izh_idgham", "rule:idg_gh", "rule:idg_mim", "rule:idg_bila", "rule:idg_mith", "rule:idg_muq", "rule:idg_jtam", "rule:idg_jnaq", "rule:idg_shams", "rule:idg_am", "rule:ikh_haq", "rule:ikh_a", "rule:ikh_d", "rule:ikh_w", "rule:ikh_shaf", "rule:ikh_harf", "rule:iqlab", "rule:gh_wajib", "rule:gh_special", "rule:md_asli", "rule:md_iwad", "rule:md_badal", "rule:md_silah", "rule:md_tamkin", "rule:md_munf", "rule:md_mutt", "rule:md_taz", "rule:md_arid", "rule:md_layn", "rule:md_lkm", "rule:md_lkk", "rule:md_lharf", "rule:md_farq", "rule:ra_tarq", "rule:ra_tafkh", "rule:ra_both", "rule:lam_tafkh", "rule:lam_tarq", "rule:saktah"])
TYPES = {"explain", "example", "mistake", "correct_way", "drill", "qa", "summary", "advice", "skip"}
AUDIO_EXT = (".mp3", ".m4a", ".wav", ".ogg", ".aac", ".mp4")

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


FFMPEG = "ffmpeg"

def find_ffmpeg():
    """Find ffmpeg even if this terminal was opened before it was installed (PATH not refreshed)."""
    global FFMPEG
    exe = shutil.which("ffmpeg")
    if not exe and sys.platform.startswith("win"):
        import glob, os
        la = os.environ.get("LOCALAPPDATA", "")
        cands = [os.path.join(la, "Microsoft", "WinGet", "Links", "ffmpeg.exe")]
        cands += glob.glob(os.path.join(la, "Microsoft", "WinGet", "Packages", "Gyan.FFmpeg*", "*", "bin", "ffmpeg.exe"))
        cands += glob.glob(r"C:\ffmpeg*\bin\ffmpeg.exe") + glob.glob(r"C:\Program Files\ffmpeg*\bin\ffmpeg.exe")
        exe = next((c for c in cands if os.path.isfile(c)), None)
    if not exe:
        try:
            import imageio_ffmpeg                      # pip install imageio-ffmpeg  (ships its own ffmpeg)
            exe = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            exe = None
    if not exe:
        die("ffmpeg not found.\n"
            "  Fix 1: close ALL terminals / VS Code and open a new one (PATH refreshes only for new windows).\n"
            "  Fix 2: run   python -m pip install imageio-ffmpeg   and then run this script again.")
    FFMPEG = exe
    print(f"using ffmpeg: {exe}")

def die(msg):
    print("ERROR: " + msg); sys.exit(1)

def run(cmd):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        die("ffmpeg failed:\n" + " ".join(map(str, cmd)) + "\n" + r.stderr[-1500:])
    return r.stdout + r.stderr

def duration(p):
    r = subprocess.run([FFMPEG, "-hide_banner", "-i", str(p)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", r.stderr)
    if not m: die(f"cannot read the length of {p}")
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))

def to_sec(v):
    if isinstance(v, (int, float)): return float(v)
    t = 0.0
    for part in str(v).strip().replace(",", ".").split(":"):
        t = t * 60 + float(part)
    return t

def hms(t):
    t = max(0.0, t); h, m, s = int(t // 3600), int(t % 3600 // 60), t % 60
    return f"{h}:{m:02d}:{s:04.1f}" if h else f"{m}:{s:04.1f}"

def num_in(name):
    m = re.search(r"(\d+)", Path(name).stem)
    return int(m.group(1)) if m else None

def slug(x):
    return re.sub(r"[^a-z0-9]+", "-", str(x).lower()).strip("-")[:40] or "x"

def _salvage(t):
    """Gemini answer was cut off: keep every complete segment found before the cut."""
    i = t.find('"segments"')
    if i < 0: return None
    dec = json.JSONDecoder(strict=False)
    j = t.find("[", i) + 1
    segs = []
    while True:
        k = t.find("{", j)
        if k < 0: break
        try:
            o, end = dec.raw_decode(t, k)
        except json.JSONDecodeError:
            break
        segs.append(o); j = end
    head = t[:i].rstrip().rstrip(",") + "}"
    try: d = json.loads(head, strict=False)
    except Exception: d = {}
    d["segments"] = segs
    return d, segs

def fix_id(x):
    """Accept a bare id such as 'sifat_overview' by trying the usual prefixes."""
    x = str(x)
    if x in VALID_IDS or x.startswith("new:"): return x
    for pre in ("topic:", "rule:", "letter:", "sifa:", "region:", "chapter:"):
        if pre + x in VALID_IDS: return pre + x
    return "new:" + slug(x)

def _loads(t):
    """Parse the first JSON object in t; ignore any junk after it."""
    k = t.find("{")
    if k < 0: raise json.JSONDecodeError("no object", t, 0)
    return json.JSONDecoder(strict=False).raw_decode(t, k)[0]

def _raw_response(t):
    """Text of a (possibly cut-off) {"response": "<escaped json>"} wrapper, un-escaped."""
    m = re.match(r'\s*\{\s*"response"\s*:\s*"', t)
    if not m: return None
    body = t[m.end():]
    out, i = [], 0
    while i < len(body):
        ch = body[i]
        if ch == "\\" and i + 1 < len(body):
            n = body[i + 1]
            if n == "u" and i + 5 < len(body):
                try: out.append(chr(int(body[i + 2:i + 6], 16))); i += 6; continue
                except ValueError: pass
            out.append({"n": "\n", "t": "\t", "r": "\r"}.get(n, n)); i += 2; continue
        if ch == '"': break
        out.append(ch); i += 1
    return "".join(out)

def read_json(p):
    """Read Gemini's answer: tolerates ``` fences, a {"response": "..."} wrapper,
    line breaks inside strings, and answers that were cut off (keeps complete segments)."""
    t = p.read_text(encoding="utf-8-sig").strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    if "{" not in t: die(f"{p.name}: no JSON object found")
    inner = _raw_response(t)
    if inner is not None:
        t = inner
    cut = False
    try:
        d = _loads(t)
        if isinstance(d, dict) and "segments" not in d and isinstance(d.get("response"), (str, dict)):
            d = d["response"] if isinstance(d["response"], dict) else _loads(d["response"])
    except json.JSONDecodeError:
        r = _salvage(t)
        if r is None:
            die(f"{p.name}: invalid JSON. Ask Gemini 'return the same JSON again, valid, nothing else'.")
        d, segs = r
        print(f"WARNING: {p.name} was cut off; kept {len(segs)} complete segments "
              f"(up to {segs[-1].get('end', '?') if segs else '?'}). "
              f"Ask Gemini for the rest (README: cut-off answers).")
    return d

def find_lectures(only):
    if not LECTURE_DIR.exists(): die(f"folder not found: {LECTURE_DIR}  (put the lecture MP3s there)")
    if not JSON_DIR.exists(): die(f"folder not found: {JSON_DIR}  (save Gemini's answers there)")
    mp3 = {}
    for p in sorted(LECTURE_DIR.iterdir()):
        if p.suffix.lower() in AUDIO_EXT and num_in(p.name) is not None:
            mp3.setdefault(num_in(p.name), p)
    jobs = {}
    for p in sorted(JSON_DIR.glob("*.json")) + sorted(JSON_DIR.glob("*.txt")):
        d = read_json(p)
        n = d.get("lecture") or num_in(p.name)
        try: n = int(n)
        except Exception: die(f"{p.name}: cannot tell the lecture number (name the file L01.json)")
        part_off = to_sec(d["part_start"]) if d.get("part_start") not in (None, "") else None
        if part_off is None:
            m = re.search(r"_p(\d+)", p.stem)
            if m: die(f"{p.name}: this is a PART file. Add  \"part_start\": \"00:20:00\"  (where this part starts) to the JSON.")
            part_off = 0.0
        if only and n not in only: continue
        if n not in mp3: die(f"{p.name} is lecture {n}, but no MP3 starting with {n:02d} is in {LECTURE_DIR}")
        jobs.setdefault(n, {"mp3": mp3[n], "files": []})["files"].append((p, d, part_off))
    if not jobs: die("nothing to do: no JSON files matched (or the lecture numbers you asked for have no JSON)")
    return jobs

def merge_segments(files):
    info, segs = {}, []
    for p, d, off in sorted(files, key=lambda x: x[2]):
        if not info or not info.get("lecture_title_th"):
            info = {"lecture_title_th": d.get("lecture_title_th", ""), "lecture_summary_th": d.get("lecture_summary_th", "")}
        for s in d.get("segments", []):
            try:
                s["_a"], s["_b"] = to_sec(s["start"]) + off, to_sec(s["end"]) + off
            except Exception:
                s["_a"], s["_b"] = -1, -1
            s["_src"] = p.name
            segs.append(s)
    segs.sort(key=lambda s: s["_a"])
    out = []                                   # drop duplicates from overlapping parts
    for s in segs:
        if out and abs(s["_a"] - out[-1]["_a"]) < 20 and set(s.get("sections") or []) & set(out[-1].get("sections") or []):
            if s["_b"] > out[-1]["_b"]: out[-1]["_b"] = s["_b"]
            continue
        out.append(s)
    return info, out

def check(segs, dur):
    probs, prev = {}, 0.0
    for i, s in enumerate(segs):
        m = []
        a, b = s["_a"], s["_b"]
        if a < 0 or b <= a: m.append("start/end missing or end before start")
        if b > dur + 3: m.append(f"end {hms(b)} is after the audio ends ({hms(dur)})")
        if a < prev - 3: m.append(f"overlaps the previous segment by {prev - a:.0f}s")
        if s.get("type") not in TYPES: m.append(f"unknown type '{s.get('type')}'")
        if s.get("type") not in SKIP_TYPES:
            secs = s.get("sections") or []
            if not secs: m.append("no sections")
            bad = [x for x in secs if x not in VALID_IDS and not str(x).startswith("new:")]
            if bad: m.append("unknown section id " + ", ".join(map(str, bad)) + " (will be shown as a new topic)")
        try:
            if float(s.get("confidence", 1)) < 0.5: m.append(f"low confidence {s.get('confidence')}")
        except Exception: pass
        if m: probs[i] = m
        prev = max(prev, b)
    return probs

def find_pauses(src):
    out = run([FFMPEG, "-hide_banner", "-nostats", "-i", src, "-af", "volumedetect", "-f", "null", "-"])
    m = re.search(r"mean_volume:\s*(-?[\d.]+)", out)
    th = (float(m.group(1)) if m else -25.0) - 9
    out = run([FFMPEG, "-hide_banner", "-nostats", "-i", src, "-af", f"silencedetect=noise={th:.1f}dB:d=0.3", "-f", "null", "-"])
    st = [float(x) for x in re.findall(r"silence_start:\s*([\d.]+)", out)]
    en = [float(x) for x in re.findall(r"silence_end:\s*([\d.]+)", out)]
    return list(zip(st, en))

def snap(a, b, ps):
    c = [p for p in ps if a - SNAP_WINDOW <= p[1] <= a + 1.5]
    if c: p = min(c, key=lambda p: abs(p[1] - a)); a = max(p[0], p[1] - PAD)
    c = [p for p in ps if b - 1.5 <= p[0] <= b + SNAP_WINDOW]
    if c: p = min(c, key=lambda p: abs(p[0] - b)); b = min(p[1], p[0] + PAD)
    return a, b

def main():
    ap = argparse.ArgumentParser(description="Cut lecture MP3s into clips from Gemini JSON and link them to index.html")
    ap.add_argument("lectures", nargs="*", type=int, help="only these lecture numbers")
    ap.add_argument("--check", action="store_true", help="only check the JSON files")
    ap.add_argument("--force", action="store_true", help="re-cut clips even if they exist")
    args = ap.parse_args()
    find_ffmpeg()
    jobs = find_lectures(set(args.lectures))

    audio = SITE_DIR / "audio"; clips_dir = audio / "clips"
    man_json = audio / "manifest.json"
    old = json.loads(man_json.read_text(encoding="utf-8")) if man_json.exists() else {"lectures": [], "clips": []}
    lectures = [l for l in old.get("lectures", []) if l["no"] not in jobs]
    clips = [c for c in old.get("clips", []) if c["lecture"] not in jobs]
    review, total_probs = [], 0

    for n, job in sorted(jobs.items()):
        src = job["mp3"]; dur = duration(src)
        info, segs = merge_segments(job["files"])
        probs = check(segs, dur); total_probs += len(probs)
        teach = [s for s in segs if s.get("type") not in SKIP_TYPES]
        print(f"\n=== Lecture {n}: {src.name} ({hms(dur)}): {len(segs)} segments, {len(teach)} to cut ===")
        for i, m in probs.items():
            s = segs[i]; print(f"  ! #{i+1} {hms(s['_a'])}-{hms(s['_b'])} {s.get('title_th','')[:40]}: " + "; ".join(m))
        if args.check: continue
        print("  finding pauses ...", flush=True)
        ps = find_pauses(src)
        ldir = clips_dir / f"L{n:02d}"; ldir.mkdir(parents=True, exist_ok=True)
        keep, k = set(), 0
        for i, s in enumerate(segs):
            if s.get("type") in SKIP_TYPES or s["_a"] < 0 or s["_b"] <= s["_a"]: continue
            a, b = max(0.0, s["_a"]), min(dur, s["_b"])
            if b - a < MIN_SECONDS: continue
            a, b = snap(a, b, ps)
            k += 1
            secs = [fix_id(x) for x in (s.get("sections") or [])] or ["new:misc"]
            cid = f"L{n:02d}_{k:03d}"
            name = f"{cid}_{slug(secs[0])}_{s.get('type','explain')}.mp3"
            out = ldir / name; keep.add(name)
            if args.force or not out.exists():
                L = b - a; f = min(FADE, L / 4)
                cmd = [FFMPEG, "-y", "-v", "error", "-ss", f"{a:.3f}", "-i", src, "-t", f"{L:.3f}",
                       "-af", f"afade=t=in:d={f:.2f},afade=t=out:st={max(0, L - f):.2f}:d={f:.2f}",
                       "-b:a", BITRATE, "-ar", "44100",
                       "-metadata", f"title={s.get('title_th','')}", "-metadata", f"artist={TEACHER['th']}",
                       "-metadata", f"album={COURSE} บทที่ {n}", "-metadata", f"track={k}"]
                if MONO: cmd += ["-ac", "1"]
                run(cmd + [out])
                print(f"  ✓ {name}  {hms(a)}-{hms(b)}  {s.get('title_th','')[:45]}")
            clips.append({"id": cid, "lecture": n, "order": k, "file": f"{AUDIO_BASE}audio/clips/L{n:02d}/{name}",
                          "start": round(a, 2), "end": round(b, 2), "dur": round(b - a, 1),
                          "type": s.get("type", "explain"), "sections": secs,
                          "title_th": s.get("title_th", ""), "title_en": s.get("title_en", ""),
                          "summary_th": s.get("summary_th", ""),
                          "examples": s.get("arabic_examples") or [], "mistakes_th": s.get("mistakes_th") or [],
                          "tips_th": s.get("tips_th") or [],
                          "confidence": s.get("confidence"), "approved": bool(s.get("approved", False))})
            review.append([n, cid, hms(a), hms(b), s.get("type"), " ".join(secs), s.get("title_th", ""),
                           s.get("confidence", ""), "; ".join(probs.get(i, [])), clips[-1]["file"]])
        for f in ldir.glob("*.mp3"):            # remove clips left over from an older JSON
            if f.name not in keep: f.unlink()
        lectures.append({"no": n, "source": src.name, "duration": round(dur, 1),
                         "title_th": info.get("lecture_title_th", ""), "summary_th": info.get("lecture_summary_th", "")})
        print(f"  {k} clips → {ldir}")

    if args.check:
        print("\nCheck finished." + (" Fix the problems above in the JSON, then run without --check." if total_probs else " No problems. Run again without --check to cut.")); return

    lectures.sort(key=lambda l: l["no"]); clips.sort(key=lambda c: (c["lecture"], c["order"]))
    man = {"version": 1, "generated": datetime.now().isoformat(timespec="seconds"), "course_title_th": COURSE,
           "teacher": TEACHER, "button": BUTTON, "lectures": lectures, "clips": clips}
    audio.mkdir(parents=True, exist_ok=True)
    man_json.write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    (audio / "manifest.js").write_text("/* made by cut_tajweed_audio.py. Edit the JSON in gemini_json/ and run the script again instead of editing this */\n"
                                       "window.TAJWEED_AUDIO = " + json.dumps(man, ensure_ascii=False) + ";\n", encoding="utf-8")
    with (audio / "review.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(["lecture", "clip", "start", "end", "type", "sections", "title_th", "confidence", "problems", "file"]); w.writerows(review)
    print(f"\nDONE: {len(clips)} clips from {len(lectures)} lecture(s).\n"
          f"Open index.html → menu 'บทเรียนเสียง' (Audio lessons) to listen.\nReview sheet (opens in Excel): {audio / 'review.csv'}")

if __name__ == "__main__":
    main()
