#!/usr/bin/env python3
"""Where the Testaments quote or echo each other, for the OT / NT tags and the cross-reference tool:

  python3 tools/make_quotes.py

  web/data/quotes2.json  {"<vkey>": [[kind, first vkey, last vkey], ...]}
    kind  q  this NT verse quotes the passage          Q  this OT verse is quoted in the passage
          e  this NT verse echoes the passage ("See …") E  this OT verse is echoed in the passage
Each link is stored at both ends. Sources: the BSB's footnotes (public domain), and tools/quote_links.json:
the Berean Translation Bible's 'Old in New' list (CC BY-SA 4.0), OpenBible.info cross references that share
distinctive wording (CC BY), and well-known allusions checked by hand. A link from the lists is a quotation
when the two texts share a run of distinctive words in the KJV, BSB or WEB, and otherwise an echo."""
import collections, json, math, os, re, sqlite3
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
# ---- the other lists, sorted into quotations and echoes by shared wording
STOP0 = set("the a an and of to in that for is was be he his him it they them their i my me you your ye thee thou thy thine we our us shall will unto not but with as by from on at this which who whom all have has hath had are were or so then there when what said saith do did done upon also even out up into no nor if one o s came come pass went say day man men".split())
def stem(w):
    if w in STOP0: return w
    for suf in ("ings", "ing", "eth", "est", "edst", "ed", "es", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 3: w = w[:-len(suf)]; break
    if len(w) > 3 and w[-1] == w[-2] and w[-1] not in "ls": w = w[:-1]
    return w.rstrip("e") if len(w) > 3 else w
STOP = STOP0 | {stem(w) for w in STOP0}
toks = lambda t: [stem(w) for w in re.findall(r"[a-z]+", t.lower().replace("’", "'").replace("'s", ""))]
texts = {t: {vk: toks(x) for vk, x in db.execute("SELECT vkey, text FROM verses WHERE translation_id=(SELECT id FROM translations WHERE abbrev=?)", (t,))} for t in ("KJV", "BSB", "WEB")}
df = collections.Counter()
for ws in texts["KJV"].values(): df.update(set(ws))
N = len(texts["KJV"]); idf = lambda w: 0 if w in STOP else math.log(N / (1 + df[w]))
def span(d, a, z):
    out = []
    for k in range(a, min(z, a + 40) + 1): out += d.get(k, [])
    return out
def run_score(n1, n2, o1, o2):
    best = 0.0
    for d in texts.values():
        x, y = span(d, n1, n2), span(d, o1, o2); pos = collections.defaultdict(list)
        for j, w in enumerate(y): pos[w].append(j)
        cur = {}
        for i, w in enumerate(x):
            nxt = {}
            for j in pos.get(w, ()):
                L = cur.get(j - 1, 0) + 1; nxt[j] = L
                if L >= 2: best = max(best, sum(idf(r) for r in x[i - L + 1:i + 1]))
            cur = nxt
    return best
def verses(a, z): return range(a, z + 1) if a // 1000 == z // 1000 and z - a < 60 else [a]
def link(n1, n2, o1, o2, k):
    for x in verses(n1, n2): add(x, k, o1, o2)
    for x in verses(o1, o2): add(x, k.upper(), n1, n2)
L = json.load(open(os.path.join(ROOT, "tools", "quote_links.json")))
for n1, n2, o1, o2 in L["btb"]:
    # a long New Testament range listed with several passages: each passage goes to the verses whose wording matches it
    short = o2 - o1 <= 8 and o1 // 1000 == o2 // 1000
    if n2 > n1 and n1 // 1000 == n2 // 1000:
        sc = {x: run_score(x, x, o1, o2) if short else 0 for x in range(n1, n2 + 1)}; top = max(sc.values())
        hit = [x for x, v in sc.items() if v >= 6 and v >= top / 2]
        if hit:
            for x in hit: link(x, x, o1, o2, "q" if sc[x] >= 10 else "e")
            continue
        if n2 - n1 > 2: link(n1, n1, o1, o2, "e"); continue
    link(n1, n2, o1, o2, "q" if short and run_score(n1, n2, o1, o2) >= 10 else "e")
for n, o1, o2, votes, tsk in L["openbible"]: link(n, n, o1, o2, "q" if run_score(n, n, o1, o2) >= 18 and votes >= 10 else "e")
for n1, n2, o1, o2 in L["curated"]: link(n1, n2, o1, o2, "e")

# tidy: a verse contained in a range of the same kind goes; an echo of what is also quoted goes
for key, v in links.items():
    keep = []
    for e in v:
        if any(o is not e and o[0] == e[0] and o[1] <= e[1] and e[2] <= o[2] and (o[1], o[2]) != (e[1], e[2]) for o in v): continue
        if e[0] in "eE" and any(o[0] == e[0].translate(str.maketrans("eE", "qQ")) and o[1] <= e[2] and e[1] <= o[2] for o in v): continue
        if e not in keep: keep.append(e)
    links[key] = sorted(keep, key=lambda e: ("qQeE".index(e[0]), e[1]))
js = json.dumps(links, separators=(",", ":"))
open(os.path.join(ROOT, "web", "data", "quotes2.json"), "w").write(js)
import collections
print(len(links), "verses,", collections.Counter(e[0] for v in links.values() for e in v), len(js) // 1000, "KB")
