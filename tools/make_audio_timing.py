"""Make data/vocab-audio.json: where each vocabulary word starts and ends in Sheikh Yasser Al-Dosari's
recitation, so the app can play just that word.

Run once from the web folder (the one with index.html), with internet:
    python tools/make_audio_timing.py

Standard library only (no pip install). 63 small downloads, a few minutes. If it stops,
run it again: finished pages are kept in tools/_timing_cache and it continues where it stopped.

Where the data comes from
  Word timing: Hugging Face dataset quranlab/quran-audio, config "yasser-al-dosari" (CC-BY-4.0,
  forced alignment by QuranLab). It holds no audio; each row points to the ayah mp3 on everyayah.com.
  Audio: https://everyayah.com/data/Yasser_Ad-Dussary_128kbps/SSSAAA.mp3 (played straight from there,
  nothing is uploaded to GitHub).
"""
import json, os, sys, time, urllib.request, urllib.parse, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.dirname(HERE)
VOCAB = os.path.join(WEB, "data", "vocab.json")
OUT = os.path.join(WEB, "data", "vocab-audio.json")
API = "https://datasets-server.huggingface.co/rows"
DS, CFG = "quranlab/quran-audio", "yasser-al-dosari"


CACHE = os.path.join(HERE, "_timing_cache")      # pages already downloaded; a rerun continues from here
PAUSE = 1.5                                      # seconds between requests, so Hugging Face does not refuse (HTTP 429)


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
            time.sleep(PAUSE)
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


def main():
    vocab = json.load(open(VOCAB, encoding="utf-8"))
    c = vocab["cols"]; S, A, W = c.index("s"), c.index("a"), c.index("w")
    need = {}
    for row in vocab["w"]:
        need.setdefault(f'{row[S]}:{row[A]}', set()).add(row[W])
    first = get(0, 1)
    total = first.get("num_rows_total") or 6236
    print(f"{total} ayahs in {DS}/{CFG}; {len(need)} needed")
    times, url, miss, done = {}, "", [], 0
    for off in range(0, total, 100):
        for item in get(off)["rows"]:
            r = item["row"]
            key = r.get("verse_key") or f'{r["surah"]}:{r["ayah"]}'
            u = r.get("audio_url") or ""
            if not url and u:
                s, a = key.split(":")
                url = u.replace(f"{int(s):03d}{int(a):03d}", "SSSAAA")
            if key not in need:
                continue
            seg = {}
            for g in r.get("segments") or []:
                if isinstance(g, dict):
                    seg[int(g["word_position"])] = (int(g["start_ms"]), int(g["end_ms"]))
                else:                                   # [word_start, word_end, start_ms, end_ms], 0-based
                    seg[int(g[0]) + 1] = (int(g[-2]), int(g[-1]))
            for w in need[key]:
                if w in seg:
                    times[f"{key}:{w}"] = list(seg[w])
                else:
                    miss.append(f"{key}:{w}")
        done = min(total, off + 100)
        print(f"  {done}/{total}", end="\r")
    out = {"reciter": "Yasser Al-Dosari", "url": url,
           "src": "word timing: quranlab/quran-audio (CC-BY-4.0, QuranLab forced alignment); audio: everyayah.com",
           "t": times}
    json.dump(out, open(OUT, "w", encoding="utf-8"), separators=(",", ":"))
    print(f"\n{len(times)} word timings -> {OUT}")
    print("Done. You may delete the folder tools/_timing_cache (do not upload it).")
    if miss:
        print(f"{len(miss)} words had no timing (they will show text instead of sound): {', '.join(miss[:20])}")


if __name__ == "__main__":
    sys.exit(main())
