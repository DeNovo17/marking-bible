#!/usr/bin/env python3
"""Where the Testaments quote each other, from the BSB's footnotes (public domain), for the cross-reference tool:

  python3 tools/make_quotes.py

  web/data/quotes.json  {"<vkey>": [[kind, first vkey, last vkey], ...]}
    kind  q  this NT verse quotes the passage          Q  this OT verse is quoted in the passage
          e  this NT verse echoes the passage ("See …") E  this OT verse is echoed in the passage
Each link is stored at both ends."""
import json, os, re, sqlite3
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
db = sqlite3.connect(os.path.join(ROOT, "database", "bible.sqlite"))
books = db.execute("SELECT id, name, short_name FROM books").fetchall()
names = {}
for bid, name, short in books:
    for n in (name, short, name.replace("Psalms", "Psalm"), name.replace("Song of Solomon", "Song of Songs")): names[n.lower()] = bid
REF = re.compile(r"((?:[1-3] )?[A-Z][a-z]+(?: of [A-Z][a-z]+)?) (\d+):(\d+)(?:[–-](\d+)(?::(\d+))?)?")


def refs(text):
    out, book = [], None
    for m in re.finditer(r"((?:[1-3] )?[A-Z][a-z]+(?: of [A-Z][a-z]+)? )?(\d+):(\d+)(?:[–-](\d+)(?::(\d+))?)?", text):
        if m[1]:
            b = names.get(m[1].strip().lower())
            if not b: book = None; continue
            book = b
        if not book: continue
        c, v = int(m[2]), int(m[3])
        if m[5]: c2, v2 = int(m[4]), int(m[5])
        elif m[4]: c2, v2 = c, int(m[4])
        else: c2, v2 = c, v
        out.append((book * 1000000 + c * 1000 + v, book * 1000000 + c2 * 1000 + v2))
    return out


links = {}
def add(vk, kind, a, z):
    lst = links.setdefault(str(vk), [])
    if [kind, a, z] not in lst: lst.append([kind, a, z])

tid = db.execute("SELECT id FROM translations WHERE abbrev='BSB'").fetchone()[0]
for vk, text in db.execute("SELECT vkey, text FROM notes WHERE translation_id=?", (tid,)):
    nt = vk >= 40000000
    m = re.search(r"[Cc]ited in (.*)", text)
    if not nt and m:
        for a, z in refs(m[1]):
            if a >= 40000000:
                add(vk, "Q", a, z)
                for x in range(a, z + 1) if z - a < 200 and a // 1000 == z // 1000 else [a]: add(x, "q", vk, vk)
        continue
    if nt:
        quote = bool(re.match(r"(?:[1-3] )?[A-Z][a-z]+(?: of [A-Z][a-z]+)? \d+:\d+", text)) or bool(re.search(r";\s*(?:[1-3] )?[A-Z][a-z]+ \d+:\d+", text))
        echo = text.startswith("See ")
        if not (quote or echo): continue
        k = "q" if quote and not echo else "e"
        for a, z in refs(text):
            if a >= 40000000: continue
            add(vk, k, a, z)
            for x in range(a, z + 1) if a // 1000 == z // 1000 and z - a < 200 else [a]: add(x, k.upper(), vk, vk)
# tidy: a verse contained in a range of the same kind goes; an echo of what is also quoted goes
for key, v in links.items():
    keep = []
    for e in v:
        if any(o is not e and o[0] == e[0] and o[1] <= e[1] and e[2] <= o[2] and (o[1], o[2]) != (e[1], e[2]) for o in v): continue
        if e[0] in "eE" and any(o[0] == e[0].translate(str.maketrans("eE", "qQ")) and o[1] <= e[2] and e[1] <= o[2] for o in v): continue
        if e not in keep: keep.append(e)
    links[key] = sorted(keep, key=lambda e: ("qQeE".index(e[0]), e[1]))
js = json.dumps(links, separators=(",", ":"))
open(os.path.join(ROOT, "web", "data", "quotes.json"), "w").write(js)
import collections
print(len(links), "verses,", collections.Counter(e[0] for v in links.values() for e in v), len(js) // 1000, "KB")
