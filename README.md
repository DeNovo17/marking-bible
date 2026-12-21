# Marking Bible

A Bible reading and study app for inductive marking: tap any word to mark it with your own key
(a color, a style and a symbol), see its Strong's Hebrew or Greek entry, connect words, add notes,
keep topics and memory verses, follow sermons and reading plans.

- Versions: KJV (with Strong's numbers), WEB, BSB, ASV, YLT. All are public domain.
- Read two versions side by side, or compare a verse across all of them.
- Works offline once installed: open the site on your phone and choose **Add to Home Screen**.
  The version you read downloads by itself; others can be downloaded from the Bibles panel.
- Your marks and notes are saved on your device. Export a backup from Menu → Marking key.

The site is plain static files (no build step), served by GitHub Pages from the root of `main`.
`tools/make_web_data.py` regenerates `data/` from the source database.

Fonts: TeX Gyre Schola (GUST Font License, see `fonts/`).
