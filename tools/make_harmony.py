"""Robertson, A Harmony of the Gospels (1922, public domain; Project Gutenberg 36264): its analytical outline
as data. Usage: parse_harmony.py <36264.txt> <bible.sqlite> <out.json>"""
import json, re, sqlite3, sys
src, dbp, outp = sys.argv[1:4]
t = open(src, encoding="utf-8", errors="replace").read().replace("\r", "")
a = t.index("ANALYTICAL OUTLINE OF THE HARMONY\n\n\nPART I"); b = t.index("TABLE FOR FINDING ANY PASSAGE", a)
lines = t[a:b].split("\n")[1:]
db = sqlite3.connect(dbp)
LAST = {(b, c): v for b, c, v in db.execute("SELECT book, chapter, MAX(verse) FROM verses GROUP BY book, chapter")}
BOOK = {"Matt": 40, "Mark": 41, "Luke": 42, "John": 43, "Acts": 44, "1 Cor": 46, "Rom": 45, "Gal": 48, "Heb": 58, "2 Pet": 61}
COL = {40: "mt", 41: "mk", 42: "lk", 43: "jn"}   # anything else (Paul on the Lord's Supper, Acts on the Ascension) goes under "x"
REFSTART = re.compile(r"^(Matt|Mark|Luke|John|Acts|1 Cor)\.? \d")
SMALL = {"a", "an", "and", "as", "at", "but", "by", "for", "from", "in", "into", "of", "on", "or", "the", "to", "with", "upon", "over", "unto"}
def tcase(s):
    words = s.lower().split(" ")
    out = []
    for i, w in enumerate(words):
        core = w.strip("()\"'“”‘’,.;:")
        if i and core in SMALL: out.append(w)
        else: out.append(re.sub(r"[a-z]", lambda m: m.group().upper(), w, count=1))
    s = " ".join(out)
    for k in ["God", "Jesus", "Christ", "John", "Peter", "Mary", "Joseph", "Lord", "Messiah", "Baptist", "Pharisees", "Sadducees", "Herod"]:
        s = re.sub(r"\b" + k.lower() + r"\b", k, s)
    return s.replace(" Ii ", " II ").replace("Logos", "Logos")

