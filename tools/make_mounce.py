#!/usr/bin/env python3
"""Mounce Concise Greek-English Dictionary of the New Testament, keyed by Strong's number, for the word popover:

  python3 tools/make_mounce.py <folder with dictionary.json>     (https://github.com/jcuenod/dictionary, from billmounce/dictionary)

  web/data/mounce.json  {"G26": [[lemma, transliteration, times in the NT, definition], ...]}

Mounce Concise Greek-English Dictionary, Copyright 1993 All Rights Reserved, www.teknia.com/greek-dictionary.
Released by William D. Mounce for redistribution with attribution in non-commercial projects; the notice above
must be shown wherever the dictionary is used."""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
d = json.load(open(os.path.join(sys.argv[1], "dictionary.json"), encoding="utf-8"))
out = {}
for e in sorted(d.values(), key=lambda e: e.get("gk") or 0):
    item = [e.get("lemma", ""), e.get("transliteration", ""), e.get("frequencyCount") or 0, " ".join((e.get("definition") or "").split())]
    for n in e.get("strongs") or []:
        if isinstance(n, int) and 0 < n < 6000: out.setdefault(f"G{n}", []).append(item)
js = json.dumps(out, ensure_ascii=False, separators=(",", ":"))
open(os.path.join(ROOT, "web", "data", "mounce.json"), "w").write(js)
print(len(out), "Strong's numbers,", len(d), "entries,", f"{len(js) / 1e6:.1f} MB")
