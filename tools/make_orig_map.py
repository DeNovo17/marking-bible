#!/usr/bin/env python3
"""Per-verse list of the Hebrew and Greek words (Strong's number + English gloss) from STEPBible's
TAHOT and TAGNT (Tyndale House, CC BY 4.0, https://github.com/STEPBible/STEPBible-Data).

  python3 tools/make_orig_map.py <folder "Translators Amalgamated OT+NT">

Writes web/data/orig/p<n>.json   {"<book>": [[ "H7225:beginn.first H1254:creat …" per verse ] per chapter]}
and    web/data/orig.json        each part's first and last book.
Verse numbers are STEPBible's English (KJV-style) ones. Greek words from every edition are kept (Textus Receptus
and critical texts alike), so a Bible translated from either finds its words. STEPBible's own prefix and suffix
codes (H9xxx: "and", "the", "his" …) are left out; they aren't Strong's numbers.
Used by the app to give Strong's numbers to a Bible imported without them."""
import glob, json, os, re, sys
from collections import OrderedDict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from add_strongs import stem, SMALL

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "web", "data")
BOOKS = ("Gen Exo Lev Num Deu Jos Jdg Rut 1Sa 2Sa 1Ki 2Ki 1Ch 2Ch Ezr Neh Est Job Psa Pro Ecc Sng Isa Jer Lam Ezk Dan Hos Jol Amo "
         "Oba Jon Mic Nam Hab Zep Hag Zec Mal Mat Mrk Luk Jhn Act Rom 1Co 2Co Gal Eph Php Col 1Th 2Th 1Ti 2Ti Tit Phm Heb Jas 1Pe 2Pe "
         "1Jn 2Jn 3Jn Jud Rev").split()
REF = re.compile(r"^([1-3]?[A-Z][a-z]{1,2})\.(\d+)\.(\d+)")


def num(s):
    m = re.match(r"([HG])0*(\d+)", s)
    return f"{m[1]}{m[2]}" if m and int(m[2]) < 9000 else None


def stems(text):
    text = re.sub(r"@\S*|<[^>]*>|\[[^\]]*\]|\([^)]*\)|\d+_|[»:;,/_=.]", " ", text)
    return {st for st in (stem(w) for w in text.split()) if st and st not in SMALL and not st.isdigit()}


def build(folder):
    verses = OrderedDict()   # (b, c, v) -> {number: set(gloss stems)}
    for path in sorted(glob.glob(os.path.join(folder, "TAHOT*.txt"))) + sorted(glob.glob(os.path.join(folder, "TAGNT*.txt"))):
        greek = "TAGNT" in os.path.basename(path)
        for line in open(path, encoding="utf-8"):
            m = REF.match(line)
            if not m or "#" not in line.split("\t")[0] or m[1] not in BOOKS:
                continue
            col = line.rstrip("\n").split("\t")
            key = (BOOKS.index(m[1]) + 1, int(m[2]), int(m[3]))
            words = verses.setdefault(key, {})
            if greek:   # Greek: one word a line. "G0025=V-AAI-3S", dictionary form "ἀγαπάω=to love"
                n = num(col[3].split("=")[0]) if len(col) > 4 else None
                if not n:
                    continue
                gl = col[2] + " " + (col[4].split("=", 1)[1] if "=" in col[4] else "") + " " + (col[9] if len(col) > 9 else "")
                words.setdefault(n, set()).update(stems(gl))
            else:       # Hebrew: a word with its prefixes and suffixes, "H9003/{H7225G}"; the main word is in {}
                if len(col) < 12:
                    continue
                parts, glosses = re.split(r"[/\\]", col[4]), re.split(r"[/\\]", col[3])
                for i, p in enumerate(parts):
                    n = num(p.strip("{} "))
                    if not n:
                        continue
                    gl = glosses[i] if len(parts) == len(glosses) else col[3]
                    mean = re.search(r"\{?" + re.escape(p.strip("{} ")) + r"=[^=]*=([^}/\\]*)", col[11])
                    words.setdefault(n, set()).update(stems(gl + " " + (mean[1] if mean else "")))
    books = json.load(open(os.path.join(OUT, "books.json")))
    by_book = {}
    for b, _, _, nch, _ in books:
        chs = []
        for c in range(1, nch + 1):
            nv = max((k[2] for k in verses if k[0] == b and k[1] == c), default=0)
            chs.append([" ".join(f"{n}:{'.'.join(sorted(g))}" for n, g in verses.get((b, c, v), {}).items()) for v in range(1, nv + 1)])
        by_book[b] = json.dumps(chs, ensure_ascii=False, separators=(",", ":"))
    d = os.path.join(OUT, "orig"); os.makedirs(d, exist_ok=True)
    for f in os.listdir(d): os.remove(os.path.join(d, f))
    parts, cur, sz = [], [], 0
    for b in sorted(by_book):
        if cur and sz + len(by_book[b]) > 2_500_000:
            parts.append(cur); cur, sz = [], 0
        cur.append(b); sz += len(by_book[b])
    parts.append(cur)
    total = 0
    for i, bs in enumerate(parts, 1):
        js = "{" + ",".join(f'"{b}":{by_book[b]}' for b in bs) + "}"
        total += len(js.encode()); open(os.path.join(d, f"p{i}.json"), "w").write(js)
    open(os.path.join(OUT, "orig.json"), "w").write(json.dumps([[bs[0], bs[-1]] for bs in parts]))
    print(len(verses), "verses,", len(parts), "parts", f"{total / 1e6:.1f} MB")


if __name__ == "__main__":
    build(sys.argv[1])
