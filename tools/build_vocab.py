"""Build data/vocab.json for the Quran vocabulary program (#/v).

Run from the web folder (the one with index.html):
    python tools/build_vocab.py

Inputs
  tools/quran_words_classified.csv  output of classify_quran_words.py (Quranic Arabic Corpus 0.4, GPL)
  tools/vocab_th.csv                Thai meanings. Put the teacher's name in "checked_by" once a row
                                    has been checked; the app then shows it as checked.
  data/quran-uthmani.json           6236 ayahs, used to find which word of the example ayah is the lemma

Output
  data/vocab.json                   compact table the app loads
  data/ayah-lemma.json              for each ayah, the vocabulary rank of each word (0 = not matched, -1 = mark)
Standard library only.
"""
import csv, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.dirname(HERE)
SRC = os.path.join(HERE, "quran_words_classified.csv")
TH = os.path.join(HERE, "vocab_th.csv")
QT = os.path.join(WEB, "data", "quran-uthmani.json")
OUT = os.path.join(WEB, "data", "vocab.json")

COUNTS = [7,286,200,176,120,165,206,75,129,109,123,111,43,52,99,128,111,110,98,135,112,78,118,64,77,227,93,88,69,60,34,30,73,54,45,83,182,88,75,85,54,53,89,59,37,35,38,29,18,45,60,49,62,55,78,96,29,22,24,13,14,11,11,18,12,12,30,52,52,44,28,28,20,56,40,31,50,40,46,42,29,19,36,25,22,17,19,26,30,20,15,21,11,8,8,19,5,8,8,11,11,8,3,9,5,4,7,3,6,3,5,4,5,6]
OFF = [0]
for c in COUNTS: OFF.append(OFF[-1] + c)
SA = [(s, a) for s, c in enumerate(COUNTS, 1) for a in range(1, c + 1)]
GROUPS = ["00 Sound skeleton", "01 Core", "02 Common", "03 Useful", "04 Extended", "05 Rare"]
POS = ["Noun", "Verb", "Adjective", "Function", "Proper noun"]


def norm(w):
    """letters only, so corpus spelling and Uthmani spelling compare equal"""
    w = re.sub("ىٰ(?=[ً-ٟۖ-ۭ]*[ء-ي])", "", w)                 # corpus writes some long a as alif maqsura + dagger alif
    w = re.sub("[ً-ٰٟۖ-ۭـࣰ-ࣿ]", "", w)
    w = re.sub("[ٱأإآ]", "ا", w)
    w = w.replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")
    return re.sub("[^ا-ي]", "", w)                   # bare hamza dropped: its seat is spelt differently


# ---------- which lemma each word of each ayah belongs to (for the Big Test) ----------
# The corpus gives only the 4 most heard forms of each lemma, so a word is matched by its letters,
# after taking off the joined particles wa/fa, then bi/li/ka/sa or al-. Words that still do not match get 0.
# When two lemmas are spelt with the same letters (min / man), the short vowels decide.
def vows(w):
    """the short vowels of a word in order (fatha a, damma u, kasra i). Left out: those on the last letter
    (the case ending, which changes with grammar) and those before a long vowel, which the corpus often
    does not write."""
    w = w.replace("\u0671", "\u0627")
    out, last = [], -1
    for i, ch in enumerate(w):
        if norm(ch):
            last += 1
        elif ch in "\u064E\u064F\u0650" and last >= 0:
            nxt = next((c for c in w[i + 1:] if norm(c) or c == "\u0670"), "")
            if nxt not in ("\u0627", "\u0648", "\u064A", "\u0649", "\u0670"):
                out.append((last, {"\u064E": "a", "\u064F": "u", "\u0650": "i"}[ch]))
    n = len(norm(w)) - 1
    return "".join(v for i, v in out if i < n)


def close(x, y):
    if x == y:
        return True
    if min(len(x), len(y)) < 2 or abs(len(x) - len(y)) != 1:
        return False
    a, b = (x, y) if len(x) < len(y) else (y, x)
    return any(b[:i] + b[i + 1:] == a for i in range(len(b)))


