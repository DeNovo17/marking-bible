#!/usr/bin/env python3
"""Lexicon and grammar for the word popover, from STEPBible (Tyndale House, CC BY 4.0,
https://github.com/STEPBible/STEPBible-Data):

  python3 tools/make_step_extras.py <STEPBible-Data folder>

  web/data/gram/p<n>.json  {"<book>": [[ "G25|ἠγάπησεν|ēgapēsen|V-AAI-3S|~…" per verse ] per chapter]}
                           each Hebrew or Greek word of the verse: number+meaning letter | form | transliteration | grammar
  web/data/gram.json       each part's first and last book
  web/data/morph.json      grammar code → [in words, what it means, example]
  web/data/lexs/p<n>.json  {"G26": [[meaning letter, lemma, transliteration, gloss, entry html], …]}
  web/data/lexs.json       each part's first and last number, as [["G1","G2500"], …]
Greek entries are Abbott-Smith's Manual Greek Lexicon of the NT; Hebrew ones are STEPBible's brief lexicon after BDB.
Scripture references in entries become <span class="xr" data-ref="<verse key>">."""
import glob, html as H, json, os, re, sys
from collections import OrderedDict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "web", "data")
BOOKS = ("Gen Exo Lev Num Deu Jos Jdg Rut 1Sa 2Sa 1Ki 2Ki 1Ch 2Ch Ezr Neh Est Job Psa Pro Ecc Sng Isa Jer Lam Ezk Dan Hos Jol Amo "
         "Oba Jon Mic Nam Hab Zep Hag Zec Mal Mat Mrk Luk Jhn Act Rom 1Co 2Co Gal Eph Php Col 1Th 2Th 1Ti 2Ti Tit Phm Heb Jas 1Pe 2Pe "
         "1Jn 2Jn 3Jn Jud Rev").split()
ALT = {"Jude": "Jud", "Ezek": "Ezk", "Song": "Sng", "Joel": "Jol", "Nah": "Nam", "Mark": "Mrk", "John": "Jhn", "Psalm": "Psa", "Ps": "Psa", "Judg": "Jdg", "Phil": "Php", "Jas": "Jas"}
REF = re.compile(r"^([1-3]?[A-Z][a-z]{1,2})\.(\d+)\.(\d+)")


def base(s):
    m = re.match(r"([HG])0*(\d+)([A-Za-z]?)", s)
    return (f"{m[1]}{m[2]}", m[3]) if m and int(m[2]) < 9000 else (None, "")


def vkey(ref):
    m = re.match(r"([1-3]?[A-Z][a-z]+)\.?(\d+)?[.:](\d+)", ref or "")
    if not m: return None
    bk = ALT.get(m[1], m[1])
    if bk not in BOOKS: return None
    return (BOOKS.index(bk) + 1) * 1000000 + int(m[2] or 1) * 1000 + int(m[3])


def entry_html(s):
    refs = []
    def keep(m):
        refs.append(f'<span class="xr" data-ref="{vkey(m[1])}">{H.escape(re.sub(r"<[^>]*>", "", m[2]))}</span>' if vkey(m[1]) else H.escape(re.sub(r"<[^>]*>", "", m[2])))
        return f"\x01{len(refs) - 1}\x02"
    s = re.sub(r"<ref='([^']*)'>(.*?)</ref>", keep, s, flags=re.S)
    s = re.sub(r"(?i)<br\s*/?>|</?re>", "\x03", s)
    s = re.sub(r"(?i)<(/?)(b|i|sup|sub)\b[^>]*>", lambda m: f"\x04{m[1]}{m[2].lower()}\x05", s)
    s = re.sub(r"<[^>]*>", "", s)            # every other tag goes; what is left is text
    s = s.replace("<", "&lt;").replace(">", "&gt;").replace("\x04", "<").replace("\x05", ">").replace("\x03", "<br>")
    s = re.sub(r"\x01(\d+)\x02", lambda m: refs[int(m[1])], s)
    s = s.replace("__", "")
    s = re.sub(r"(\s*<br>\s*){2,}", "<br>", s).strip()
    return re.sub(r"^(<br>)+|(<br>)+$", "", s)


