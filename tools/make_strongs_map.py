#!/usr/bin/env python3
"""Per-verse map of English word stems to Strong's numbers, from the tagged public-domain versions
(KJV, ASV, WEB, BSB). The app uses it to give Strong's numbers to a Bible someone imports without them:
a word whose stem a tagged version uses in the same verse takes that version's number.

  python3 tools/make_strongs_map.py   → web/data/smap/p<n>.json  {"<book>": [[ "stem H123 stem G45 …" per verse ] per chapter]}
                                          web/data/smap.json, each part's first and last book, and web/data/slex.json, the numbers each word usually goes with
Small words (the, and, he, my …) are left out: in the sources they often carry a neighbour's number."""
import json, os, re, sqlite3, sys
from collections import Counter, defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from add_strongs import stem, SMALL

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "web", "data")
WEIGHT = {1: 2, 2: 1, 3: 1, 4: 1}   # KJV, WEB, BSB, ASV; the KJV breaks ties


def build():
    db = sqlite3.connect(os.path.join(ROOT, "database", "bible.sqlite"))
    votes = defaultdict(lambda: defaultdict(Counter)); lex = defaultdict(Counter)
    for tid, w8 in WEIGHT.items():
        text = {vk: t.split(" ") for vk, t in db.execute("select vkey, text from verses where translation_id=?", (tid,))}
        for vk, s, e, n in db.execute("select vkey, start_word, end_word, strongs from word_tags where translation_id=?", (tid,)):
            w = text.get(vk)
            if not w:
                continue
            for i in range(s, min(e, len(w) - 1) + 1):
                st = stem(w[i])
                if st and st not in SMALL and not st.isdigit():
                    votes[vk][st][n] += w8; lex[st][n] += 1
    books = json.load(open(os.path.join(OUT, "books.json")))
    by_book = {}
    for b, _, _, nch, _ in books:
        counts = [r[0] for r in db.execute("select max(vkey % 1000) from verses where translation_id=1 and vkey / 1000000 = ? group by (vkey / 1000) % 1000 order by (vkey / 1000) % 1000", (b,))]
        chs = []
        for c in range(1, nch + 1):
            row = []
            for v in range(1, (counts[c - 1] if c <= len(counts) else 0) + 1):
                m = votes.get(b * 1000000 + c * 1000 + v, {})
                row.append(" ".join(f"{st} {cnt.most_common(1)[0][0]}" for st, cnt in sorted(m.items())))
            chs.append(row)
        by_book[b] = json.dumps(chs, separators=(",", ":"))
    d = os.path.join(OUT, "smap"); os.makedirs(d, exist_ok=True)
    for f in os.listdir(d): os.remove(os.path.join(d, f))
    parts, cur, sz = [], [], 0
    for b in sorted(by_book):
        if cur and sz + len(by_book[b]) > 2_000_000:
            parts.append(cur); cur, sz = [], 0
        cur.append(b); sz += len(by_book[b])
    parts.append(cur)
    total = 0
    for i, bs in enumerate(parts, 1):
        js = "{" + ",".join(f'"{b}":{by_book[b]}' for b in bs) + "}"
        total += len(js); open(os.path.join(d, f"p{i}.json"), "w").write(js)
    open(os.path.join(OUT, "smap.json"), "w").write(json.dumps([[bs[0], bs[-1]] for bs in parts]))
    # Which numbers each word usually goes with, anywhere in the Bible (share of its tags, kept at 15% or more).
    # A word with no number in a verse can take one that the tagged versions found in that verse, if the word usually goes with it.
    lx = {}
    for st, c in lex.items():
        tot = sum(c.values())
        keep = [(n, k / tot) for n, k in c.most_common() if k >= 3 and k / tot >= 0.15]
        if keep: lx[st] = " ".join(f"{n} {sh:.2f}" for n, sh in keep)
    js = json.dumps(lx, separators=(",", ":")); open(os.path.join(OUT, "slex.json"), "w").write(js)
    print(len(parts), "parts", f"{total / 1e6:.1f} MB;", len(lx), "words in slex.json", f"{len(js) / 1e3:.0f} KB")


if __name__ == "__main__":
    build()