def ayah_lemmas(rows, qt):
    idx = {}
    for r in rows:
        for f in r["forms_heard"].split("\u060c"):
            part = f.split("\u00d7")
            form = part[0].strip()
            n = int(part[1]) if len(part) > 1 and part[1].strip().isdigit() else 1
            k = norm(form)
            if k:
                idx.setdefault(k, []).append((n, int(r["rank"]), vows(form)))
    for k in idx:
        idx[k].sort(reverse=True)
    PRE1, PRE2 = ["\u0648", "\u0641"], ["\u0628", "\u0644", "\u0643", "\u0633", "\u0627\u0644"]

    def strip(w, p):
        """take the particle p (letters) and its marks off the front of the vowelled word w"""
        out, n = "", 0
        for i, ch in enumerate(w):
            if n == len(p) and norm(ch):
                return w[i:]
            if norm(ch) or ch in "\u0671":
                n += 1
        return ""

    def look(w):
        if not norm(w):
            return -1
        tries = [(w, False)]
        for p in PRE1:
            if norm(w).startswith(p):
                tries.append((strip(w, p), True))
        for x, _ in list(tries):
            for p in PRE2:
                if norm(x).startswith(norm(p)):
                    tries.append((strip(x, norm(p)), True))
        for x, stripped in tries:       # first: letters and short vowels agree
            L = idx.get(norm(x))
            if L:
                v = vows(x)
                good = [rk for n, rk, fv in L if close(fv, v)]
                if good:
                    return good[0]
        L = idx.get(norm(w))            # then: spelt exactly like a known form, keep the most heard lemma
        return L[0][1] if L else 0

    return [[look(w) for w in qt[i].split("\n")[-1].split(" ")] for i in range(6236)]

def main():
    rows = list(csv.DictReader(open(SRC, encoding="utf-8-sig")))
    th = {r["rank"]: r for r in csv.DictReader(open(TH, encoding="utf-8-sig"))}
    qt = json.load(open(QT, encoding="utf-8"))
    # two ayahs in the file carry the basmala on a line before the ayah (95:1, 97:1): keep only the ayah
    words = [[norm(u) for u in qt[i].split("\n")[-1].split(" ") if norm(u)] for i in range(6236)]
    themes = sorted(set(r["theme"] for r in rows))
    out, miss = [], []
    for r in rows:
        forms = [f.split("×")[0].strip() for f in r["forms_heard"].split("،") if f.strip()]
        fn = [norm(f) for f in forms if norm(f)]
        s, a = map(int, r["example_ref"].split(":"))
        W = words[OFF[s - 1] + a - 1]
        pos = next(((s, a, i + 1) for i, u in enumerate(W) if u in fn), None)
        if not pos:                                   # example ayah uses a rarer form: take the first ayah with a common form
            for f in fn:
                g = next((g for g, W2 in enumerate(words) if f in W2), None)
                if g is not None:
                    pos = (SA[g][0], SA[g][1], words[g].index(f) + 1); break
        if not pos:
            miss.append(r["rank"]); continue
        t = th.get(r["rank"], {})
        out.append([int(r["rank"]), GROUPS.index(r["group"]), themes.index(r["theme"]), r["arabic"], r["transliteration"],
                    r["meaning"].strip(), (t.get("meaning_th") or "").strip(), (t.get("checked_by") or "").strip(),
                    1 if r["meaning_source"] == "curated" else 0, POS.index(r["pos_group"]), r["root_ar"],
                    int(r["frequency"]), float(r["cumulative_percent"]), pos[0], pos[1], pos[2],
                    int(r["meccan_percent"] or 0), [f.strip() for f in r["forms_heard"].split("،") if f.strip()]])
    data = {"v": 2,
            "src": "Quranic Arabic Corpus 0.4 (GPL) via classify_quran_words.py; Thai meanings translated from the English gloss",
            "cols": ["rank", "group", "theme", "ar", "tr", "en", "th", "checked_by", "curated", "pos", "root", "freq", "cum",
                     "s", "a", "w", "meccan", "forms"],
            "groups": GROUPS, "themes": themes, "pos": POS, "w": out}
    json.dump(data, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    al = ayah_lemmas(rows, qt)
    json.dump(al, open(os.path.join(WEB, "data", "ayah-lemma.json"), "w", encoding="utf-8"), separators=(",", ":"))
    n = sum(1 for a in al for x in a if x >= 0); h = sum(1 for a in al for x in a if x > 0)
    print(f"ayah-lemma.json: {h}/{n} words matched to a lemma ({h / n:.0%})")
    print(f"{len(out)} words -> {OUT}" + (f"  (no ayah found for ranks {miss})" if miss else ""))


if __name__ == "__main__":
    sys.exit(main())
