#!/usr/bin/env python3
"""Rebuild the text of Strong's dictionary entries from Open Scriptures' XML, keeping everything in it:

  python3 tools/fix_strongs.py <openscriptures/strongs folder>

Earlier imports lost the Hebrew and Greek words written inside entries (H26 "or shorter אֲבִיגַל" became
"or shorter ;"), left editors' typo notes in the text (H65 "…xlit mᵉchôwlâh corrected to mᵉchôlâh"), and dropped
Strong's own remarks after the KJV renderings (G1722 "Often used in compounds…", G25 "Compare G5368").

Writes the derivation, definition and KJV renderings into database/bible.sqlite (table strongs) and
web/data/strongs.json, plus a tenth field: Strong's closing remark. A reference to another entry is written with
its word, "H24 (אָבִיב)". Lemma, transliteration, pronunciation, part of speech and the meanings outline are kept.
Source: https://github.com/openscriptures/strongs (Strong's text public domain; Open Scriptures edition CC BY-SA)."""
import json, os, re, sqlite3, sys
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = sys.argv[1]
OSIS = "{http://www.bibletechnologies.net/2003/OSIS/namespace}"
sp = lambda s: re.sub(r"\s+", " ", s or "").strip()


def heb_text(el, lemmas):
    out = [el.text or ""]
    for c in el:
        tag = c.tag.replace(OSIS, "")
        if tag == "note" and c.get("type") == "x-typo":
            pass                                           # an editor's note, not Strong's
        elif tag == "w":
            src = c.get("src")
            if src: out.append(f"H{int(src)} ({c.get('lemma') or lemmas.get('H' + str(int(src)), '')})".replace(" ()", ""))
            else: out.append(c.get("lemma") or c.text or "")
        else:
            out.append(heb_text(c, lemmas))
        out.append(c.tail or "")
    return "".join(out)


def hebrew():
    root = ET.parse(os.path.join(SRC, "hebrew", "StrongHebrewG.xml")).getroot()
    divs = [d for d in root.iter(OSIS + "div") if d.get("type") == "entry"]
    lemmas = {}
    for d in divs:
        w = d.find(OSIS + "w")
        if w is not None and w.get("ID"): lemmas[w.get("ID")] = w.get("lemma", "")
    out = {}
    for d in divs:
        w = d.find(OSIS + "w")
        if w is None or not w.get("ID"): continue
        f = {n.get("type"): sp(heb_text(n, lemmas)) for n in d.findall(OSIS + "note")}
        out[w.get("ID")] = (f.get("exegesis", ""), f.get("explanation", ""), f.get("translation", ""), "")
    return out, lemmas


def grk_text(el, lemmas):
    out = [el.text or ""]
    for c in el:
        if c.tag == "greek": out.append(c.get("unicode") or c.get("translit") or "")
        elif c.tag == "strongsref":
            n = int(c.get("strongs")); L = "G" if c.get("language") == "GREEK" else "H"
            out.append(f"{L}{n}" + (f" ({lemmas[L + str(n)]})" if lemmas.get(L + str(n)) else ""))
        elif c.tag in ("see", "pronunciation", "strongs"): pass
        else: out.append(grk_text(c, lemmas))
        out.append(c.tail or "")
    return "".join(out)


