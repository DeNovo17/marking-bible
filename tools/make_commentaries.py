#!/usr/bin/env python3
"""Build the app's built-in commentaries from CrossWire SWORD modules (all public domain).

  python3 tools/make_commentaries.py <folder with the unzipped modules MHC, MHCC, JFB, TSK>

Writes web/data/cmt/<id>/p<n>.json   {"<book>": [[c1, v1, c2, v2, html], ...], ...}  (verse 0 = chapter introduction;
                                     books are packed in order, about 2.5 MB a file; the registry lists each part's books)
and web/data/commentaries.json        [{id, name, short, about, year, size}, ...]
Scripture references become <span class="xr" data-ref="<verse key>">…</span>, which the app turns into links.
"""
import html as H, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sword_read

ROOT = sword_read.ROOT
OUT = os.path.join(ROOT, "web", "data")
MODS = [  # id, folder, data path, zCom4?, name, short, year, about
    ("mhcc", "MHCC", "modules/comments/zcom/mhcc", False, "Matthew Henry's Concise Commentary", "Henry (Concise)", "1706–21",
     "An abridgment of Matthew Henry's commentary: a short devotional reading on each passage."),
    ("mhc", "MHC", "modules/comments/zcom4/mhc", True, "Matthew Henry's Complete Commentary", "Henry (Complete)", "1706–21",
     "Matthew Henry's full exposition of the whole Bible, passage by passage."),
    ("jfb", "JFB", "modules/comments/zcom/jfb", True, "Jamieson, Fausset & Brown", "JFB", "1871",
     "Commentary Critical and Explanatory on the Whole Bible, by Robert Jamieson, A. R. Fausset and David Brown: compact notes verse by verse."),
    ("tsk", "TSK", "modules/comments/zcom/tsk", False, "Treasury of Scripture Knowledge", "TSK", "about 1880",
     "About 500,000 cross references and parallel passages, by Canne, Browne, Blayney, Scott and others. Tap a reference to go to it."),
]
OSIS = ("Gen Exod Lev Num Deut Josh Judg Ruth 1Sam 2Sam 1Kgs 2Kgs 1Chr 2Chr Ezra Neh Esth Job Ps Prov Eccl Song Isa Jer Lam Ezek Dan "
        "Hos Joel Amos Obad Jonah Mic Nah Hab Zeph Hag Zech Mal Matt Mark Luke John Acts Rom 1Cor 2Cor Gal Eph Phil Col 1Thess 2Thess "
        "1Tim 2Tim Titus Phlm Heb Jas 1Pet 2Pet 1John 2John 3John Jude Rev").split()
TSK = ("Ge Ex Le Nu De Jos Jud Ru 1Sa 2Sa 1Ki 2Ki 1Ch 2Ch Ezr Ne Es Job Ps Pr Ec So Isa Jer La Eze Da Ho Joe Am Ob Jon Mic Na Hab "
       "Zep Hag Zec Mal Mt Mr Lu Joh Ac Ro 1Co 2Co Ga Eph Php Col 1Th 2Th 1Ti 2Ti Tit Phm Heb Jas 1Pe 2Pe 1Jo 2Jo 3Jo Jude Re").split()
vk = lambda b, c, v: b * 1000000 + c * 1000 + v


def osis_vk(ref):
    m = re.match(r"([1-3]?[A-Za-z]+)\.(\d+)(?:\.(\d+))?", ref or "")
    if not m or m[1] not in OSIS:
        return None
    return vk(OSIS.index(m[1]) + 1, int(m[2]), int(m[3] or 0))


def xr(key, text):
    return f'<span class="xr" data-ref="{key}">{text}</span>' if key else text


def tsk_refs(s, b, c):
    """'Lu 2:14; Ro 5:8,10; 1:14,18; 15' (book and chapter carry over) → linked HTML."""
    out = []
    for part in s.split(";"):
        p = part.strip()
        if not p:
            continue
        m = re.match(r"([1-3]?[A-Z][a-z]+)\s+(.*)", p)
        if m and m[1] in TSK:
            b = TSK.index(m[1]) + 1; rest = m[2]; label = m[1] + " "
        else:
            rest = p; label = ""
        pieces = []
        for i, item in enumerate(rest.split(",")):
            item = item.strip()
            mm = re.match(r"(?:(\d+):)?(\d+)(?:-(\d+))?", item)
            if not mm:
                pieces.append(H.escape(item)); continue
            if mm[1]:
                c = int(mm[1])
            pieces.append(xr(vk(b, c, int(mm[2])), H.escape((label if i == 0 else "") + item)))
        out.append(", ".join(pieces))
    return "; ".join(out)


