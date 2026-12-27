#!/usr/bin/env python3
"""Tidy Barnes' Notes on the New Testament as converted from CrossWire's "Barnes" module (public domain).

  python3 tools/clean_barnes.py            (rewrites web/data/cmt/barnes/p*.json in place; run once after make_more_commentaries.py)

The module files many notes under the wrong verse and mixes in text that isn't Barnes':
  * each note starts with its own label ("Verse 4.", "Verses 2-16."): the note is filed under the verse its label names,
    and a note holding several labels is split;
  * chapter introductions and "Analysis of the chapter" filed under verse 1 move to the head of the chapter;
  * a note filed in the introduction slot of a chapter ("Verse 58" under 2 Corinthians 1) goes back to the chapter before;
  * the editor's filler ("No specific Barnes text on this verse") and the KJV's marginal references
    ('(k) "begat Naason" 1Chr 2:10') are taken out, and notes repeated on every verse of a range are kept once;
  * one run of text with line breaks becomes paragraphs, and Barnes' headings (the words of the verse he explains)
    are set in bold as in the printed volumes.
"""
import glob, html as H, json, os, re

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "web", "data")
DIR = os.path.join(ROOT, "cmt", "barnes")
LABEL = re.compile(r"^\s*(?:(?:[1-3]\s*)?[A-Za-z]+\.?\s+)?Verses?\s+(\d{1,3})(?:\s*[-–]\s*(\d{1,3}))?\s*[.:]?\s*")
FOOT = re.compile(r'\(\w{1,3}\)\s*["“][^"”]{0,120}["”]')
FILLER = re.compile(r"No specific Barnes text on this verse\.?\s*(?:<span class=\"xr\"[^>]*>[^<]*</span>|[1-3]?[A-Z][a-z]{0,5}\.?\s*\d+:\d+[\d,:\-– ]*)?\.?", re.I)
HEADING = re.compile(r"^(?:[1-3]?\s*[A-Za-z]+\s+)?(?:Chapter|CHAPTER)\s+[\dIVXLC]+\.?(?:\s+Introduction)?\.?$|^[A-Z][A-Z .,'()-]{2,70}$|^Introduction to .{0,40}$|^Continuation of .{0,60}$", re.I)
KJV = {}


def kjv(b):
    if b not in KJV:
        KJV[b] = json.load(open(os.path.join(ROOT, "kjv", f"{b}.json")))["c"]
    return KJV[b]


def norm(s):
    return re.sub(r"[^a-z ]+", "", re.sub(r"<[^>]+>", "", H.unescape(s)).lower().replace("&c", " ")).split()


def in_verse(b, c, v1, v2, phrase):
    """Is the phrase taken from the words of these verses (Barnes' heading for a note)?"""
    w = norm(phrase)
    if len(w) < 2 or len(w) > 25:
        return False
    vs = kjv(b)[c - 1] if 0 < c <= len(kjv(b)) else []
    text = " " + " ".join(" ".join(norm(o["t"])) for o in vs if v1 - 1 <= o["v"] <= (v2 or v1) + 1) + " "
    return " " + " ".join(w) + " " in text


SMALL = {"a", "an", "and", "as", "at", "by", "for", "in", "of", "on", "or", "the", "to", "with"}
def title(t):
    t = re.sub(r"\s*\(BARNES\)", "", t).strip()
    if t != t.upper():
        return t
    ws = t.lower().split()
    return " ".join(w if i and w in SMALL else w[:1].upper() + w[1:] for i, w in enumerate(ws))


