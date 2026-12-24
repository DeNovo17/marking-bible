#!/usr/bin/env python3
"""Build more downloadable commentaries from CrossWire SWORD modules (all public domain).

  python3 tools/make_more_commentaries.py <folder holding one unzipped module per sub-folder, named by id>

Each sub-folder holds a module as CrossWire ships it (mods.d/<id>.conf + modules/comments/...).
Reads zCom, zCom4 and RawCom modules in OSIS, ThML or GBF markup, writes web/data/cmt/<id>/p<n>.json like
make_commentaries.py, and adds (or replaces) their entries in web/data/commentaries.json, keeping the others.
Scripture references, marked up or written plainly ("John 3:16", "1 Cor. 13:4", "ver. 5"), become links.
"""
import html as H, json, os, re, struct, sys, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sword_read
from make_commentaries import osis_html, osis_vk, xr, vk, OUT

# id, name, short, year, about
MODS = [
    ("barnes", "Barnes' Notes on the New Testament", "Barnes", "1832–51",
     "Albert Barnes' Notes, Explanatory and Practical: clear verse-by-verse notes on the whole New Testament, written for Sunday-school teachers and families."),
    ("tfg", "The Fourfold Gospel and Acts (McGarvey & Pendleton)", "McGarvey", "1914",
     "J. W. McGarvey and Philip Y. Pendleton's harmony of the four Gospels with commentary, and McGarvey's commentary on Acts."),
    ("pnt", "The People's New Testament (B. W. Johnson)", "Johnson", "1891",
     "Barton W. Johnson's notes on the whole New Testament, written for ordinary readers."),
    ("clarke", "Adam Clarke's Commentary", "Clarke", "1810–26",
     "Adam Clarke's commentary and critical notes on the whole Bible: history, languages and customs, verse by verse."),
    ("kd", "Keil & Delitzsch on the Old Testament", "Keil & Delitzsch", "1857–78",
     "Carl Friedrich Keil and Franz Delitzsch's detailed commentary on the Old Testament, with close attention to the Hebrew."),
    ("tdavid", "Spurgeon's Treasury of David", "Treasury of David", "1869–85",
     "C. H. Spurgeon's exposition of the Psalms, psalm by psalm and verse by verse."),
    ("wesley", "John Wesley's Notes on the Bible", "Wesley", "1754–65",
     "John Wesley's short explanatory notes on the whole Bible."),
    ("scofield", "Scofield Reference Notes (1917)", "Scofield", "1917",
     "C. I. Scofield's study notes from the 1917 Scofield Reference Bible."),
    ("geneva", "Geneva Bible Notes (1599)", "Geneva notes", "1599",
     "The marginal notes of the 1599 Geneva Bible, the study Bible of the Reformers and the Pilgrims."),
    ("family", "Family Bible Notes", "Family notes", "1830s",
     "Short notes on the whole Bible from the American Tract Society's Family Bible."),
    ("burkitt", "Burkitt's Expository Notes", "Burkitt", "1700",
     "William Burkitt's practical notes on the New Testament."),
    ("calvincommentaries", "Calvin's Commentaries", "Calvin", "1540–65",
     "John Calvin's collected commentaries on most books of the Bible."),
    ("abbott", "Abbott's Illustrated New Testament", "Abbott", "1878",
     "Lyman Abbott's notes on the New Testament, for families and Bible classes."),
    ("lightfoot", "John Lightfoot's Commentary", "Lightfoot", "1658–74",
     "Hebrew and Talmudical exercitations on the Gospels and other books, by John Lightfoot."),
    ("luther", "Luther's Commentary on Selected Passages", "Luther", "1500s",
     "Martin Luther's commentary on selected passages."),
    ("catena", "Catena Aurea (Thomas Aquinas)", "Catena Aurea", "1263",
     "Thomas Aquinas's chain of comments from the early church fathers on each verse of the Gospels."),
    ("dtn", "Darby Translation Notes", "Darby notes", "1890",
     "J. N. Darby's notes to his translation of the Bible."),
]

