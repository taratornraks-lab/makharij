"""Make data/vocab-audio.json: where each vocabulary word starts and ends in Sheikh Yasser Al-Dosari's
recitation, so the app can play just that word.

Run from the web folder (the one with index.html), with internet:
    python tools/make_audio_timing.py            # timing only (standard library, a few minutes)
    python tools/make_audio_timing.py --trim     # also measure where the voice really stops (needs ffmpeg)

Where the data comes from
  Word timing: Hugging Face dataset quranlab/quran-audio, config "yasser-al-dosari" (CC-BY-4.0, forced
  alignment by QuranLab). It holds no audio; each row points to the ayah mp3 on everyayah.com.
  Audio: https://everyayah.com/data/Yasser_Ad-Dussary_128kbps/SSSAAA.mp3, streamed by the app.

Choosing the occurrence (why v2)
  A word cut from the end of an ayah or before a pause mark carries the reciter's long madd, breath and room
  echo, because the aligner gives that tail to the last sound. So for every word the script now looks at all
  its places in the Quran (data/ayah-lemma.json) and prefers, in this order:
    1. not at the end of an ayah and not before a pause mark (ۖ ۗ ۚ ۛ ...)
    2. the ayah's word count from the timing equals the word count of our text (timing lines up)
    3. the same spelling as the most heard form, with no joined particle (و ف ب ل ال)
    4. a length that fits the number of letters
  It keeps the best three, so the app can switch to the next one when you mark a clip as bad.
  Words that occur only before a pause keep the pause place; with --trim the script downloads only those
  ayahs, decodes them with ffmpeg and cuts the end where the voice energy has died away.

If Hugging Face answers 429 ("too many requests"), the script waits and goes on. Pages already downloaded are
kept in tools/_timing_cache, so running it again continues where it stopped. Delete that folder afterwards.
"""
import json, os, re, sys, time, math, struct, shutil, subprocess, urllib.request, urllib.parse, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.dirname(HERE)
OUT = os.path.join(WEB, "data", "vocab-audio.json")
API = "https://datasets-server.huggingface.co/rows"
DS, CFG = "quranlab/quran-audio", "yasser-al-dosari"
CACHE = os.path.join(HERE, "_timing_cache")
PAUSE_S = 1.5
PAUSE_MARKS = re.compile("[ۖ-ۜ]")
sys.path.insert(0, HERE)
from build_vocab import norm, OFF, COUNTS  # same letter normalisation and ayah offsets as the vocabulary


def get(offset, length=100, tries=10):
    f = os.path.join(CACHE, f"{offset}_{length}.json")
    if os.path.isfile(f):
        try:
            return json.load(open(f, encoding="utf-8"))
        except Exception:
            pass
    q = urllib.parse.urlencode({"dataset": DS, "config": CFG, "split": "train", "offset": offset, "length": length})
    for k in range(tries):
        try:
            time.sleep(PAUSE_S)
            with urllib.request.urlopen(API + "?" + q, timeout=60) as r:
                data = json.load(r)
            os.makedirs(CACHE, exist_ok=True)
            json.dump(data, open(f, "w", encoding="utf-8"))
            return data
        except urllib.error.HTTPError as e:
            wait = 30 * (k + 1)
            if e.code == 429:
                try:
                    wait = max(wait, int(e.headers.get("Retry-After") or 0))
                except ValueError:
                    pass
                print(f"  Hugging Face asks to slow down (429) at {offset}; waiting {wait} s ({k + 1}/{tries})")
            else:
                print(f"  retry {k + 1} at {offset}: {e}")
            time.sleep(wait)
        except Exception as e:
            print(f"  retry {k + 1} at {offset}: {e}")
            time.sleep(5 + 5 * k)
    raise SystemExit("Hugging Face did not answer. Run the same command again later: "
                     "pages already downloaded are kept in tools/_timing_cache and are not fetched twice.")


def all_rows():
    first = get(0, 1)
    total = first.get("num_rows_total") or 6236
    rows = {}
    for off in range(0, total, 100):
        for item in get(off)["rows"]:
            r = item["row"]
            key = r.get("verse_key") or f'{r["surah"]}:{r["ayah"]}'
            s, a = map(int, key.split(":"))
            seg = {}
            for g in r.get("segments") or []:
                if isinstance(g, dict):
                    seg[int(g["word_position"])] = (int(g["start_ms"]), int(g["end_ms"]))
                else:
                    seg[int(g[0]) + 1] = (int(g[-2]), int(g[-1]))
            rows[OFF[s - 1] + a - 1] = {"url": r.get("audio_url") or "", "seg": seg,
                                        "q": r.get("timing_quality") or "", "dur": int(r.get("duration_ms") or 0)}
        if off % 1000 == 0: print(f"  {off}/{total}")
    print()
    return rows


def letters(w):
    return len(norm(w))


