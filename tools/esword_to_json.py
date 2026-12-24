#!/usr/bin/env python3
"""Convert an unlocked e-Sword commentary (.cmti, or the older .cmtx) to the app's compact JSON import file.

    python3 esword_to_json.py in.cmtx out.json ["Name"]

The JSON is {"name", "about", "rows": [[book, chapter, verse, to chapter, to verse, html], ...]}:
the words, paragraphs, bold and italics are kept; references stay as text ("Joh_3:16") and the app
links them on import. Locked e-Sword files can't be read and this does not try to.
"""
import html, json, re, sqlite3, sys

TOKEN = re.compile(r"\\([a-zA-Z]+)(-?\d+)? ?|\\'([0-9a-fA-F]{2})|\\([^a-zA-Z])|([{}])|([^\\{}]+)")
SKIP_GROUPS = {"fonttbl", "colortbl", "stylesheet", "info", "pict", "header", "footer"}


def rtf_html(rtf):
    """The same rules as the app's rtfHTML: words, paragraphs, bold and italics."""
    out, depth, skip, b, i, uc, pend = [], 0, [], False, False, 1, 0
    opn = lambda: ("<b>" if b else "") + ("<i>" if i else "")
    cls = lambda: ("</i>" if i else "") + ("</b>" if b else "")
    for m in TOKEN.finditer(rtf):
        word, num, hexc, sym, brace, text = m.groups()
        skipping = bool(skip) and skip[-1] <= depth
        if brace == "{":
            depth += 1; continue
        if brace == "}":
            if skip and skip[-1] == depth: skip.pop()
            depth -= 1; continue
        if sym:
            if sym == "*": skip.append(depth)
            elif not skipping and sym == "~": out.append(" ")
            elif not skipping and sym in "\\{}": out.append(html.escape(sym))
            continue
        if skipping: continue
        if word:
            w = word.lower()
            if w in SKIP_GROUPS: skip.append(depth)
            elif w in ("par", "line"): out.append(cls() + "<br>" + opn())
            elif w == "tab": out.append(" ")
            elif w == "plain": out.append(cls()); b = i = False
            elif w == "b": out.append(cls()); b = num != "0"; out.append(opn())
            elif w == "i": out.append(cls()); i = num != "0"; out.append(opn())
            elif w == "uc": uc = int(num or 1) or 1
            elif w == "u" and num is not None:
                out.append(html.escape(chr((int(num) + 65536) % 65536))); pend = uc
            continue
        if hexc:
            if pend: pend -= 1; continue
            out.append(html.escape(bytes([int(hexc, 16)]).decode("cp1252", "replace"))); continue
        if text:
            t = text.replace("\r", "").replace("\n", "")
            if pend:
                k = min(pend, len(t)); t = t[k:]; pend -= k
            out.append(html.escape(t, quote=False))
    out.append(cls())
    s = "".join(out)
    s = re.sub(r"<(b|i)>(\s*)</\1>", r"\2", s)          # empty bold/italic runs left by \plain
    s = re.sub(r"</(b|i)>(\s*)<\1>", r"\2", s)           # joined runs
    paras = [p.strip() for p in re.split(r"(?:<br>\s*){2,}", s)]
    paras = [re.sub(r"^(<br>)+|(<br>)+$", "", p).strip() for p in paras]
    return "".join(f"<p>{p}</p>" for p in paras if re.sub(r"<[^>]+>|\s", "", p))


def main():
    src, dst = sys.argv[1], sys.argv[2]
    db = sqlite3.connect(src)
    tables = {r[0].lower() for r in db.execute("select name from sqlite_master where type='table'")}
    name, about = (sys.argv[3] if len(sys.argv) > 3 else ""), ""
    if "details" in tables:
        cur = db.execute("select * from details limit 1")
        cols = [c[0].lower() for c in cur.description]; row = cur.fetchone() or []
        d = dict(zip(cols, row))
        desc = str(d.get("description") or "").strip()
        name = name or d.get("title") or (desc if 0 < len(desc) <= 80 else d.get("abbreviation")) or "Commentary"
        if len(desc) > 80: about = html.escape(desc)
    rows = []
    if "verses" in tables:      # older .cmtx
        q = [("books", "select Book, 1, 0, 1, 0, Comments from Books"),
             ("chapters", "select Book, Chapter, 0, Chapter, 0, Comments from Chapters"),
             ("verses", "select Book, ChapterBegin, VerseBegin, ChapterEnd, VerseEnd, Comments from Verses")]
    else:                       # .cmti
        q = [("bookcommentary", "select Book, 1, 0, 1, 0, Comments from BookCommentary"),
             ("chaptercommentary", "select Book, Chapter, 0, Chapter, 0, Comments from ChapterCommentary"),
             ("versecommentary", "select Book, ChapterBegin, VerseBegin, ChapterEnd, VerseEnd, Comments from VerseCommentary")]
    for t, sql in q:
        if t not in tables: continue
        for b, c1, v1, c2, v2, txt in db.execute(sql):
            h = rtf_html(str(txt or ""))
            if h and 1 <= (b or 0) <= 66:
                rows.append([b, c1 or 1, v1 or 0, c2 or c1 or 1, v2 or v1 or 0, h])
    rows.sort(key=lambda r: r[:5])
    with open(dst, "w", encoding="utf-8") as f:
        json.dump({"name": name, "about": about, "rows": rows}, f, ensure_ascii=False, separators=(",", ":"))
    print(len(rows), "comments")


if __name__ == "__main__":
    main()
