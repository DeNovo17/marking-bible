# Marking Bible

A Bible reading and study app for inductive marking: tap any word to mark it with your own key
(a color, a style and a symbol), see its Strong's Hebrew or Greek entry, connect words, add notes,
keep topics and memory verses, follow sermons and reading plans.

- Versions: KJV, WEB, BSB, ASV and YLT, all public domain. KJV, WEB, BSB and ASV have Strong's numbers (WEB, BSB and ASV from the eBible.org editions, checked against the KJV's tagging).
- Commentaries built in (public domain, from the CrossWire Bible Society's modules): Matthew Henry's Concise and Complete, Jamieson-Fausset-Brown, and the Treasury of Scripture Knowledge. You can also import your own (MySword, MyBible, unlocked e-Sword, CSV, text, JSON).
- Import a Bible you have the right to use (Menu → Bibles → Import a Bible): MySword, MyBible, unlocked e-Sword, USFM, OSIS or Zefania XML, JSON, or CSV. It stays on your device. Strong's numbers in the file come with it; if it has none, they're worked out from the KJV, ASV, WEB and BSB, the Hebrew and Greek word lists of [STEPBible](https://github.com/STEPBible/STEPBible-Data) (Tyndale House, Cambridge, CC BY 4.0), and word alignment over the whole imported Bible.

Tapping a word shows its Hebrew or Greek form in that verse with its grammar (tense, voice, mood, person, number), and the full entry adds a modern lexicon: Abbott-Smith's *Manual Greek Lexicon of the New Testament* for Greek and STEPBible's brief lexicon (after Brown-Driver-Briggs) for Hebrew. Both come from [STEPBible](https://github.com/STEPBible/STEPBible-Data), Tyndale House, Cambridge, CC BY 4.0 (`tools/make_step_extras.py`). Red letters are added the same way, from the KJV and WEB and the file's own quotation marks.
- Read two versions side by side, or compare a verse across all of them.
- Works offline once installed: open the site on your phone and choose **Add to Home Screen**.
  The version you read downloads by itself; others can be downloaded from the Bibles panel.
- Your marks and notes are saved on your device. Export a backup from Menu → Marking key.

The site is plain static files (no build step), served by GitHub Pages from the root of `main`.
`tools/make_web_data.py` regenerates `data/` from the source database.

Fonts: TeX Gyre Schola (GUST Font License, see `fonts/`).
