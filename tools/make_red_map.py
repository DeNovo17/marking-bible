#!/usr/bin/env python3
"""Words of Jesus, verse by verse, from the KJV and WEB red letters (both public domain). The app uses it to
give red letters to a Bible someone imports without them, together with that Bible's own quotation marks.

  python3 tools/make_red_map.py   → web/data/jmap.json  {"<verse key>": [whole, "red stems", "other stems"]}
whole = 1 when the whole verse is words of Jesus. Stems leave out small words."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from add_strongs import stem, SMALL

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "web", "data")


def verse_parts(o):
    w = o["t"].split(" ")
    red = set()
    for s, e, k in o.get("f", []):
        if k == "j":
            red.update(range(s, min(e, len(w) - 1) + 1))
    return w, red


def build():
    out = {}
    for b in range(40, 67):
        src = {v: json.load(open(os.path.join(DATA, v, f"{b}.json")))["c"] for v in ("web", "kjv")}
        for ci, ch in enumerate(src["kjv"]):
            webch = {o["v"]: o for o in src["web"][ci]} if ci < len(src["web"]) else {}
            for o in ch:
                vk = b * 1000000 + (ci + 1) * 1000 + o["v"]
                parts = [verse_parts(x) for x in (webch.get(o["v"]), o) if x]
                if not any(red for _, red in parts):
                    continue
                w, red = next(p for p in parts if p[1])
                whole = int(len(red) >= len(w))
                rs, os_ = set(), set()
                for ww, rr in parts:
                    for i, x in enumerate(ww):
                        st = stem(x)
                        if st and st not in SMALL:
                            (rs if i in rr else os_).add(st)
                out[str(vk)] = [whole, " ".join(sorted(rs)), "" if whole else " ".join(sorted(os_ - rs))]
    js = json.dumps(out, separators=(",", ":"))
    open(os.path.join(DATA, "jmap.json"), "w").write(js)
    print(len(out), "verses", f"{len(js) / 1e3:.0f} KB", sum(v[0] for v in out.values()), "whole")


if __name__ == "__main__":
    build()
