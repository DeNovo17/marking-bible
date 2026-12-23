#!/usr/bin/env python3
"""The Apocrypha of the King James Version (1611), from eBible.org's "King James Version + Apocrypha" USFM
(public domain), as a standalone version for the app:

  python3 tools/make_apocrypha.py <folder with the unzipped eng-kjv USFM>

  web/data/apoc/<67-80>.json   {"c": [[{v, t, p?, f?, n?, h?}, ...], ...]}  like the other versions' books;
                               f: [first word, last word, "a" italic | "d" LORD], n: [[after word, margin note]],
                               h: [[kind, text]] shown above the verse: s heading, ms division, pr an unnumbered paragraph
  web/data/apocbooks.json      [[id, name, short, chapters, "AP", first chapter]]
The Rest of Esther keeps the KJV's numbering, 10:4 to 16:24, so its chapters 1 to 9 are empty."""
import difflib, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = sys.argv[1]
# KJV 1611 order
BOOKS = [("1ES", "1 Esdras", "1 Esd"), ("2ES", "2 Esdras", "2 Esd"), ("TOB", "Tobit", "Tob"), ("JDT", "Judith", "Jdt"),
         ("ESG", "Rest of Esther", "Rest Esth"), ("WIS", "Wisdom of Solomon", "Wisd"), ("SIR", "Ecclesiasticus", "Ecclus"),
         ("BAR", "Baruch", "Bar"), ("S3Y", "Song of the Three Children", "Song Three"), ("SUS", "Susanna", "Sus"),
         ("BEL", "Bel and the Dragon", "Bel"), ("MAN", "Prayer of Manasses", "Pr Man"), ("1MA", "1 Maccabees", "1 Macc"),
         ("2MA", "2 Maccabees", "2 Macc")]


def clean(s):
    s = re.sub(r"\\\+?w ([^|\\]*)\|[^\\]*\\\+?w\*", r"\1", s)          # \w word|strong="…"\w*
    return s


def verse(raw):
    """Text with \\add and \\nd spans and \\f notes → (words, f, n)."""
    raw = clean(raw)
    notes, out, f = [], [], []
    # pull out footnotes first, remembering the word they follow
    parts = re.split(r"(\\f .*?\\f\*|\\add\*?|\\nd\*?|\\\+nd\*?)", raw)
    words, style, starts = [], None, {}
    for p in parts:
        if not p: continue
        if p.startswith("\\f "):
            ft = re.search(r"\\ft (.*?)(?=\\f\*|$)", p, re.S)
            text = re.sub(r"\\[a-z+]+\*?", "", ft[1] if ft else "").strip()
            text = re.sub(r"^[^:]{1,40}…?:\s*", lambda m: m[0] if len(m[0]) > 40 else m[0], text)
            if text: notes.append([max(0, len(words) - 1), text])
            continue
        if p in ("\\add", "\\nd", "\\+nd"): style = "a" if p == "\\add" else "d"; starts[style] = len(words); continue
        if p in ("\\add*", "\\nd*", "\\+nd*"):
            k = "a" if p == "\\add*" else "d"
            if k in starts and len(words) > starts[k]: f.append([starts[k], len(words) - 1, k])
            starts.pop(k, None); style = None; continue
        p = re.sub(r"\\[a-z0-9+]+\*?", " ", p)
        ws = p.split()
        if ws and words and not p[:1].isspace() and out is not None and re.match(r"^[^\w‘“(]", ws[0]):
            words[-1] += ws.pop(0)                                       # punctuation that closes a styled span
        elif ws and words and not p[:1].isspace() and parts and words[-1] and not raw.endswith(p):
            pass
        words += ws
    return words, f, notes


books_meta, total = [], 0
os.makedirs(os.path.join(ROOT, "web", "data", "apoc"), exist_ok=True)
for i, (code, name, short) in enumerate(BOOKS):
    b = 67 + i
    path = next(os.path.join(SRC, x) for x in os.listdir(SRC) if re.match(rf"\d\d-{code}", x))
    chapters, ch, heads, cur = {}, 0, [], None
    for line in open(path, encoding="utf-8-sig"):
        line = line.rstrip()
        m = re.match(r"\\c (\d+)", line)
        if m: ch = int(m[1]); chapters.setdefault(ch, []); continue
        m = re.match(r"\\(s1|ms1|is1) (.*)", line)
        if m: heads.append(["s" if m[1] == "s1" else "ms", m[2].strip()]); continue
        m = re.match(r"\\v (\d+) ?(.*)", line)
        if m and ch:
            cur = {"v": int(m[1]), "raw": m[2]}
            if heads: cur["h"] = heads; heads = []
            chapters[ch].append(cur); continue
        m = re.match(r"\\p (\S.*)", line)
        if m and ch: heads.append(["pr", m[1].strip()]); continue      # an unnumbered paragraph, like the prologue of Ecclesiasticus
        if cur is not None and line and not line.startswith(("\\p", "\\id", "\\h", "\\toc", "\\mt", "\\ide")): cur["raw"] += " " + line
    first, last = min(chapters), max(chapters)
    out = []
    for c in range(1, last + 1):
        vs = []
        for x in chapters.get(c, []):
            words, f, n = verse(x["raw"])
            vo = {"v": x["v"], "t": " ".join(words), "p": 1}
            if f: vo["f"] = f
            if n: vo["n"] = n
            same = lambda h: h[0] == "s" and difflib.SequenceMatcher(None, h[1].lower(), vo["t"].lower()[:len(h[1]) + 5]).ratio() > .9
            hs = [h for h in x.get("h", []) if not same(h)]
            if hs: vo["h"] = hs
            vs.append(vo); total += 1
        out.append(vs)
    json.dump({"c": out}, open(os.path.join(ROOT, "web", "data", "apoc", f"{b}.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    books_meta.append([b, name, short, last, "AP", first])
json.dump(books_meta, open(os.path.join(ROOT, "web", "data", "apocbooks.json"), "w"), separators=(",", ":"))
vp = os.path.join(ROOT, "web", "data", "versions.json"); vers = [v for v in json.load(open(vp)) if v["id"] != "apoc"]
vers.append({"id": "apoc", "abbr": "APOC", "name": "Apocrypha (KJV 1611)", "year": "1611", "license": "Public domain (Crown rights apply in the UK only)", "strongs": False, "apoc": True,
             "size": sum(os.path.getsize(os.path.join(ROOT, "web", "data", "apoc", f)) for f in os.listdir(os.path.join(ROOT, "web", "data", "apoc")))})
json.dump(vers, open(vp, "w"), separators=(",", ":"))
print(len(books_meta), "books,", total, "verses")