def parse_refs(text):
    """'Mark 1:14; Matt. 4:12; Luke 3:19-20; 4:14' -> {col: [[from, to], ...]}"""
    out, book = {}, None
    for part in re.split(r";\s*", text.strip().rstrip(".")):
        part = part.strip()
        m = re.match(r"^(Matt|Mark|Luke|John|Acts|1 Cor|Rom|Gal|Heb|2 Pet)\.?\s+(.*)$", part)
        if m: book = BOOK[m[1]]; rest = m[2]
        else: rest = part
        if book is None or not rest: continue
        ch = None
        for piece in re.split(r",\s*", rest):
            piece = piece.strip()
            # forms: c:v-v  c:v-c:v  c:v  c-c (chapters)  c  v-v (same chapter as before)
            m = re.fullmatch(r"(\d+):(\d+)(?:-(?:(\d+):)?(\d+))?", piece)
            if m:
                ch = int(m[1]); v1 = int(m[2]); c2 = int(m[3]) if m[3] else ch; v2 = int(m[4]) if m[4] else v1
                rng = [book * 1000000 + ch * 1000 + v1, book * 1000000 + c2 * 1000 + v2]; ch = c2
            elif ch is not None and re.fullmatch(r"(\d+)(?:-(\d+))?", piece):
                m = re.fullmatch(r"(\d+)(?:-(\d+))?", piece); v1 = int(m[1]); v2 = int(m[2] or m[1])
                rng = [book * 1000000 + ch * 1000 + v1, book * 1000000 + ch * 1000 + v2]
            elif re.fullmatch(r"(\d+)(?:-(\d+))?", piece):   # whole chapters
                m = re.fullmatch(r"(\d+)(?:-(\d+))?", piece); c1 = int(m[1]); c2 = int(m[2] or m[1])
                rng = [book * 1000000 + c1 * 1000 + 1, book * 1000000 + c2 * 1000 + LAST[(book, c2)]]
            else:
                raise SystemExit(f"can't read {piece!r} in {text!r}")
            assert rng[0] <= rng[1] and LAST.get((rng[1] // 1000000, rng[1] // 1000 % 1000), 0) >= rng[1] % 1000, (text, rng)
            out.setdefault(COL.get(book, "x"), []).append(rng)
    return out

parts, sects = [], []
cur_part = cur_sec = None; i = 0
def nxt(k): return lines[k].strip() if k < len(lines) else ""
while i < len(lines):
    raw = lines[i]; s = raw.strip()
    if not s or s.startswith("SECTIONS ") or s == "_Eight Groups in the Period_" or re.match(r"^_.*_$", s): i += 1; continue
    m = re.match(r"^PART ([IVXL]+): (.*)$", s)
    if m:
        title = m[2]; i += 1
        while nxt(i) and nxt(i).isupper() and not nxt(i).startswith(("SECTIONS", "SECT")): title += " " + nxt(i); i += 1
        cur_part = {"n": m[1], "title": tcase(title), "groups": []}; parts.append(cur_part); cur_sec = None; continue
    m = re.match(r"^Sect\. (\w+): (.*)$", s)
    if m:
        title = m[2]; i += 1
        while nxt(i) and not REFSTART.match(nxt(i)) and re.sub(r"[^A-Za-z]", "", nxt(i)).isupper(): title += " " + nxt(i); i += 1
        ref = nxt(i); i += 1
        while not ref.endswith(".") and nxt(i): ref += " " + nxt(i); i += 1
        cur_sec = {"n": m[1], "part": cur_part["n"], "title": tcase(title), "refs": parse_refs(ref), "subs": []}
        sects.append(cur_sec); continue
    m = re.match(r"^\((\d+)\) (.*)$", s)
    if cur_sec is None and m:   # a group of sections within a part
        title = m[2]; i += 1
        while nxt(i) and not nxt(i).startswith("Sections"): title += " " + nxt(i); i += 1
        rng = re.match(r"Sections (\w+)-(\w+)\.", nxt(i)); i += 1
        cur_part["groups"].append({"title": title, "from": rng[1], "to": rng[2]}); continue
    if cur_sec is not None:     # a sub-part of a section (the Sermon on the Mount)
        title = s; i += 1
        while nxt(i) and not REFSTART.match(nxt(i)): title += " " + nxt(i); i += 1
        ref = nxt(i); i += 1
        while not ref.endswith(".") and nxt(i) and not REFSTART.match(nxt(i)): ref += " " + nxt(i); i += 1
        title = re.sub(r"^\(\d+\)\s*", "", title).rstrip(".")
        cur_sec["subs"].append({"title": title, "refs": parse_refs(ref)}); continue
    raise SystemExit(f"unexpected line {i}: {raw!r}")
# Verses the Revised Version leaves out, and the Harmony with it (its note lists them); the KJV has them,
# so each joins the passage that ends just before it.
for v in [41007016, 41009044, 41009046, 41011026, 41015028, 40017021, 40018011, 40023014, 42017036, 42023017, 43005004]:
    col = COL[v // 1000000]
    rs = [r for s in sects for r in s["refs"].get(col, []) + [x for sub in s["subs"] for x in sub["refs"].get(col, [])]]
    if any(x <= v <= y for x, y in rs): continue
    for r in rs:
        if r[1] == v - 1: r[1] = v; break
    else: print("left out:", v)
for s in sects:
    if not s["subs"]: del s["subs"]
json.dump({"source": "A. T. Robertson, A Harmony of the Gospels for Students of the Life of Christ (1922), public domain",
           "parts": parts, "sections": sects}, open(outp, "w"), ensure_ascii=False, separators=(",", ":"))
print(len(parts), "parts", len(sects), "sections")