def candidates(rank, top_form, occ, qt, rows):
    out = []
    for g, i in occ:
        T = qt[g].split("\n")[-1].split(" ")
        w = T[i]
        R = rows.get(g)
        if not R or (i + 1) not in R["seg"]:
            continue
        st, en = R["seg"][i + 1]
        dur = en - st
        n = letters(w)
        pause = i == len(T) - 1 or bool(PAUSE_MARKS.search(w))
        lined_up = max(R["seg"]) == len(T)
        exact = norm(w) == top_form
        fit = 80 * n + 150 <= dur + 250 and dur <= 160 * n + 900
        if dur < 90:
            continue
        score = (0 if pause else 100) + (30 if lined_up else 0) + (20 if exact else 0) + (10 if fit else 0) \
            - n + (5 if R["q"] == "strict" else 0)
        out.append((score, g, i, st, en, pause))
    out.sort(key=lambda x: -x[0])
    return out


def trim_end(url, st, en, ffmpeg):
    """decode the ayah and cut the end where the voice energy has died down (keeps a 40 ms tail)"""
    try:
        with urllib.request.urlopen(url, timeout=60) as r:
            mp3 = r.read()
        p = subprocess.run([ffmpeg, "-loglevel", "error", "-i", "pipe:0", "-ac", "1", "-ar", "8000", "-f", "s16le", "pipe:1"],
                           input=mp3, capture_output=True, timeout=60)
        pcm = p.stdout
    except Exception:
        return en
    sr = 8000
    samples = struct.unpack("<%dh" % (len(pcm) // 2), pcm[: len(pcm) // 2 * 2])
    win = 160                                                        # 20 ms
    rms = [math.sqrt(sum(x * x for x in samples[k:k + win]) / win) for k in range(0, len(samples) - win, win)]
    a, b = st // 20, min(len(rms), en // 20)
    if b - a < 5:
        return en
    peak = max(rms[a:b]) or 1
    last = a
    for k in range(a, b):
        if rms[k] > peak * 0.12:                                      # still clearly voiced
            last = k
    new_end = (last + 1) * 20 + 40
    return min(en, max(st + 150, new_end))


def main():
    trim = "--trim" in sys.argv
    ffmpeg = shutil.which("ffmpeg") if trim else None
    if trim and not ffmpeg:
        raise SystemExit("--trim needs ffmpeg. On Windows: winget install ffmpeg  (then open a new terminal)")
    vocab = json.load(open(os.path.join(WEB, "data", "vocab.json"), encoding="utf-8"))
    al = json.load(open(os.path.join(WEB, "data", "ayah-lemma.json"), encoding="utf-8"))
    qt = json.load(open(os.path.join(WEB, "data", "quran-uthmani.json"), encoding="utf-8"))
    c = vocab["cols"]
    rows = all_rows()
    url_pat = ""
    for g, R in rows.items():
        if R["url"]:
            s, a = g_sa(g)
            url_pat = R["url"].replace(f"{s:03d}{a:03d}", "SSSAAA"); break
    occ = {}
    for g, L in enumerate(al):
        for i, r in enumerate(L):
            if r > 0:
                occ.setdefault(r, []).append((g, i))
    P, stats = {}, {"mid": 0, "pause": 0, "none": 0, "trimmed": 0}
    todo_trim = []
    for row in vocab["w"]:
        rank = row[c.index("rank")]
        forms = row[c.index("forms")]
        top = norm(forms[0].split("×")[0]) if forms else ""
        g0 = OFF[row[c.index("s")] - 1] + row[c.index("a")] - 1
        places = [(g0, row[c.index("w")] - 1)] + [x for x in occ.get(rank, []) if x != (g0, row[c.index("w")] - 1)]
        cand = candidates(rank, top, places, qt, rows)[:3]
        if not cand:
            stats["none"] += 1; continue
        stats["pause" if cand[0][5] else "mid"] += 1
        P[rank] = [[*g_sa(g), i + 1, st, en] for _, g, i, st, en, pause in cand]
        if trim:
            for k, (_, g, i, st, en, pause) in enumerate(cand):
                if pause:
                    todo_trim.append((rank, k, g, st, en))
    if trim and todo_trim:
        print(f"measuring the real end of {len(todo_trim)} clips that stand before a pause …")
        for n, (rank, k, g, st, en) in enumerate(todo_trim, 1):
            s, a = g_sa(g)
            new = trim_end(url_pat.replace("SSSAAA", f"{s:03d}{a:03d}"), st, en, ffmpeg)
            if new < en:
                P[rank][k][4] = new; stats["trimmed"] += 1
            if n % 50 == 0: print(f"  {n}/{len(todo_trim)}")
        print()
    out = {"v": 2, "reciter": "Yasser Al-Dosari", "url": url_pat,
           "src": "word timing: quranlab/quran-audio (CC-BY-4.0, QuranLab forced alignment); audio: everyayah.com",
           "trimmed": bool(trim), "p": P}
    json.dump(out, open(OUT, "w", encoding="utf-8"), separators=(",", ":"))
    print(f"{len(P)} words with sound -> {OUT}")
    print(f"  {stats['mid']} cut from inside an ayah (clean), {stats['pause']} only found before a pause"
          f"{', ' + str(stats['trimmed']) + ' of those trimmed' if trim else ' (run with --trim to cut their tails)'}"
          f", {stats['none']} without timing")
    print("Done. You may delete the folder tools/_timing_cache (do not upload it).")


def g_sa(g):
    s = max(i for i in range(114) if OFF[i] <= g)
    return s + 1, g - OFF[s] + 1


if __name__ == "__main__":
    sys.exit(main())