# ------------------------------------------------------------------ book names in plain references
BOOKS = [
    ("Genesis", "Gen Ge Gn"), ("Exodus", "Exod Exo Ex"), ("Leviticus", "Lev Le Lv"), ("Numbers", "Num Nu Nm Nb"), ("Deuteronomy", "Deut Deu De Dt"),
    ("Joshua", "Josh Jos Jsh"), ("Judges", "Judg Jdg Jg Jud"), ("Ruth", "Rut Ru Rth"), ("1 Samuel", "1Sam 1Sa 1S"), ("2 Samuel", "2Sam 2Sa 2S"),
    ("1 Kings", "1Kgs 1Ki 1Kin 1K"), ("2 Kings", "2Kgs 2Ki 2Kin 2K"), ("1 Chronicles", "1Chr 1Ch 1Chron"), ("2 Chronicles", "2Chr 2Ch 2Chron"),
    ("Ezra", "Ezr"), ("Nehemiah", "Neh Ne"), ("Esther", "Esth Est Es"), ("Job", "Jb"), ("Psalms", "Psalm Pss Psa Ps"), ("Proverbs", "Prov Pro Pr Prv"),
    ("Ecclesiastes", "Eccl Ecc Ec Eccles Qoh"), ("Song of Solomon", "Song Sng So Cant Canticles SOS"), ("Isaiah", "Isa Is"), ("Jeremiah", "Jer Je Jr"),
    ("Lamentations", "Lam La"), ("Ezekiel", "Ezek Eze Ezk"), ("Daniel", "Dan Da Dn"), ("Hosea", "Hos Ho"), ("Joel", "Joe Jl"), ("Amos", "Amo Am"),
    ("Obadiah", "Obad Oba Ob"), ("Jonah", "Jon Jnh"), ("Micah", "Mic Mi"), ("Nahum", "Nah Na"), ("Habakkuk", "Hab Hb"), ("Zephaniah", "Zeph Zep Zp"),
    ("Haggai", "Hag Hg"), ("Zechariah", "Zech Zec Zc"), ("Malachi", "Mal Ml"), ("Matthew", "Matt Mat Mt"), ("Mark", "Mar Mk Mr"), ("Luke", "Luk Lk Lu"),
    ("John", "Joh Jn Jhn"), ("Acts", "Act Ac"), ("Romans", "Rom Ro Rm"), ("1 Corinthians", "1Cor 1Co"), ("2 Corinthians", "2Cor 2Co"),
    ("Galatians", "Gal Ga"), ("Ephesians", "Eph Ephes"), ("Philippians", "Phil Php Phi"), ("Colossians", "Col"), ("1 Thessalonians", "1Thess 1Th 1Thes"),
    ("2 Thessalonians", "2Thess 2Th 2Thes"), ("1 Timothy", "1Tim 1Ti"), ("2 Timothy", "2Tim 2Ti"), ("Titus", "Tit"), ("Philemon", "Phlm Philem Phm"),
    ("Hebrews", "Heb He"), ("James", "Jas Jam Jm"), ("1 Peter", "1Pet 1Pe 1Pt"), ("2 Peter", "2Pet 2Pe 2Pt"), ("1 John", "1John 1Jn 1Jo 1Joh"),
    ("2 John", "2John 2Jn 2Jo 2Joh"), ("3 John", "3John 3Jn 3Jo 3Joh"), ("Jude", "Jud Jde"), ("Revelation", "Rev Re Rv Apoc Revelations"),
]
NAME = {}
for i, (full, ab) in enumerate(BOOKS, 1):
    for n in [full] + ab.split():
        NAME[re.sub(r"\s+", "", n).lower()] = i
        m = re.match(r"([123])(\D.*)", re.sub(r"\s+", "", n))
        if m:   # "1 Cor", "I Cor", "First Corinthians"
            NAME[(["i", "ii", "iii"][int(m[1]) - 1] + m[2]).lower()] = i
            NAME[(["first", "second", "third"][int(m[1]) - 1] + m[2]).lower()] = i
