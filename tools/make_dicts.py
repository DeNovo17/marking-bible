#!/usr/bin/env python3
"""Build the app's downloadable dictionaries and topical indexes from CrossWire SWORD modules (all public domain).

  python3 tools/make_dicts.py <folder holding one unzipped module per sub-folder, named by id>

Each sub-folder holds a module as CrossWire ships it (mods.d/<id>.conf + modules/lexdict/...).
Reads RawLD, RawLD4 and zLD modules in TEI or ThML markup and writes
  web/data/dict/<id>.json   {"name", "about", "t": [[topic, html], ...]}   topics in alphabetical order
  web/data/dicts.json       [{id, name, short, year, about, license, size, n}, ...]
Scripture references, marked up or written plainly ("John 3:16", "1 Cor. 13:4"), become
<span class="xr" data-ref="<verse key>">…</span>, which the app turns into links and indexes by verse.
"""
import html as H, json, os, re, struct, sys, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_commentaries import osis_vk, xr, OUT
from make_more_commentaries import thml_html, tidy, link_plain, conf_of, book_of, ok, PREFIX
from make_commentaries import vk

# id, name, short, year, about
MODS = [
    ("easton", "Easton's Bible Dictionary", "Easton", "1897",
     "M. G. Easton's illustrated dictionary: about 4,000 articles on the people, places, customs and teaching of the Bible."),
    ("smith", "Smith's Bible Dictionary", "Smith", "1863",
     "William Smith's dictionary of the Bible: its antiquities, biography, geography and natural history."),
    ("isbe", "International Standard Bible Encyclopedia", "ISBE", "1915",
     "James Orr's encyclopedia: about 9,000 full articles by conservative scholars of the day, the largest of these works."),
    ("nave", "Nave's Topical Bible", "Nave", "1896",
     "Orville J. Nave's topical index: more than 20,000 topics and subtopics with the verses on each, gathered from the whole Bible."),
    ("torrey", "Torrey's New Topical Textbook", "Torrey", "1897",
     "R. A. Torrey's topical textbook: about 600 topics, each laid out with the verses that teach it."),
    ("tcr", "Thompson Chain Topics", "Thompson Chain", "1908",
     "The topics of Frank Charles Thompson's chain reference system, with the verses of each chain."),
    ("amtract", "American Tract Society Bible Dictionary", "ATS", "1859",
     "A compact dictionary of the Bible's people, places and words, from the American Tract Society."),
    ("hitchcock", "Hitchcock's Bible Names", "Hitchcock", "1869",
     "Roswell D. Hitchcock's meanings of about 2,500 proper names in the Bible."),
    ("cbc", "Condensed Biblical Cyclopedia", "Cyclopedia", "1884",
     "A. A. Hodge and others' short Bible cyclopedia: a summary of the Bible's history, book by book."),
]


# ------------------------------------------------------------------ reading LD modules
def ld_entries(folder, conf):
    enc = "utf-8" if conf.get("Encoding", "").upper().replace("-", "") == "UTF8" else "cp1252"
    """[(key, raw text)] in the module's order."""
    base = os.path.join(folder, conf["DataPath"].lstrip("./"))
    drv = conf["ModDrv"]
    idx = open(base + ".idx", "rb").read(); dat = open(base + ".dat", "rb").read()
    rec = 8 if drv in ("RawLD4", "zLD") else 6
    out = []
    if drv == "zLD":
        zdx = open(base + ".zdx", "rb").read(); zdt = open(base + ".zdt", "rb").read()
        blocks = {}
        def block(n):
            if n not in blocks:
                o, s = struct.unpack_from("<II", zdx, n * 8)
                b = zlib.decompress(zdt[o:o + s])
                cnt = struct.unpack_from("<I", b, 0)[0]
                blocks.clear(); blocks[n] = (b, [struct.unpack_from("<II", b, 4 + i * 8) for i in range(cnt)])
            return blocks[n]
    for i in range(0, len(idx) - rec + 1, rec):
        o, s = struct.unpack_from("<II" if rec == 8 else "<IH", idx, i)
        e = dat[o:o + s]
        nl = e.find(b"\n")
        if nl < 0:
            continue
        key = e[:nl].rstrip(b"\r").decode(enc, "replace").strip()
        body = e[nl + 1:]
        if drv == "zLD":
            bn, en = struct.unpack_from("<II", body, 0)
            b, tab = block(bn)
            eo, es = tab[en]
            body = b[eo:eo + es]
        text = body.rstrip(b"\0").decode(enc, "replace")
        if text.startswith("@LINK"):   # an entry pointing at another
            continue
        out.append((key, text))
    return out