def osis_html(raw):
    s = raw
    s = re.sub(r'<div[^>]*type="x-p"[^>]*/>', "\n\n", s)
    s = re.sub(r"<(chapter|milestone|div)\b[^>]*/>", " ", s)
    s = re.sub(r"<title[^>]*>(.*?)</title>", lambda m: f"\n\n<h5>{m[1].strip()}</h5>\n\n", s, flags=re.S)
    s = re.sub(r'<reference[^>]*osisRef="([^"]*)"[^>]*>(.*?)</reference>', lambda m: xr(osis_vk(m[1].split("-")[0]), m[2]), s, flags=re.S)
    s = re.sub(r'<hi type="bold">(.*?)</hi>', r"<b>\1</b>", s, flags=re.S)
    s = re.sub(r'<hi type="italic">(.*?)</hi>', r"<i>\1</i>", s, flags=re.S)
    s = re.sub(r'<hi type="super">(.*?)</hi>', r"<sup>\1</sup>", s, flags=re.S)
    s = re.sub(r'<hi type="small-caps">(.*?)</hi>', lambda m: m[1].upper() if m[1].islower() else m[1], s, flags=re.S)
    s = re.sub(r"<hi[^>]*>(.*?)</hi>", r"\1", s, flags=re.S)
    s = re.sub(r"<note[^>]*>(.*?)</note>", r" <small>(\1)</small>", s, flags=re.S)
    s = re.sub(r"<lb\s*/>|<br\s*/?>", "<br>", s)
    s = re.sub(r"<l\b[^>]*>(.*?)</l>", r"\1<br>", s, flags=re.S)
    s = re.sub(r"<table[^>]*>", "\n\n<table>", s); s = s.replace("</table>", "</table>\n\n")
    s = re.sub(r"<row[^>]*>", "<tr>", s); s = s.replace("</row>", "</tr>")
    s = re.sub(r"<cell[^>]*>", "<td>", s); s = s.replace("</cell>", "</td>")
    s = re.sub(r"</?(?!(?:b|i|sup|small|br|h5|span|table|tr|td)\b)[a-zA-Z][^>]*>", "", s)   # any other tag: keep its words
    paras = []
    for p in re.split(r"\n\s*\n", s):
        p = re.sub(r"\s+", " ", p).strip()
        p = re.sub(r"^(<br>\s*)+|(\s*<br>)+$", "", p)
        if not p:
            continue
        paras.append(p if p.startswith(("<h5>", "<table>")) else f"<p>{p}</p>")
    return "".join(paras)


def tsk_html(raw, b, c):
    parts = [x.strip() for x in re.split(r"<br\s*/?>", raw) if x.strip()]
    out, head = [], None
    for x in parts:
        refs = re.findall(r"<scripRef[^>]*>(.*?)</scripRef>", x, re.S)
        if refs:
            r = "; ".join(tsk_refs(H.unescape(y), b, c) for y in refs)
            out.append(f"<p>{f'<b>{H.escape(head)}</b> ' if head else ''}{r}</p>"); head = None
        else:
            if head:
                out.append(f"<p><b>{H.escape(head)}</b></p>")
            head = H.unescape(re.sub(r"<[^>]+>", "", x)).strip()
    if head:
        out.append(f"<p>{H.escape(head)}</p>")
    return "".join(out)


def build(src):
    counts = sword_read.kjv_counts()
    reg = []
    for mid, folder, path, four, name, short, year, about in MODS:
        books = {}
        for b, c, v, raw in sword_read.entries(os.path.join(src, folder, path), four):
            if raw is None or c == 0:
                continue
            body = tsk_html(raw, b, c) if mid == "tsk" else osis_html(raw)
            if not re.sub(r"<[^>]+>|\s", "", body):
                continue
            books.setdefault(b, []).append([c, v, c, v, body])
        size = 0; js_by_book = {}
        os.makedirs(os.path.join(OUT, "cmt", mid), exist_ok=True)
        for f in os.listdir(os.path.join(OUT, "cmt", mid)):
            os.remove(os.path.join(OUT, "cmt", mid, f))
        for b, es in sorted(books.items()):
            es.sort(key=lambda e: (e[0], e[1]))
            for i, e in enumerate(es):   # an entry runs to the verse before the next one in its chapter
                if e[1] == 0:
                    continue
                nxt = next((x[1] for x in es[i + 1:] if x[0] == e[0] and x[1] > e[1]), None)
                e[3] = (nxt - 1) if nxt else counts[b][e[0] - 1]
                if mid == "tsk":
                    e[3] = e[1]
            js_by_book[b] = json.dumps(es, ensure_ascii=False, separators=(",", ":"))
        # Books are packed in order into parts of about 2.5 MB (a part holds whole books): p1.json = {"1": [...], "2": [...]}
        parts, curp, cursz = [], [], 0
        for b in sorted(js_by_book):
            if curp and cursz + len(js_by_book[b].encode()) > 2_500_000:
                parts.append(curp); curp, cursz = [], 0
            curp.append(b); cursz += len(js_by_book[b].encode())
        if curp: parts.append(curp)
        for i, bs in enumerate(parts, 1):
            js = "{" + ",".join(f'"{b}":{js_by_book[b]}' for b in bs) + "}"
            size += len(js.encode())
            open(os.path.join(OUT, "cmt", mid, f"p{i}.json"), "w").write(js)
        reg.append({"id": mid, "name": name, "short": short, "year": year, "about": about, "license": "Public domain", "size": size,
                    "parts": [[bs[0], bs[-1]] for bs in parts]})
        print(mid, len(books), "books", f"{size / 1e6:.1f} MB")
    open(os.path.join(OUT, "commentaries.json"), "w").write(json.dumps(reg, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    build(sys.argv[1])