# Words that look like book abbreviations but are ordinary English: only accept them as books when a chapter:verse follows.
AMBIG = {"is", "am", "he", "job", "mark", "acts", "song", "so", "act", "ex", "mar", "jud", "re", "ho", "la", "na", "da", "ob", "joe", "pr", "es", "le", "ge", "de", "ru", "ne", "mi", "lu", "ro", "ga", "col", "tit", "hag", "lam", "jon", "dan", "jer", "hab", "jas", "jam", "nah", "mal", "rom", "gal", "phil", "eph", "num", "gen", "lev", "deut", "josh", "ruth", "ezra", "amos", "joel", "jonah", "jude", "luke", "john", "titus", "james", "hebrews"}
COUNTS = sword_read.kjv_counts()
num = r"(\d{1,3})"
PREFIX = r"(?:(?:[123]|I{1,3}|First|Second|Third)\s*)?"
REF_RE = re.compile(r"\b(" + PREFIX + r"[A-Z][a-z]{1,15})\.?\s+" + num + r"\s*[:.]\s*" + num + r"(?:\s*[-–]\s*(\d{1,3}))?\b")
CH_RE = re.compile(r"\b(" + PREFIX + r"[A-Z][a-z]{1,15})\.?\s+" + num + r"\b(?![:.]\d)")


def book_of(name):
    return NAME.get(re.sub(r"[\s.]+", "", name).lower())


def ok(b, c, v=1):
    return b in COUNTS and 1 <= c <= len(COUNTS[b]) and 1 <= v <= COUNTS[b][c - 1]


def link_plain(html):
    """Link plain "Book c:v" references in text (outside tags and outside existing links)."""
    out, depth = [], 0
    for part in re.split(r"(<[^>]+>)", html):
        if part.startswith("<"):
            if re.match(r'<span class="xr"', part): depth += 1
            elif part == "</span>" and depth: depth -= 1
            out.append(part); continue
        if depth or not part.strip():
            out.append(part); continue
        def rep(m):
            b = book_of(m[1])
            if not b: return m[0]
            c, v = int(m[2]), int(m[3])
            if not ok(b, c, v): return m[0]
            return xr(vk(b, c, v), m[0])
        out.append(REF_RE.sub(rep, part))
    return "".join(out)


def passage_vk(text, b0=None, c0=None):
    """A scripRef passage such as "Joh 3:16", "John 3:16-18; Ro 5:8", "3:16" → verse key of its first verse."""
    t = H.unescape(text or "").strip().split(";")[0].split(",")[0]
    m = re.match(r"\s*(" + PREFIX + r"[A-Za-z][A-Za-z.]*)\.?\s*(\d+)(?:\s*[:.]\s*(\d+))?", t)
    if m and book_of(m[1]):
        b = book_of(m[1]); c = int(m[2]); v = int(m[3] or 1)
        return vk(b, c, v) if ok(b, c, v) else (vk(b, c, 1) if ok(b, c) else None)
    m = re.match(r"\s*(\d+)\s*[:.]\s*(\d+)", t)
    if m and b0 and ok(b0, int(m[1]), int(m[2])):
        return vk(b0, int(m[1]), int(m[2]))
    m = re.match(r"\s*(?:ver\.?|v\.?|verse)\s*(\d+)", t, re.I)
    if m and b0 and c0 and ok(b0, c0, int(m[1])):
        return vk(b0, c0, int(m[1]))
    return None


