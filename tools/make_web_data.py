#!/usr/bin/env python3
"""Turn database/bible.sqlite into the JSON files the web app loads.

  data/books.json      [[id, name, short, chapters, testament], ...]
  data/kjv/<id>.json   {"c": [[verse, ...] per chapter]}
     verse = {"v": n, "t": text, "p": 1?, "s": superscription?,
              "g": [[start, end, "H1234"], ...],      Strong's runs (verse text)
              "sg": [...],                            Strong's runs (superscription)
              "f": [[start, end, "a"|"j"|"d"], ...],  added / jesus / divine
              "n": [[after_word, note], ...]}
  data/strongs.json    {"H1": [lang, lemma, translit, pron, pos, derivation, definition, kjv_usage, outline, note]}
"""
import json, os, sqlite3, sys
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
db = sqlite3.connect(os.path.join(root, "database", "bible.sqlite"))
out = os.path.join(root, "web", "data")
dump = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))
K = {"added": "a", "jesus": "j", "divine": "d"}

books = db.execute("SELECT id, name, short_name, chapters, testament FROM books ORDER BY id").fetchall()
open(os.path.join(out, "books.json"), "w").write(dump([list(b) for b in books]))

trs = db.execute("SELECT id, abbrev, name, year, license, has_strongs FROM translations ORDER BY id").fetchall()
reg = []
for tid, ab, tname, year, lic, hs in trs:
  d = ab.lower(); os.makedirs(os.path.join(out, d), exist_ok=True); size = 0
  for bid, name, _, nch, _ in books:
    tags, fmt, notes = {}, {}, {}
    for vk, seg, s, e, num in db.execute("SELECT vkey, seg, start_word, end_word, strongs FROM word_tags WHERE translation_id=? AND vkey/1000000=? ORDER BY vkey, seg, start_word", (tid, bid)):
        tags.setdefault((vk, seg), []).append([s, e, num])
    for vk, s, e, k in db.execute("SELECT vkey, start_word, end_word, kind FROM formatting WHERE translation_id=? AND seg=0 AND vkey/1000000=? ORDER BY vkey, start_word", (tid, bid)):
        fmt.setdefault(vk, []).append([s, e, K[k]])
    for vk, a, t in db.execute("SELECT vkey, after_word, text FROM notes WHERE translation_id=? AND vkey/1000000=? ORDER BY vkey, after_word", (tid, bid)):
        notes.setdefault(vk, []).append([a, t])
    chapters = [[] for _ in range(nch)]
    for vk, c, v, t, sup, para in db.execute("SELECT vkey, chapter, verse, text, superscription, paragraph FROM verses WHERE translation_id=? AND book=? ORDER BY vkey", (tid, bid)):
        o = {"v": v, "t": t}
        if para: o["p"] = 1
        if sup: o["s"] = sup
        if (vk, 0) in tags: o["g"] = tags[(vk, 0)]
        if (vk, 1) in tags: o["sg"] = tags[(vk, 1)]
        if vk in fmt: o["f"] = fmt[vk]
        if vk in notes: o["n"] = notes[vk]
        chapters[c - 1].append(o)
    js = dump({"c": chapters}); size += len(js.encode())
    open(os.path.join(out, d, f"{bid}.json"), "w").write(js)
  reg.append({"id": d, "abbr": ab, "name": tname, "year": year, "license": lic, "strongs": bool(hs), "size": size})
# the Apocrypha (tools/make_apocrypha.py) is a version of its own, listed last
if os.path.exists(os.path.join(out, "apocbooks.json")):
  reg.append({"id": "apoc", "abbr": "APOC", "name": "Apocrypha (KJV 1611)", "year": "1611", "license": "Public domain (Crown rights apply in the UK only)", "strongs": False, "apoc": True,
              "size": sum(os.path.getsize(os.path.join(out, "apoc", f)) for f in os.listdir(os.path.join(out, "apoc")))})
open(os.path.join(out, "versions.json"), "w").write(dump(reg))

st = {r[0]: list(r[1:]) for r in db.execute("SELECT id, language, lemma, transliteration, pronunciation, part_of_speech, derivation, definition, kjv_usage, outline, note FROM strongs")}
open(os.path.join(out, "strongs.json"), "w").write(dump(st))
print("ok")
