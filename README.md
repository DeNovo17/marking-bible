# Marking Bible

A Bible reading and study app for inductive marking: tap any word to mark it with your own key
(a color, a style and a symbol), see its Strong's Hebrew or Greek entry, connect words, add notes,
keep topics and memory verses, follow sermons and reading plans.

- Versions: KJV, WEB, BSB, ASV and YLT, all public domain. KJV, WEB, BSB and ASV have Strong's numbers (WEB, BSB and ASV from the eBible.org editions, checked against the KJV's tagging).
- Apocrypha: the fourteen books printed between the Testaments in the King James Version of 1611, from eBible.org's KJV with Apocrypha (public domain), as a version of its own. References to them in the commentaries open them.
- Section headings and parallel passages come from the BSB's headings (eBible.org, public domain). The OT / NT tags for quotations and echoes between the Testaments combine the BSB's footnotes, the "Old in New" list of the [Berean Translation Bible](https://github.com/revjude/BTB) project (CC BY-SA 4.0), [OpenBible.info](https://www.openbible.info/labs/cross-references/) cross references (CC BY) kept where the passages share wording, and well-known allusions added by hand. Cross references also draw on the Treasury of Scripture Knowledge.
- Maps: places from OpenBible.info's [Bible Geocoding Data](https://github.com/openbibleinfo/Bible-Geocoding-Data) (CC BY 4.0); coastlines, rivers, lakes and borders from [Natural Earth](https://www.naturalearthdata.com/) (public domain). Built by `tools/make_maps.py`.
- More commentaries (Barnes, McGarvey & Pendleton, B. W. Johnson, Clarke, Keil & Delitzsch, Spurgeon's Treasury of David, Wesley, Scofield, Geneva notes, Family Bible notes, Burkitt, Calvin, Abbott, Lightfoot, Luther, the Catena Aurea and Darby) come from public-domain CrossWire SWORD modules. Built by `tools/make_more_commentaries.py`.
- Prayer list (Menu → Prayer list): requests for church and personal lists, or lists of your own, with updates, answered prayers and a count of the times you've prayed. It is kept with the rest of your work and goes into backups.
- Commentaries built in (public domain, from the CrossWire Bible Society's modules): Matthew Henry's Concise and Complete, Jamieson-Fausset-Brown, and the Treasury of Scripture Knowledge. You can also import your own (MySword, MyBible, unlocked e-Sword, CSV, text, JSON).
- Import a Bible you have the right to use (Menu → Bibles → Import a Bible): MySword, MyBible, unlocked e-Sword, USFM, OSIS or Zefania XML, JSON, or CSV. It stays on your device. Strong's numbers in the file come with it; if it has none, they're worked out from the KJV, ASV, WEB and BSB, the Hebrew and Greek word lists of [STEPBible](https://github.com/STEPBible/STEPBible-Data) (Tyndale House, Cambridge, CC BY 4.0), and word alignment over the whole imported Bible.

Tapping a word shows its Strong's entry and, unless turned off, the Hebrew or Greek form in that verse with its grammar (tense, voice, mood, person, number). Menu → Lexicons adds optional lexicons under Strong's, each downloadable for offline use: Mounce's *Concise Greek-English Dictionary of the New Testament*, Abbott-Smith's *Manual Greek Lexicon of the New Testament*, and STEPBible's brief Hebrew lexicon (after Brown-Driver-Briggs). Grammar, Abbott-Smith and the Hebrew lexicon come from [STEPBible](https://github.com/STEPBible/STEPBible-Data), Tyndale House, Cambridge, CC BY 4.0 (`tools/make_step_extras.py`). Mounce Concise Greek-English Dictionary, Copyright 1993 All Rights Reserved, www.teknia.com/greek-dictionary; released by William D. Mounce for non-commercial redistribution with attribution (`tools/make_mounce.py`).

The Strong's dictionary text is Open Scriptures' edition (CC BY-SA), rebuilt in full by `tools/fix_strongs.py`: the Hebrew and Greek words inside entries, the alternate forms and Strong's closing remarks are kept, and editors' notes are left out. It was checked word by word against the separate CrossWire (Bible Foundation) text, and lost spaces and hyphens were restored (`tools/strongs_corrections.json`).
- Read two versions side by side, or compare a verse across all of them.
- Works offline once installed: open the site on your phone and choose **Add to Home Screen**.
  The version you read downloads by itself; others can be downloaded from the Bibles panel.
- Your marks and notes are saved on your device. Export a backup from Menu → Marking key.

The site is plain static files (no build step), served by GitHub Pages from the root of `main`.
`tools/make_web_data.py` regenerates `data/` from the source database.

Fonts: TeX Gyre Schola (GUST Font License, see `fonts/`).