# ------------------------------------------------------------------ markup → the app's HTML
def split_refs(text, seed=None):
    """'Mt 11:22; 1Jo 3:23', 'Ge 12:8; 13:3,4' (book and chapter carry over) → one link for each reference.
    seed: the scripRef's passage, which names the book when the text leaves it out ('13:3,4')."""
    t = H.unescape(text); b = c = None; out = []
    sm = re.match(r"\s*(" + PREFIX + r"[A-Za-z][A-Za-z.]*?)\.?\s+(\d+)", H.unescape(seed or ""))
    if sm and book_of(sm[1]):
        b = book_of(sm[1])
    for part in re.split(r"(\s*;\s*)", t):
        if re.fullmatch(r"\s*;\s*", part):
            out.append("; "); continue
        m = re.match(r"\s*(" + PREFIX + r"[A-Za-z][A-Za-z.]*?)\.?\s+(?=\d)(.*)", part)
        if m and book_of(m[1]):
            b, rest, label, c = book_of(m[1]), m[2], part[:len(part) - len(m[2])].strip() + " ", None
        else:
            rest, label = part, ""
        pieces = []
        for i, item in enumerate(rest.split(",")):
            raw = item.strip(); mm = re.match(r"(?:(\d+)\s*:\s*)?(\d+)", raw)
            lab = H.escape((label if i == 0 else "") + raw)
            if not mm or not b:
                pieces.append(lab); continue
            if mm[1]:
                c = int(mm[1]); v = int(mm[2])
            elif c is None:   # a whole chapter
                c, v = int(mm[2]), 1
            else:
                v = int(mm[2])
            bb = 7 if b == 65 and c > 1 else b   # "Jud" is Judges in these works when a chapter past 1 follows
            pieces.append(xr(vk(bb, c, v) if ok(bb, c, v) else None, lab))
        out.append(",".join(pieces))
    return "".join(out)


def thml_dict(raw):
    keep = []
    def hold(m):
        if not re.search(r"[;,]", m[2]):
            return m[0]
        keep.append(split_refs(m[2], (re.search(r'passage="([^"]*)"', m[1]) or [None, None])[1]))
        return f"\x00{len(keep) - 1}\x00"
    raw = re.sub(r"<scripRef([^>]*)>(.*?)</scripRef>", hold, raw, flags=re.S | re.I)
    h = thml_html(raw, None, None)
    return re.sub(r"\x00(\d+)\x00", lambda m: keep[int(m[1])], h)


def tei_html(raw):
    s = raw
    s = re.sub(r'<ref[^>]*osisRef="([^"]*)"[^>]*>(.*?)</ref>', lambda m: xr(osis_vk(m[1].split("-")[0].split(" ")[0]), m[2]), s, flags=re.S)
    s = re.sub(r'<ref[^>]*target="[^"]*"[^>]*>(.*?)</ref>', r"<i>\1</i>", s, flags=re.S)   # a pointer to another article
    s = re.sub(r'<hi rend="bold">(.*?)</hi>', r"<b>\1</b>", s, flags=re.S)
    s = re.sub(r'<hi rend="(?:italic|ital)">(.*?)</hi>', r"<i>\1</i>", s, flags=re.S)
    s = re.sub(r'<hi rend="sup(?:er)?">(.*?)</hi>', r"<sup>\1</sup>", s, flags=re.S)
    s = re.sub(r"<hi[^>]*>(.*?)</hi>", r"\1", s, flags=re.S)
    s = re.sub(r"<orth[^>]*>(.*?)</orth>", r"<b>\1</b>", s, flags=re.S)
    s = re.sub(r"<(?:p|div|list|sense|item|def)\b[^>]*/?>|</(?:p|div|list|sense|item|def)>", "\n\n", s)
    s = re.sub(r"<lb\s*/?>|<br\s*/?>", "<br>", s)
    s = re.sub(r"<title[^>]*>(.*?)</title>", lambda m: f"\n\n<h5>{m[1].strip()}</h5>\n\n", s, flags=re.S)
    s = re.sub(r"<note[^>]*>(.*?)</note>", r" <small>(\1)</small>", s, flags=re.S)
    return link_plain(tidy(s))


