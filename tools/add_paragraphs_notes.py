#!/usr/bin/env python3
"""Paragraphs and translators' notes from USFM editions, into database/bible.sqlite:

  python3 tools/add_paragraphs_notes.py <folder of ebible.org USFM folders: engbsb, eng-asv>

  BSB: paragraph starts and its footnotes (alternate renderings, literal meanings, textual notes, quotations).
  ASV: paragraph starts.
Both texts are public domain (ebible.org: https://ebible.org/Scriptures/engbsb_usfm.zip, eng-asv_usfm.zip).
A note is placed after the same word in the app's text; where the wording differs slightly, the words are lined up.
Run tools/make_web_data.py afterwards."""
import difflib, glob, os, re, sqlite3, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
USFM = ("GEN EXO LEV NUM DEU JOS JDG RUT 1SA 2SA 1KI 2KI 1CH 2CH EZR NEH EST JOB PSA PRO ECC SNG ISA JER LAM EZK DAN HOS JOL AMO OBA "
        "JON MIC NAM HAB ZEP HAG ZEC MAL MAT MRK LUK JHN ACT ROM 1CO 2CO GAL EPH PHP COL 1TH 2TH 1TI 2TI TIT PHM HEB JAS 1PE 2PE 1JN 2JN 3JN JUD REV").split()
BREAK = {"b", "p", "pmo", "s1", "s2", "s3", "ms1", "mr", "d", "c", "pc", "nb0"}


def plain(s):
    s = re.sub(r"\\\+?w\s+([^|\\]*)\|[^\\]*?\\\+?w\*", r"\1", s)
    s = re.sub(r"\\\+?[a-z]+\d*\*?\s?", " ", s)
    return s


def note_text(x):
    x = re.sub(r"^\+\s*", "", x.strip())
    x = re.sub(r"\\fr\s+\S+\s*", "", x)
    x = re.sub(r"\\(fq|fqa|fk)\s+(.*?)(?=\\f|$)", r"\2", x)
    return " ".join(plain(x).split())


HEAD = re.compile(r"^\\(id|ide|h|toc\d|mt\d?|ms\d?|mr|s\d?|sr|r|d|sp|rem|sts|qa|cl|cp)\b")   # lines that aren't verse text


def parse(folder):
    """→ {vkey: {"p": paragraph starts here, "text": usfm of the verse, "notes": [[after word, text], ...]}}"""
    out = {}
    for path in sorted(glob.glob(os.path.join(folder, "*.usfm"))):
        src = open(path, encoding="utf-8-sig").read()
        bk = re.search(r"\\id\s+(\S+)", src)
        if not bk or bk[1] not in USFM: continue
        b = USFM.index(bk[1]) + 1
        c, cur, brk, heads = 0, None, True, []
        for line in src.split("\n"):
            line = line.strip()
            if not line: continue
            m = HEAD.match(line)
            if m:
                if m[1][0] in "smd": brk = True          # a heading or psalm title: a new paragraph follows
                kind = {"s": "s", "s1": "s", "s2": "s2", "s3": "s2", "ms": "ms", "ms1": "ms", "ms2": "ms", "mr": "mr", "r": "r"}.get(m[1])
                txt = " ".join(plain(re.sub(r"\\f\s.*?\\f\*|\\x\s.*?\\x\*", "", line[m.end():])).split())
                if kind and txt: heads.append([kind, txt])
                continue
            m = re.match(r"\\c\s+(\d+)", line)
            if m: c = int(m[1]); brk = True; continue
            m = re.match(r"\\(b|p|pmo|pc|nb|m|mi|q\d?|qr|qc|li\d?|pi\d?)\b\s?", line)
            if m:
                if m[1] in ("b", "p", "pmo", "pc", "pi", "pi1"): brk = True
                line = line[m.end():]
            # what's left: verse text, maybe starting new verses
            for part in re.split(r"(\\v\s+\d+[a-z]?(?:-\d+)?\s)", line):
                vm = re.match(r"\\v\s+(\d+)", part)
                if vm:
                    cur = {"p": brk, "text": "", "notes": [], "heads": heads}; heads = []
                    out[b * 1000000 + c * 1000 + int(vm[1])] = cur; brk = False; continue
                if cur is None: continue
                for t in re.findall(r"\\f\s.*?\\f\*|\\x\s.*?\\x\*|(?:(?!\\[fx]\s).)+", part):
                    if t.startswith("\\f "): cur["notes"].append([max(0, len(plain(cur["text"]).split()) - 1), note_text(t[3:-3])])
                    elif not t.startswith("\\x "):
                        cur["text"] += t
                        if plain(t).strip(): brk = False
                cur["text"] += " "
    return out