def refs_only(b, c, p):
    """A paragraph of nothing but references: None (keep), "" (drop: it points into its own chapter), or "See …"."""
    plain = re.sub(r'<span class="xr"[^>]*>[^<]*</span>', "", p)
    if re.sub(r"<[^>]+>|[\s.,;:]|\b(?:and|also|see)\b", "", plain, flags=re.I):
        return None
    ks = [int(k) for k in re.findall(r'data-ref="(\d+)"', p)]
    if not ks:
        return ""
    if all(k // 1000000 == b and k // 1000 % 1000 == c for k in ks):
        return ""
    return p if re.match(r"\s*see\b", plain, re.I) else "See " + p


def paras(h):
    h = re.sub(r"^\s*<p>|</p>\s*$", "", h.strip())
    out = []
    for p in re.split(r"(?:\s*<br>\s*){2,}|</p>\s*<p>", h):
        p = FILLER.sub("", p)
        m = FOOT.search(p)
        if m:   # the KJV's marginal references run from the first one to the end of the paragraph
            p = p[:m.start()]
        p = re.sub(r"\s+", " ", p).strip()
        if re.sub(r"<[^>]+>|[\s.,;]", "", p):
            out.append(p)
    return out


def bold_heading(b, c, v1, v2, p):
    m = re.match(r"(<i>(.*?)</i>\s*[.,:;]?)\s*", p)
    if m and len(norm(m[2])) <= 25:
        return f"<b>{m[1].strip()}</b> " + p[m.end():]
    m = re.match(r"([^.<]{3,160}?(?:&c)?\.)\s+", p)
    if m and in_verse(b, c, v1, v2, m[1]):
        return f"<b><i>{m[1][:-1]}</i>.</b> " + p[m.end():]
    return p


def split(b, e):
    """One module entry → [(c, v1, v2, [paragraphs], intro?)]."""
    c, v = e[0], e[1]
    ps = paras(e[4])
    segs, cur = [], None
    lead = []   # before the first label
    for p in ps:
        plain = re.sub(r"<[^>]+>", "", p)
        m = LABEL.match(plain)
        if m:
            a = int(m[1]); z = int(m[2]) if m[2] else a
            rest = p
            # drop the label itself (it may be split by tags)
            k = 0; target = m.end()
            out = ""; seen = 0; i = 0
            while i < len(p) and seen < target:
                if p[i] == "<":
                    j = p.index(">", i) + 1; out += p[i:j]; i = j; continue
                seen += 1; i += 1
            rest = out + p[i:].strip()   # keep the tags that were before or inside the label (an <i> opening the heading)
            rest = re.sub(r"^((?:<[^/][^>]*>)*)\s*[.:]\s*", r"\1", rest).strip()
            cur = [a, z, []]; segs.append(cur)
            if re.sub(r"<[^>]+>|[\s.,;]", "", rest):
                cur[2].append(rest)
        elif cur:
            cur[2].append(p)
        else:
            lead.append(p)
    out = []
    if lead:
        if v <= 1 or segs:   # a chapter's introduction, or its analysis
            body = []
            for p in lead:
                t = re.sub(r"<[^>]+>", "", p).strip().rstrip(".")
                if HEADING.match(t) and len(t.split()) <= 9:
                    if re.search(r"analysis|introduction|preface|epistle|situation|occasion|design|time|place|author", t, re.I) and not re.search(r"chapter\s+[\dIVXLC]+$", t, re.I):
                        body.append(f"<h5>{H.escape(title(t), False)}</h5>")
                    continue
                body.append(p)
            if body:
                out.append((c, 0, 0, body, True))
        else:
            segs.insert(0, [v, e[3] if e[2] == c else v, lead])
    for a, z, body in segs:
        if body:
            out.append((c, a, z, body, False))
    if v == 0 and segs and not lead:   # a verse note filed in a chapter's introduction slot: it belongs to the chapter before
        out = [("prev",) + x[1:] for x in out]
    return out


def main():
    files = sorted(glob.glob(os.path.join(DIR, "p*.json")), key=lambda f: int(re.search(r"p(\d+)", f)[1]))
    data = {f: json.load(open(f)) for f in files}
    books = {}
    for f, d in data.items():
        for bk, es in d.items():
            books[int(bk)] = (f, es)
    order = sorted(books)
    cleaned = {b: [] for b in order}
    moved = dropped = 0
    for b in order:
        for e in books[b][1]:
            for c, a, z, body, intro in split(b, e):
                tb = b
                if c == "prev":
                    if e[0] > 1:
                        c = e[0] - 1
                    elif order.index(b) > 0:
                        tb = order[order.index(b) - 1]; c = len(kjv(tb))
                    else:
                        c = e[0]
                    moved += 1
                cleaned[tb].append([c, a, c, z if z != a else a, body, intro])
    total = 0
    for b in order:
        seen, merged = set(), {}
        for c, a, _, z, body, intro in cleaned[b]:
            key = (c, a, z)
            for p in body:
                sig = (c, re.sub(r"\W+", "", p.lower()))
                if sig in seen:
                    dropped += 1; continue
                seen.add(sig)
                merged.setdefault(key, []).append(p)
        es = []
        for (c, a, z), body in sorted(merged.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2])):
            kept = []
            for p in body:
                r = None if p.startswith("<h5>") else refs_only(b, c, p)
                if r != "":
                    kept.append(p if r is None else r)
            body = kept
            if not body:
                continue
            if a:
                body = [bold_heading(b, c, a, z, body[0])] + [bold_heading(b, c, a, z, p) if p.startswith("<i>") else p for p in body[1:]]
            h = "".join(p if p.startswith("<h5>") else f"<p>{p}</p>" for p in body)
            es.append([c, a, c, z if z != a else a, h])
        f = books[b][0]
        data[f][str(b)] = es
        total += len(es)
    for f, d in data.items():
        json.dump(d, open(f, "w"), ensure_ascii=False, separators=(",", ":"))
    print(f"{total} notes; {moved} moved back to the chapter before; {dropped} repeated paragraphs left out")


if __name__ == "__main__":
    main()