def greek(heb_lemmas):
    root = ET.parse(os.path.join(SRC, "greek", "StrongsGreekDictionaryXML_1.4", "strongsgreek.xml")).getroot()
    ents = root.iter("entry")
    lemmas = dict(heb_lemmas)
    ents = list(ents)
    for e in ents:
        g = e.find("greek")
        if g is not None: lemmas["G" + str(int(e.get("strongs")))] = g.get("unicode", "")
    out = {}
    for e in ents:
        k = "G" + str(int(e.get("strongs")))
        part = lambda tag: sp(grk_text(e.find(tag), lemmas)) if e.find(tag) is not None else ""
        kjv = re.sub(r"^:?--", "", part("kjv_def")).strip()
        # what follows the KJV renderings (or the definition, when there are none) is Strong's own remark
        tail, seen = [], False
        for c in e:
            if c.tag in ("kjv_def",) or (c.tag == "strongs_def" and e.find("kjv_def") is None): seen = True; tail = [c.tail or ""]; continue
            if seen:
                if c.tag == "greek": tail.append(c.get("unicode") or "")
                elif c.tag == "strongsref":
                    n = int(c.get("strongs")); L = "G" if c.get("language") == "GREEK" else "H"
                    tail.append(f"{L}{n}" + (f" ({lemmas[L + str(n)]})" if lemmas.get(L + str(n)) else ""))
                elif c.tag == "latin": tail.append(c.text or "")
                tail.append(c.tail or "")
        note = sp("".join(tail))
        # forms written between the headword and the derivation ("including the feminine ἡ, and the neuter τό …")
        head, started = [], False
        for c in e:
            if c.tag in ("strongs_derivation", "strongs_def", "kjv_def"): break
            if c.tag == "pronunciation" and not started: started = True; head.append(c.tail or ""); continue
            if not started: continue
            if c.tag == "greek": head.append(c.get("unicode") or "")
            elif c.tag == "strongsref":
                n = int(c.get("strongs")); L = "G" if c.get("language") == "GREEK" else "H"
                head.append(f"{L}{n}" + (f" ({lemmas[L + str(n)]})" if lemmas.get(L + str(n)) else ""))
            elif c.tag == "latin": head.append(c.text or "")
            head.append(c.tail or "")
        head = re.sub(r"\s+([,;])", r"\1", sp("".join(head))).lstrip(",; ")
        der = part("strongs_derivation")
        if head: der = (head if head.endswith((";", ":", ",")) else head + ";") + (" " + der if der else "")
        out[k] = (der, part("strongs_def"), kjv, note)
    return out


if __name__ == "__main__":
    H, hl = hebrew()
    G = greek(hl)
    db = sqlite3.connect(os.path.join(ROOT, "database", "bible.sqlite"))
    cols = [r[1] for r in db.execute("PRAGMA table_info(strongs)")]
    if "note" not in cols: db.execute("ALTER TABLE strongs ADD COLUMN note TEXT")
    path = os.path.join(ROOT, "web", "data", "strongs.json")
    st = json.load(open(path))
    n = 0
    for k, (der, de, kjv, note) in {**H, **G}.items():
        if k not in st: continue
        v = st[k] + [None] * (10 - len(st[k]))
        v[5], v[6], v[7], v[9] = der or None, de or None, kjv or None, note or None
        st[k] = v; n += 1
        db.execute("UPDATE strongs SET derivation=?, definition=?, kjv_usage=?, note=? WHERE id=?", (der or None, de or None, kjv or None, note or None, k))
    # spacing and hyphens restored from the CrossWire text, and stray punctuation
    corr = json.load(open(os.path.join(ROOT, "tools", "strongs_corrections.json")))["fixes"]
    for k, fi, was, now in corr:
        if st.get(k) and st[k][fi]: st[k][fi] = re.sub(r"(?<![\w-])" + re.escape(was) + r"(?![\w-])", now, st[k][fi])
    for k, v in st.items():
        for fi in (5, 6, 7, 9):
            if v[fi]: v[fi] = re.sub(r"\s+([;,:.)])", r"\1", re.sub(r";\s*;", ";", re.sub(r"\(\s+", "(", v[fi]))).strip() or None
        db.execute("UPDATE strongs SET derivation=?, definition=?, kjv_usage=?, note=? WHERE id=?", (v[5], v[6], v[7], v[9], k))
    db.commit()
    open(path, "w").write(json.dumps(st, ensure_ascii=False, separators=(",", ":")))
    print("updated", n, "entries;", sum(1 for k in G if G[k][3]), "Greek closing remarks")