# ------------------------------------------------------------------ markup → the app's HTML
def tidy(s):
    s = re.sub(r"</?(?!(?:b|i|sup|small|br|h5|span|table|tr|td)\b)[a-zA-Z][^>]*>", "", s)
    paras = []
    for p in re.split(r"\n\s*\n", s):
        p = re.sub(r"\s+", " ", p).strip()
        p = re.sub(r"^(<br>\s*)+|(\s*<br>)+$", "", p)
        if not re.sub(r"<[^>]+>|\s", "", p): continue
        paras.append(p if p.startswith(("<h5>", "<table>")) else f"<p>{p}</p>")
    return "".join(paras)


def thml_html(raw, b, c):
    s = raw
    s = re.sub(r"<scripRef([^>]*)>(.*?)</scripRef>", lambda m: xr(passage_vk((re.search(r'passage="([^"]*)"', m[1]) or [None, m[2]])[1], b, c), m[2]), s, flags=re.S | re.I)
    s = re.sub(r"<scripRef[^>]*/>", "", s, flags=re.I)
    s = re.sub(r"<(?:p|div|blockquote)\b[^>]*>", "\n\n", s, flags=re.I)
    s = re.sub(r"</(?:p|div|blockquote)>", "\n\n", s, flags=re.I)
    s = re.sub(r"<h\d[^>]*>(.*?)</h\d>", lambda m: f"\n\n<h5>{m[1].strip()}</h5>\n\n", s, flags=re.S | re.I)
    s = re.sub(r"<(b|strong)\b[^>]*>(.*?)</\1>", r"<b>\2</b>", s, flags=re.S | re.I)
    s = re.sub(r"<(i|em|cite)\b[^>]*>(.*?)</\1>", r"<i>\2</i>", s, flags=re.S | re.I)
    s = re.sub(r"<note[^>]*>(.*?)</note>", r" <small>(\1)</small>", s, flags=re.S | re.I)
    s = re.sub(r"<br\s*/?>", "<br>", s, flags=re.I)
    s = re.sub(r"<sync[^>]*/?>|<a\b[^>]*>|</a>|<font[^>]*>|</font>|<foreign[^>]*>|</foreign>", "", s, flags=re.I)
    return link_plain(tidy(s))


def gbf_html(raw, b, c):
    s = raw
    s = re.sub(r"<RF>(.*?)<Rf>", r" <small>(\1)</small>", s, flags=re.S)
    s = re.sub(r"<TS>(.*?)<Ts>", lambda m: f"\n\n<h5>{m[1].strip()}</h5>\n\n", s, flags=re.S)
    s = re.sub(r"<FI>(.*?)<Fi>", r"<i>\1</i>", s, flags=re.S)
    s = re.sub(r"<FB>(.*?)<Fb>", r"<b>\1</b>", s, flags=re.S)
    s = re.sub(r"<FU>(.*?)<Fu>", r"\1", s, flags=re.S)
    s = re.sub(r"<FR>(.*?)<Fr>", r"\1", s, flags=re.S)
    s = re.sub(r"<CM>", "\n\n", s)
    s = re.sub(r"<CL>", "<br>", s)
    s = re.sub(r"<[A-Z][A-Za-z0-9]*(?: [^>]*)?>", "", s)   # any other GBF token
    return link_plain(tidy(s))


def osis_more(raw, b, c):
    return link_plain(osis_html(raw))


# ------------------------------------------------------------------ reading modules
def conf_of(folder):
    for root, _, files in os.walk(folder):
        for f in files:
            if f.endswith(".conf"):
                d = {}
                for line in open(os.path.join(root, f), encoding="utf-8", errors="replace"):
                    if "=" in line and not line.startswith("#"):
                        k, v = line.split("=", 1); d.setdefault(k.strip(), v.strip())
                return d
    raise SystemExit("no .conf in " + folder)