def words(s): return [re.sub(r"[^\w']", "", w.lower()) for w in s.split()]


def consensus():
    """web/data/paras.json: where two or more of BSB, WEB, ASV, KJV start a paragraph — for imported Bibles with none of their own.
    {"<book>": {"<chapter>": [verse, ...]}}"""
    import collections, json
    db = sqlite3.connect(os.path.join(ROOT, "database", "bible.sqlite"))
    cnt = collections.Counter(r[0] for r in db.execute("SELECT v.vkey FROM verses v JOIN translations t ON t.id = v.translation_id WHERE t.abbrev IN ('BSB','WEB','ASV','KJV') AND v.paragraph = 1"))
    out = {}
    for vk in sorted(k for k, n in cnt.items() if n >= 2):
        out.setdefault(str(vk // 1000000), {}).setdefault(str(vk // 1000 % 1000), []).append(vk % 1000)
    js = json.dumps(out, separators=(",", ":"))
    open(os.path.join(ROOT, "web", "data", "paras.json"), "w").write(js)
    print("paras.json", sum(n >= 2 for n in cnt.values()), "paragraph starts,", len(js) // 1000, "KB")



if __name__ == "__main__":
    base = sys.argv[1]
    db = sqlite3.connect(os.path.join(ROOT, "database", "bible.sqlite"))
    tids = dict(db.execute("SELECT abbrev, id FROM translations"))
    for name, ab, notes in (("engbsb", "BSB", True), ("eng-asv", "ASV", False)):
        data = parse(os.path.join(base, name)); tid = tids[ab]
        ours = dict(db.execute("SELECT vkey, text FROM verses WHERE translation_id=?", (tid,)))
        db.execute("UPDATE verses SET paragraph=0 WHERE translation_id=?", (tid,))
        paras = [vk for vk, d in data.items() if d["p"] and vk in ours]
        db.executemany("UPDATE verses SET paragraph=1 WHERE translation_id=? AND vkey=?", [(tid, vk) for vk in paras])
        placed = moved = lost = 0
        if notes:
            db.execute("DELETE FROM notes WHERE translation_id=?", (tid,))
            for vk, d in data.items():
                if not d["notes"] or vk not in ours: lost += len(d["notes"]) if vk not in ours else 0; continue
                theirs, mine = words(plain(d["text"])), words(ours[vk])
                sm = difflib.SequenceMatcher(None, theirs, mine, autojunk=False)
                for after, txt in d["notes"]:
                    j = None
                    for tag, i1, i2, j1, j2 in sm.get_opcodes():
                        if i1 <= after < i2: j = j1 + (after - i1) if tag == "equal" else min(j2, j1 + (after - i1)) if j2 > j1 else max(0, j1 - 1); break
                    if j is None: j = len(mine) - 1
                    j = max(0, min(j, len(mine) - 1))
                    if theirs[after:after + 1] != mine[j:j + 1]: moved += 1
                    db.execute("INSERT INTO notes (translation_id, vkey, after_word, text) VALUES (?,?,?,?)", (tid, vk, j, txt)); placed += 1
        db.commit()
        print(ab, "paragraph starts", len(paras), "| notes placed", placed, "(", moved, "on a differing word )", "lost", lost)
    consensus()
    # section headings of the BSB, for the BSB and for imported Bibles: web/data/heads.json {"<vkey>": [[kind, text], ...]}
    # kind: s (section), s2 (subsection), ms / mr (a book of the Psalms and its range), r (parallel passages)
    import json
    hd = {str(vk): d["heads"] for vk, d in parse(os.path.join(base, "engbsb")).items() if d["heads"]}
    js = json.dumps(hd, ensure_ascii=False, separators=(",", ":"))
    open(os.path.join(ROOT, "web", "data", "heads.json"), "w").write(js)
    print("heads.json", sum(len(v) for v in hd.values()), "headings,", len(js) // 1000, "KB")