def grammar(folder):
    verses = OrderedDict()
    tdir = os.path.join(folder, "Translators Amalgamated OT+NT")
    for path in sorted(glob.glob(os.path.join(tdir, "TAHOT*.txt"))) + sorted(glob.glob(os.path.join(tdir, "TAGNT*.txt"))):
        greek = "TAGNT" in os.path.basename(path)
        for line in open(path, encoding="utf-8"):
            m = REF.match(line)
            if not m or "#" not in line.split("\t")[0] or m[1] not in BOOKS:
                continue
            col = line.rstrip("\n").split("\t")
            key = (BOOKS.index(m[1]) + 1, int(m[2]), int(m[3]))
            out = verses.setdefault(key, [])
            if greek:
                if len(col) < 5 or "=" not in col[3]: continue
                num, ext = base(col[3].split("=")[0]); code = col[3].split("=", 1)[1]
                fm = re.match(r"(.*?)\s*\((.*)\)", col[1])
                form, tr = (fm[1], fm[2]) if fm else (col[1], "")
                form = re.sub(r"[,.;:·]+$", "", form)
            else:
                if len(col) < 6: continue
                parts, codes = re.split(r"[/\\]", col[4]), re.split(r"[/\\]", col[5])
                main = next((i for i, p in enumerate(parts) if p.startswith("{")), None)
                if main is None: continue
                num, ext = base(parts[main].strip("{}"))
                c = codes[main] if main < len(codes) else ""
                code = c if c[:1] in "HA" and main == 0 else (col[5][:1] + c)
                form = re.sub(r"[\u0591-\u05AF\u05BD\u05C0\u05C3]", "", col[1].replace("/", "").replace("\\", ""))
                tr = col[2].replace("/", "").replace("\\", "").replace(".", "").lower()
            if not num: continue
            item = f"{num}{ext}|{form}|{tr}|{code}"
            if item not in out: out.append(item)
    books = json.load(open(os.path.join(OUT, "books.json")))
    by_book = {}
    for b, _, _, nch, _ in books:
        chs = []
        for c in range(1, nch + 1):
            nv = max((k[2] for k in verses if k[0] == b and k[1] == c), default=0)
            chs.append(["~".join(verses.get((b, c, v), [])) for v in range(1, nv + 1)])
        by_book[b] = json.dumps(chs, ensure_ascii=False, separators=(",", ":"))
    return pack(by_book, "gram", 2_500_000, lambda b: b)


def pack(items, name, limit, keyfn):
    d = os.path.join(OUT, name); os.makedirs(d, exist_ok=True)
    for f in os.listdir(d): os.remove(os.path.join(d, f))
    parts, cur, sz = [], [], 0
    for k in items:
        n = len(items[k].encode())
        if cur and (sz + n > limit or (name == "lexs" and str(k)[0] != str(cur[-1])[0])):   # Hebrew and Greek in parts of their own
            parts.append(cur); cur, sz = [], 0
        cur.append(k); sz += n
    parts.append(cur)
    total, reg = 0, []
    for i, ks in enumerate(parts, 1):
        js = "{" + ",".join(f'"{k}":{items[k]}' for k in ks) + "}"
        total += len(js.encode()); open(os.path.join(d, f"p{i}.json"), "w").write(js)
        reg.append([keyfn(ks[0]), keyfn(ks[-1]), len(js.encode())])   # first, last, bytes
    open(os.path.join(OUT, f"{name}.json"), "w").write(json.dumps(reg))
    print(name, len(parts), "parts", f"{total / 1e6:.1f} MB")


def morph(folder):
    out = {}
    for path in glob.glob(os.path.join(folder, "Morphology codes", "*.txt")):
        lines = open(path, encoding="utf-8").read().split("\n")
        for i, line in enumerate(lines):
            m = re.match(r"^([A-Z][A-Za-z0-9-]*)\tFunction=", line)
            if not m: continue
            rest = []
            for x in lines[i + 1:i + 5]:
                if not x.startswith("\t") or not x.strip(): break
                rest.append(x.strip().strip('"').strip())
            words = re.sub(r"\s+:", ":", re.sub(r"\s+", " ", rest[0])) if rest else ""
            mean = rest[1] if len(rest) > 1 else ""
            ex = re.sub(r"^Example:\s*", "", rest[2]).strip('"_ ') if len(rest) > 2 else ""
            out[m[1]] = [words, mean, ex]
    js = json.dumps(out, ensure_ascii=False, separators=(",", ":"))
    open(os.path.join(OUT, "morph.json"), "w").write(js)
    print("morph", len(out), "codes", f"{len(js) / 1e3:.0f} KB")


def lexicon(folder):
    lex = OrderedDict()
    for path in sorted(glob.glob(os.path.join(folder, "Lexicons", "TBES*.txt"))):
        for line in open(path, encoding="utf-8"):
            c = line.rstrip("\n").split("\t")
            if len(c) < 8 or not re.match(r"^[HG]\d{4}", c[0]) or not re.match(r"^[HG]\d{4}", c[2]): continue
            num, ext = base(c[1].split()[0] if c[1].strip() else c[0])
            if not num: continue
            item = [ext, c[3], c[4], c[6].strip(), entry_html(c[7])]
            lst = lex.setdefault(num, [])
            if not any(x[0] == ext for x in lst): lst.append(item)
    order = sorted(lex, key=lambda k: (k[0] == "G", int(k[1:])))
    items = OrderedDict((k, json.dumps(lex[k], ensure_ascii=False, separators=(",", ":"))) for k in order)
    pack(items, "lexs", 1_200_000, lambda k: k)


if __name__ == "__main__":
    morph(sys.argv[1]); grammar(sys.argv[1]); lexicon(sys.argv[1])