def judges(h):
    """Plain 'Jud 6:11' (Judges in these works; Jude has one chapter) → a link."""
    out, depth = [], 0
    for part in re.split(r"(<[^>]+>)", h):
        if part.startswith("<"):
            depth += part.startswith('<span class="xr"'); depth -= part == "</span>" and depth > 0
            out.append(part); continue
        out.append(part if depth else re.sub(r"\bJud\.?\s+(\d{1,2}):(\d{1,3})(?:[-–]\d{1,3})?",
            lambda m: xr(vk(7 if int(m[1]) > 1 else 65, int(m[1]), int(m[2])) if ok(7 if int(m[1]) > 1 else 65, int(m[1]), int(m[2])) else None, m[0]), part))
    return "".join(out)


def outline(h):
    """Torrey's and Thompson's outlines: '- Heading<br>refs<br><br>. Sub-point<br>refs' → headings and indented points."""
    if not re.search(r"(?:^<p>|<br>)\s*[-.] ", h):
        return h
    out = []
    for para in re.findall(r"<p>(.*?)</p>", h, re.S) or [h]:
        para = re.sub(r"<br>\s*([-.]) ", r"<br><br>\1 ", para)
        for chunk in re.split(r"(?:<br>\s*){2,}", para):
            chunk = chunk.strip()
            if not chunk: continue
            m = re.match(r"([-.])\s+(.*?)(?:<br>(.*))?$", chunk, re.S)
            if not m:
                out.append(f"<p>{chunk}</p>"); continue
            head, refs = m[2].strip(), (m[3] or "").strip()
            if head.isupper(): head = head[:1] + head[1:].lower()
            if m[1] == "-":
                out.append(f"<p><b>{head}</b>{'<br>' + refs if refs else ''}</p>")
            else:
                out.append(f'<p style="margin-left:1.2em">{head}{"<br>" + refs if refs else ""}</p>')
    return "".join(out)


def topic_name(k):
    k = re.sub(r"\s+", " ", H.unescape(k)).strip()
    return k[:1].upper() + k[1:].lower() if k.isupper() and len(k) > 1 else k


def build(src):
    os.makedirs(os.path.join(OUT, "dict"), exist_ok=True)
    reg_path = os.path.join(OUT, "dicts.json")
    reg = {d["id"]: d for d in (json.load(open(reg_path)) if os.path.exists(reg_path) else [])}
    for mid, name, short, year, about in MODS:
        folder = os.path.join(src, mid)
        if not os.path.isdir(folder):
            print("skip", mid); continue
        conf = conf_of(folder)
        tei = conf.get("SourceType", "").upper() == "TEI"
        rows = []
        for key, raw in ld_entries(folder, conf):
            h = outline(judges(tei_html(raw) if tei else thml_dict(raw)))
            if not re.sub(r"<[^>]+>|\s", "", h):
                continue
            t = topic_name(key)
            # the article usually starts with its own title again: leave that out
            h = re.sub(r"^<h5>\s*" + re.escape(H.escape(t, False)) + r"\s*</h5>", "", h, flags=re.I)
            h = re.sub(r"^<p>\s*(?:<b>)?\s*" + re.escape(H.escape(t, False)) + r"\s*(?:</b>)?\s*[.,:]?\s*(?:<br>)*\s*</p>", "", h, flags=re.I)
            rows.append([t, h])
        rows.sort(key=lambda r: r[0].casefold())
        data = {"name": name, "about": about, "t": rows}
        js = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        open(os.path.join(OUT, "dict", mid + ".json"), "w").write(js)
        reg[mid] = {"id": mid, "name": name, "short": short, "year": year, "about": about, "license": "Public domain",
                    "size": len(js.encode()), "n": len(rows)}
        refs = js.count('class=\\"xr\\"')
        print(f"{mid}: {len(rows)} topics, {refs} references, {len(js) / 1e6:.1f} MB")
    order = [m[0] for m in MODS]
    out = sorted(reg.values(), key=lambda d: order.index(d["id"]) if d["id"] in order else 99)
    json.dump(out, open(reg_path, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    build(sys.argv[1])
