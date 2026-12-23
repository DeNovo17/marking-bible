#!/usr/bin/env python3
"""Read a SWORD zCom / zCom4 commentary module (CrossWire format, KJV versification).

  entries(moddir, datapath, four) yields (book 1-66, chapter, verse, raw_markup) for every entry,
  with chapter 0 / verse 0 for book and chapter introductions.
Index layout per testament: [module header, testament header, then per book: book header,
per chapter: chapter header + one slot per verse]. Ranges are stored once and the other
verses of the range point at the same text.
"""
import os, sqlite3, struct, zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def kjv_counts():
    db = sqlite3.connect(os.path.join(ROOT, "database", "bible.sqlite"))
    counts = {}
    for b, c, n in db.execute("SELECT book, chapter, MAX(verse) FROM verses WHERE translation_id=1 GROUP BY book, chapter"):
        counts.setdefault(b, {})[c] = n
    return {b: [counts[b][c] for c in sorted(counts[b])] for b in counts}


def slots(books, counts):
    """[(book, chapter, verse) for each index slot] for one testament."""
    out = [None, None]
    for b in books:
        out.append((b, 0, 0))
        for c, n in enumerate(counts[b], 1):
            out.append((b, c, 0))
            out += [(b, c, v) for v in range(1, n + 1)]
    return out


def entries(path, four):
    counts = kjv_counts()
    for test, books in (("ot", range(1, 40)), ("nt", range(40, 67))):
        bzs, bzv, bzz = (os.path.join(path, f"{test}.{x}") for x in ("bzs", "bzv", "bzz"))
        if not os.path.exists(bzv):
            continue
        blocks = open(bzs, "rb").read(); idx = open(bzv, "rb").read(); data = open(bzz, "rb").read()
        bi = [struct.unpack_from("<III", blocks, i) for i in range(0, len(blocks), 12)]
        cache = {}
        def block(n):
            if n not in cache:
                off, size, _ = bi[n]; cache.clear(); cache[n] = zlib.decompress(data[off:off + size])
            return cache[n]
        w = 12 if four else 10
        sl = slots(books, counts)
        last = None
        for i in range(min(len(sl), len(idx) // w)):
            if sl[i] is None:
                continue
            bn, off, size = struct.unpack_from("<III" if four else "<IIH", idx, i * w)
            if size == 0:
                continue
            key = (bn, off, size)
            b, c, v = sl[i]
            if key == last:      # same text as the slot before: part of a range
                yield (b, c, v, None)
                continue
            last = key
            raw = block(bn)[off:off + size].decode("utf-8", "replace")
            yield (b, c, v, raw)
