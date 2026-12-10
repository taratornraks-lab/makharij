"""Build data/tajweed-q.json for the tajweed Big Test (#/tb).

Source: cpfair/quran-tajweed, output/tajweed.hafs.uthmani-pause-sajdah.json (CC-BY-4.0)
  https://github.com/cpfair/quran-tajweed  — tajweed rules marked by character position in the Tanzil Uthmani text.
Download that file next to this script as tajweed.hafs.json, then run from the web folder:
    python tools/build_tajweed.py

Their positions were made on an older copy of the Tanzil text that had no pause marks inside the count,
so every pause mark (ۖ ۗ ۘ ۙ ۚ ۛ ۜ ۞) before a position moves it one place in our data/quran-uthmani.json.
After that shift each marked span is checked (a ghunnah must hold ن or م, a qalqalah one of ق ط ب ج د, ...);
an ayah is kept only when every checkable span in it passes, so a wrongly placed mark cannot reach the test.
Rule names come from the app's own RULES list (taken from the teacher's book):
  ghunnah → gh_wajib · idghaam_ghunnah → idg_gh · idghaam_no_ghunnah → idg_bila · idghaam_shafawi → idg_mim
  idghaam_mutaqaribayn → idg_muq · ikhfa → ikh_haq · ikhfa_shafawi → ikh_shaf · iqlab → iqlab
  lam_shamsiyyah → idg_shams · madd_muttasil → md_mutt · madd_munfasil → md_munf
  madd_6 → md_lharf (opening letters) / md_lkm (next letter has shaddah) / md_lkk
  madd_246 → md_layn (و or ي with sukun after a fathah) / md_arid · qalqalah → sifa:qalqalah
  Left out: madd_2 (covers several kinds of 2-count madd the book names apart), hamzat_wasl, silent,
  idghaam_mutajanisayn (the book splits it into complete / incomplete, the data does not).
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); WEB = os.path.dirname(HERE)
SRC = os.path.join(HERE, "tajweed.hafs.json") if len(sys.argv) < 2 else sys.argv[1]
QT = json.load(open(os.path.join(WEB, "data", "quran-uthmani.json"), encoding="utf-8"))
TJ = json.load(open(SRC, encoding="utf-8"))
PAUSE = "ۖۗۘۙۚۛۜ۞"
TAN = "ًࣰٌࣱٍࣲٖۭٗٞۢ"
MADD = "اويىٰۦۥٓ"
CHECK = {"ghunnah": "نم", "qalqalah": "قطبجد", "lam_shamsiyyah": "ل",
         "idghaam_shafawi": "م", "ikhfa_shafawi": "م", "hamzat_wasl": "ٱ", "iqlab": "ن" + TAN,
         "ikhfa": "ن" + TAN, "idghaam_ghunnah": "ن" + TAN, "idghaam_no_ghunnah": "ن" + TAN,
         "madd_2": MADD, "madd_246": MADD, "madd_muttasil": MADD, "madd_munfasil": MADD, "madd_6": MADD,
         "silent": "اويى"}
SIMPLE = {"ghunnah": "gh_wajib", "idghaam_ghunnah": "idg_gh", "idghaam_no_ghunnah": "idg_bila", "idghaam_shafawi": "idg_mim",
          "idghaam_mutaqaribayn": "idg_muq", "ikhfa": "ikh_haq", "ikhfa_shafawi": "ikh_shaf", "iqlab": "iqlab",
          "lam_shamsiyyah": "idg_shams", "madd_muttasil": "md_mutt", "madd_munfasil": "md_munf", "qalqalah": "sifa:qalqalah"}
MUQ = {2, 3, 7, 10, 11, 12, 13, 14, 15, 19, 20, 26, 27, 28, 29, 30, 31, 32, 36, 38, 40, 41, 42, 43, 44, 45, 46, 50, 68}
LET = lambda c: "ء" <= c <= "ي" or c in "ٱ"


def shift(t, p):
    s = 0
    for _ in range(4):
        s = sum(t[:p + s].count(c) for c in PAUSE)
    return s


def next_letter(t, i):
    j = i
    while j < len(t) and not LET(t[j]):
        j += 1
    k = j + 1
    marks = ""
    while k < len(t) and not LET(t[k]) and t[k] != " ":
        marks += t[k]; k += 1
    return (t[j] if j < len(t) else ""), marks


def main():
    sa = []
    C = [7,286,200,176,120,165,206,75,129,109,123,111,43,52,99,128,111,110,98,135,112,78,118,64,77,227,93,88,69,60,34,30,73,54,45,83,182,88,75,85,54,53,89,59,37,35,38,29,18,45,60,49,62,55,78,96,29,22,24,13,14,11,11,18,12,12,30,52,52,44,28,28,20,56,40,31,50,40,46,42,29,19,36,25,22,17,19,26,30,20,15,21,11,8,8,19,5,8,8,11,11,8,3,9,5,4,7,3,6,3,5,4,5,6]
    for s, n in enumerate(C, 1):
        sa += [(s, a) for a in range(1, n + 1)]
    ids, out, kept, n_ann = [], [], 0, 0
    for i, x in enumerate(TJ):
        t = QT[i]
        if "\n" in t:                                   # basmala line in front: positions would not match
            out.append(0); continue
        rows, ok = [], True
        for a in x["annotations"]:
            r = a["rule"]; sh = shift(t, a["start"]); st, en = a["start"] + sh, a["end"] + sh
            sp = t[st:en]
            if r in CHECK and not any(c in sp for c in CHECK[r]):
                ok = False; break
            rid = SIMPLE.get(r)
            if r == "madd_6":
                s_, a_ = sa[i]
                first_word = " " not in t[:st]
                if a_ == 1 and s_ in MUQ and first_word:
                    rid = "md_lharf"
                else:
                    nl, marks = next_letter(t, en)
                    rid = "md_lkm" if "ّ" in marks else "md_lkk"
            elif r == "madd_246":
                ch = next((c for c in sp if LET(c)), "")
                before = t[max(0, st - 2):st]
                rid = "md_layn" if ch in "وي" and "َ" in before else "md_arid"
            if rid:
                rows += [st, en, rid]
        if not ok or not rows:
            out.append(0); continue
        kept += 1
        flat = []
        for k in range(0, len(rows), 3):
            rid = rows[k + 2]
            if rid not in ids:
                ids.append(rid)
            flat += [rows[k], rows[k + 1], ids.index(rid)]
            n_ann += 1
        out.append(flat)
    data = {"src": "cpfair/quran-tajweed (CC-BY-4.0), positions shifted for pause marks and checked", "rules": ids, "a": out}
    json.dump(data, open(os.path.join(WEB, "data", "tajweed-q.json"), "w", encoding="utf-8"), separators=(",", ":"))
    print(f"{kept} ayahs kept, {n_ann} marked places, rules: {ids}")


if __name__ == "__main__":
    main()