def entries(folder, conf):
    drv = conf.get("ModDrv", "").lower()
    path = os.path.join(folder, conf["DataPath"].lstrip("./").rstrip("/"))
    if drv == "rawcom":
        for test, books in (("ot", range(1, 40)), ("nt", range(40, 67))):
            f = os.path.join(path, test)
            if not os.path.exists(f + ".vss"): continue
            idx = open(f + ".vss", "rb").read(); data = open(f, "rb").read()
            sl = sword_read.slots(books, COUNTS); last = None
            for i in range(min(len(sl), len(idx) // 6)):
                if sl[i] is None: continue
                off, size = struct.unpack_from("<IH", idx, i * 6)
                if size == 0: continue
                bb, cc, vv = sl[i]
                if (off, size) == last: yield (bb, cc, vv, None); continue
                last = (off, size)
                yield (bb, cc, vv, data[off:off + size].decode("utf-8", "replace"))
        return
    four = drv == "zcom4"
    # zCom blocks are by book ("b") or by chapter ("c"): sword_read looks for ot.bz*; point it at whichever files exist.
    for p in ("b", "c", "v"):
        if os.path.exists(os.path.join(path, f"ot.{p}zv")) or os.path.exists(os.path.join(path, f"nt.{p}zv")):
            break
    if p != "b":
        tmp = path + "_b"; os.makedirs(tmp, exist_ok=True)
        for t in ("ot", "nt"):
            for x in ("s", "v", "z"):
                src = os.path.join(path, f"{t}.{p}z{x}")
                if os.path.exists(src) and not os.path.exists(os.path.join(tmp, f"{t}.bz{x}")):
                    os.symlink(os.path.abspath(src), os.path.join(tmp, f"{t}.bz{x}"))
        path = tmp
    yield from sword_read.entries(path, four)


def build(src):
    reg_path = os.path.join(OUT, "commentaries.json")
    reg = json.load(open(reg_path))
    ids = [m[0] for m in MODS]
    reg = [r for r in reg if r["id"] not in ids]
    for mid, name, short, year, about in MODS:
        folder = os.path.join(src, mid)
        if not os.path.isdir(folder):
            print("skip", mid); continue
        conf = conf_of(folder)
        st = conf.get("SourceType", "").lower()
        conv = thml_html if st == "thml" else gbf_html if st == "gbf" else osis_more
        books = {}
        for b, c, v, raw in entries(folder, conf):
            if raw is None or c == 0: continue
            body = conv(raw, b, c)
            if not re.sub(r"<[^>]+>|\s", "", body): continue
            books.setdefault(b, []).append([c, v, c, v, body])
        if not books:
            print("EMPTY", mid); continue
        js_by_book = {}
        d = os.path.join(OUT, "cmt", mid); os.makedirs(d, exist_ok=True)
        for f in os.listdir(d): os.remove(os.path.join(d, f))
        for b, es in sorted(books.items()):
            es.sort(key=lambda e: (e[0], e[1]))
            for i, e in enumerate(es):
                if e[1] == 0: continue
                nxt = next((x[1] for x in es[i + 1:] if x[0] == e[0] and x[1] > e[1]), None)
                e[3] = (nxt - 1) if nxt else COUNTS[b][e[0] - 1]
            js_by_book[b] = json.dumps(es, ensure_ascii=False, separators=(",", ":"))
        parts, curp, cursz = [], [], 0
        for b in sorted(js_by_book):
            if curp and cursz + len(js_by_book[b].encode()) > 2_500_000:
                parts.append(curp); curp, cursz = [], 0
            curp.append(b); cursz += len(js_by_book[b].encode())
        if curp: parts.append(curp)
        size = 0
        for i, bs in enumerate(parts, 1):
            js = "{" + ",".join(f'"{b}":{js_by_book[b]}' for b in bs) + "}"
            size += len(js.encode())
            open(os.path.join(d, f"p{i}.json"), "w").write(js)
        reg.append({"id": mid, "name": name, "short": short, "year": year, "about": about, "license": "Public domain", "size": size,
                    "parts": [[bs[0], bs[-1]] for bs in parts], "books": sorted(books)})
        print(f"{mid}: {len(books)} books, {size / 1e6:.1f} MB")
    open(reg_path, "w").write(json.dumps(reg, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    build(sys.argv[1])
