"""Build web/data/maps/journeys.json: Bible journeys and territories for the Maps panel.

Stops name an OpenBible.info place (data/maps/places.json) or give their own
longitude and latitude. A stop with "via" is a point the route passes through
without a number (a sea waypoint, or a town the text implies). Each stop carries
the verse it comes from. Routes between stops are approximate.
Run: python3 tools/make_journeys.py   (from the kjv-study-app folder)
"""
import json, re, os
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
base = json.load(open(os.path.join(ROOT, 'maps', 'base.json')))
P = json.load(open(os.path.join(ROOT, 'maps', 'places.json')))['p']
BYNAME = {p[0]: i for i, p in enumerate(P)}
xy = lambda lon, lat: [round((lon - base['lon0']) * base['cx'] * base['k'], 1), round((base['lat0'] - lat) * base['k'], 1)]

BK = {'Gen': 1, 'Ex': 2, 'Num': 4, 'Deut': 5, 'Josh': 6, '1 Sam': 9, '1 Ki': 11, '2 Ki': 12, 'Ezra': 15, 'Jer': 24,
      'Matt': 40, 'Mk': 41, 'Lk': 42, 'Jn': 43, 'Acts': 44, 'Gal': 48, '2 Cor': 47, 'Rev': 66}
def vk(ref):
    m = re.match(r'^(\d? ?[A-Za-z]+) (\d+)(?::(\d+))?$', ref)
    return BK[m[1]] * 1000000 + int(m[2]) * 1000 + int(m[3] or 0)
def chs(spec):   # "Acts 13-14; Acts 9" -> [[b, c0, c1], ...]
    out = []
    for part in spec.split(';'):
        m = re.match(r'^\s*(\d? ?[A-Za-z]+) (\d+)(?:-(\d+))?\s*$', part)
        out.append([BK[m[1]], int(m[2]), int(m[3] or m[2])])
    return out

def stop(s):
    """("Place name", "Ref", {label, note, via, unc}) or (("Label", lon, lat), "Ref", {...})"""
    where, ref = s[0], s[1]
    o = s[2] if len(s) > 2 else {}
    if isinstance(where, tuple):
        label, lon, lat = where; i = -1; x, y = xy(lon, lat); conf = o.get('conf', 1)
    else:
        i = BYNAME[where]; x, y = P[i][1], P[i][2]; conf = P[i][4]
        label = o.get('label', re.sub(r'\s\d+$', '', where))
    st = {'n': label, 'x': x, 'y': y}
    if i >= 0: st['p'] = i
    if ref: st['v'] = vk(ref)
    if o.get('via'): st['via'] = 1
    if o.get('note'): st['t'] = o['note']
    if o.get('unc') or conf < 2: st['u'] = 1
    return st

W = lambda lon, lat: (('', lon, lat), None, {'via': 1, 'conf': 3})   # a waypoint at sea or on the road
V = lambda name: (name, None, {'via': 1})                             # a town passed through, not named in the text

J = []
def journey(id, name, testament, about, routes=(), areas=(), points=(), minw=None):
    j = {'id': id, 'name': name, 'ot': testament == 'OT', 'about': about, 'routes': []}
    for r in routes:
        j['routes'].append({'name': r['name'], 'ref': r['ref'], 'ch': chs(r['ch']), 'stops': [stop(s) for s in r['stops']]})
    if areas:
        j['areas'] = []
        for a in areas:
            pts = [xy(lon, lat) for lat, lon in a['poly']]
            d = 'M' + 'L'.join(f'{x},{y}' for x, y in pts) + 'Z'
            # label at the polygon's centroid
            A = cx = cy = 0
            for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
                f = x0 * y1 - x1 * y0; A += f; cx += (x0 + x1) * f; cy += (y0 + y1) * f
            A /= 2; lx, ly = (cx / (6 * A), cy / (6 * A)) if A else pts[0]
            if 'at' in a: lx, ly = xy(a['at'][1], a['at'][0])
            j['areas'].append({'n': a['n'], 'd': d, 'c': a['c'], 'x': round(lx, 1), 'y': round(ly, 1), **({'v': vk(a['ref'])} if a.get('ref') else {})})
    if points: j['points'] = [stop(s) for s in points]
    if minw: j['minw'] = minw
    if 'ch' in j.get('extra', {}): pass
    J.append(j)

# ---------------------------------------------------------------- Abraham
journey('abraham', "Abraham's travels", 'OT', "From Ur of the Chaldees to Canaan, down to Egypt and back, and on to Mount Moriah.", routes=[{
    'name': "Abraham's travels", 'ref': 'Genesis 11–23', 'ch': 'Gen 11-23', 'stops': [
    ('Ur 2', 'Gen 11:31', {'label': 'Ur of the Chaldees'}), W(44.4, 32.5), W(41.0, 34.4), W(39.6, 35.6),
    ('Haran', 'Gen 11:31', {'note': 'Terah died here (Gen 11:32).'}), V('Hamath 1'), V('Damascus'),
    ('Shechem', 'Gen 12:6', {'label': 'Sichem', 'note': 'The plain of Moreh: the LORD appeared and promised the land.'}),
    ('Bethel 1', 'Gen 12:8', {'label': 'Bethel', 'note': 'An altar between Bethel and Hai.'}),
    ('Beersheba 1', 'Gen 12:9', {'label': 'The south', 'note': 'Journeying on still toward the south (the Negev).', 'via': 1}),
    ('Egypt', 'Gen 12:10', {'note': 'Famine in the land; Sarai and Pharaoh.'}),
    ('Bethel 1', 'Gen 13:3', {'label': 'Bethel', 'note': 'Back to the altar; Lot chooses the plain of Jordan.'}),
    ('Mamre', 'Gen 13:18', {'label': 'Mamre, in Hebron'}),
    ('Dan', 'Gen 14:14', {'note': 'Pursuing the kings who took Lot.'}),
    ('Hobah', 'Gen 14:15', {'note': 'On the left hand of Damascus.'}),
    ('Jerusalem', 'Gen 14:18', {'label': 'Salem', 'note': 'Melchizedek, king of Salem.'}),
    ('Mamre', 'Gen 18:1', {'label': 'Mamre', 'note': 'The LORD appeared in the plains of Mamre.'}),
    ('Gerar', 'Gen 20:1'),
    ('Beersheba 1', 'Gen 21:31', {'label': 'Beer-sheba', 'note': 'The well of the oath.'}),
    ('Moriah', 'Gen 22:2', {'label': 'Mount Moriah', 'note': 'The offering of Isaac.'}),
    ('Beersheba 1', 'Gen 22:19', {'label': 'Beer-sheba'}),
    ('Hebron', 'Gen 23:2', {'note': 'Sarah died; the cave of Machpelah.'})]}])

# ---------------------------------------------------------------- Exodus
journey('exodus', 'The Exodus and the wilderness', 'OT', "From Rameses to Sinai, on to Kadesh, and after forty years around Edom to the plains of Moab. Many of these places are uncertain, Mount Sinai and the crossing of the Red Sea among them; this follows the traditional southern route.", routes=[
  {'name': 'Egypt to Sinai', 'ref': 'Exodus 12–19', 'ch': 'Ex 12-19', 'stops': [
    ('Rameses', 'Ex 12:37'), ('Succoth 2', 'Ex 12:37', {'label': 'Succoth'}), ('Etham', 'Ex 13:20'),
    ('Pi-hahiroth', 'Ex 14:2', {'note': 'Encamped by the sea, before Baal-zephon.'}),
    (('Crossing of the Red Sea', 32.55, 29.95), 'Ex 14:22', {'unc': 1, 'note': 'Its place is unknown; scholars propose sites from the Bitter Lakes to the Gulf of Suez.'}),
    ('Marah', 'Ex 15:23', {'note': 'The bitter waters made sweet.'}), ('Elim', 'Ex 15:27', {'note': 'Twelve wells and seventy palm trees.'}),
    ('Sin', 'Ex 16:1', {'label': 'Wilderness of Sin', 'note': 'Manna and quails.'}),
    ('Rephidim', 'Ex 17:1', {'note': 'Water from the rock; Amalek defeated.'}),
    ('Mount Sinai', 'Ex 19:2', {'note': 'The law given. Traditionally Jebel Musa; other sites are proposed.'})]},
  {'name': 'Sinai to Kadesh', 'ref': 'Numbers 10–13', 'ch': 'Num 10-14', 'stops': [
    ('Mount Sinai', 'Num 10:12', {'label': 'Wilderness of Sinai'}),
    ('Kibroth-hattaavah', 'Num 11:34', {'note': 'The graves of lust.'}), ('Hazeroth', 'Num 11:35', {'note': 'Miriam and Aaron speak against Moses.'}),
    ('Paran', 'Num 12:16', {'label': 'Wilderness of Paran'}),
    ('Kadesh-barnea', 'Num 13:26', {'label': 'Kadesh', 'note': 'The twelve spies return; forty years decreed.'})]},
  {'name': 'Kadesh to the plains of Moab', 'ref': 'Numbers 20–Joshua 4', 'ch': 'Num 20-36; Deut 1-3; Deut 34; Josh 3-4', 'stops': [
    ('Kadesh-barnea', 'Num 20:1', {'label': 'Kadesh', 'note': 'Miriam died; water from the rock.'}),
    (('Mount Hor', 35.408, 30.317), 'Num 20:22', {'unc': 1, 'note': 'Aaron died. Its traditional site is Jebel Haroun near Petra; others place it near Kadesh.'}),
    ('Ezion-geber', 'Deut 2:8', {'note': 'Compassing the land of Edom by the way of the Red Sea (Num 21:4).'}),
    ('Oboth', 'Num 21:10', {'note': 'After the brasen serpent (Num 21:9).'}),
    ('Iye-abarim', 'Num 21:11', {'label': 'Ije-abarim'}), ('Zered', 'Num 21:12', {'label': 'Valley of Zared'}),
    ('Arnon', 'Num 21:13', {'note': 'The border of Moab.'}),
    ('Pisgah', 'Num 21:20'), ('Shittim', 'Num 25:1', {'label': 'Shittim, the plains of Moab'}),
    ('Mount Nebo', 'Deut 34:1', {'note': 'Moses saw the land and died.'}),
    ('Gilgal 1', 'Josh 4:19', {'label': 'Gilgal', 'note': 'Across the Jordan on dry ground.'})]}])

# ---------------------------------------------------------------- Conquest
journey('conquest', 'The conquest under Joshua', 'OT', "Across the Jordan to Jericho and Ai, the southern campaign after Gibeon, and the northern campaign against Hazor.", routes=[
  {'name': 'Jericho and Ai', 'ref': 'Joshua 2–9', 'ch': 'Josh 1-9', 'stops': [
    ('Shittim', 'Josh 2:1', {'note': 'Two spies sent to Jericho.'}), ('Gilgal 1', 'Josh 4:19', {'label': 'Gilgal'}),
    ('Jericho 1', 'Josh 6:20', {'label': 'Jericho'}), ('Ai 1', 'Josh 8:28', {'label': 'Ai'}),
    ('Mount Ebal', 'Josh 8:30', {'note': 'The altar, and the law read before all Israel.'}),
    ('Gilgal 1', 'Josh 9:6', {'label': 'Gilgal', 'note': 'The Gibeonites come in disguise.'})]},
  {'name': 'The southern campaign', 'ref': 'Joshua 10', 'ch': 'Josh 10', 'stops': [
    ('Gilgal 1', 'Josh 10:9', {'label': 'Gilgal'}), ('Gibeon', 'Josh 10:10', {'note': 'The sun stood still.'}),
    ('Beth-horon', 'Josh 10:11'), ('Azekah', 'Josh 10:11'), ('Makkedah', 'Josh 10:16', {'note': 'The five kings in the cave.'}),
    ('Libnah 1', 'Josh 10:29', {'label': 'Libnah'}), ('Lachish', 'Josh 10:31'), ('Eglon', 'Josh 10:34'),
    ('Hebron', 'Josh 10:36'), ('Debir 1', 'Josh 10:38', {'label': 'Debir'}), ('Gilgal 1', 'Josh 10:43', {'label': 'Gilgal'})]},
  {'name': 'The northern campaign', 'ref': 'Joshua 11', 'ch': 'Josh 11-12', 'stops': [
    ('Gilgal 1', None, {'label': 'Gilgal', 'via': 1}), ('Merom', 'Josh 11:7', {'label': 'Waters of Merom'}),
    ('Sidon', 'Josh 11:8', {'label': 'Great Zidon', 'note': 'The pursuit.'}),
    ('Hazor 1', 'Josh 11:10', {'label': 'Hazor', 'note': 'The head of all those kingdoms, burnt with fire.'})]}])

# ---------------------------------------------------------------- Tribes
TRIBES = [
 ('Judah', 'Josh 15:1', 0, [(31.76,35.45),(31.77,35.22),(31.75,35.0),(31.8,34.85),(31.87,34.70),(31.67,34.55),(31.50,34.45),(31.2,34.3),(30.6,34.5),(30.7,35.2),(31.0,35.45),(31.1,35.40),(31.5,35.42)], (31.55,35.1)),
 ('Simeon', 'Josh 19:1', 2, [(31.4,34.55),(31.4,35.0),(31.05,35.05),(30.95,34.6),(31.2,34.4)], None),
 ('Benjamin', 'Josh 18:11', 1, [(31.76,35.55),(31.95,35.53),(31.93,35.3),(31.9,35.1),(31.82,35.08),(31.77,35.22),(31.76,35.45)], None),
 ('Dan', 'Josh 19:40', 3, [(31.87,34.70),(31.8,34.85),(31.75,35.0),(31.82,35.08),(31.9,35.1),(31.95,35.0),(32.1,34.85),(32.05,34.75)], None),
 ('Ephraim', 'Josh 16:5', 4, [(32.05,34.75),(32.2,34.81),(32.17,35.1),(32.17,35.55),(31.95,35.53),(31.93,35.3),(31.9,35.1),(31.95,35.0),(32.1,34.85)], None),
 ('Manasseh', 'Josh 17:7', 0, [(32.2,34.81),(32.62,34.92),(32.62,35.15),(32.55,35.3),(32.5,35.57),(32.17,35.55),(32.17,35.1)], None),
 ('Issachar', 'Josh 19:17', 2, [(32.5,35.57),(32.55,35.3),(32.65,35.25),(32.72,35.38),(32.75,35.53),(32.7,35.58)], None),
 ('Zebulun', 'Josh 19:10', 1, [(32.62,35.15),(32.75,35.12),(32.85,35.2),(32.85,35.42),(32.75,35.53),(32.72,35.38),(32.65,35.25)], (32.76,35.28)),
 ('Asher', 'Josh 19:24', 3, [(32.62,34.92),(32.80,34.96),(32.92,35.07),(33.05,35.10),(33.27,35.20),(33.56,35.37),(33.45,35.5),(33.10,35.35),(32.85,35.2),(32.75,35.12),(32.62,35.15)], (33.1,35.2)),
 ('Naphtali', 'Josh 19:32', 4, [(32.75,35.53),(32.85,35.42),(32.85,35.2),(33.10,35.35),(33.45,35.5),(33.20,35.60),(33.10,35.62),(32.89,35.60),(32.88,35.52)], (33.05,35.48)),
 ('Dan (Laish)', 'Josh 19:47', 3, [(33.20,35.62),(33.33,35.58),(33.33,35.75),(33.2,35.72)], None),
 ('Reuben', 'Josh 13:15', 1, [(31.76,35.55),(31.85,35.56),(31.85,35.95),(31.45,35.95),(31.45,35.58),(31.6,35.58)], None),
 ('Gad', 'Josh 13:24', 3, [(31.85,35.56),(32.0,35.53),(32.3,35.56),(32.5,35.57),(32.7,35.6),(32.7,35.75),(32.4,36.0),(31.85,35.95)], None),
 ('Manasseh (east)', 'Josh 13:29', 0, [(32.7,35.6),(32.89,35.65),(33.2,35.72),(33.3,35.9),(33.0,36.5),(32.5,36.4),(32.4,36.0),(32.7,35.75)], None),
]
TINT = ['#f47230', '#6a4ce2', '#008a17', '#ec4647', '#257de0']
journey('tribes', 'The tribal allotments', 'OT', "The land divided among the tribes by lot (Joshua 13–19). The borders are approximate: many of the towns that mark them can't be placed with certainty.",
    areas=[{'n': n, 'ref': r, 'c': TINT[c], 'poly': poly, **({'at': at} if at else {})} for n, r, c, poly, at in TRIBES], routes=[], points=[])
J[-1]['ch'] = chs('Josh 13-21')

# ---------------------------------------------------------------- Divided kingdom
journey('kingdoms', 'The divided kingdom', 'OT', "Israel in the north and Judah in the south after Rehoboam (1 Kings 12), with their neighbours. Borders shifted over the two centuries; these are approximate.",
    areas=[
     {'n': 'Israel', 'ref': '1 Ki 12:20', 'c': TINT[1], 'poly': [(31.9,34.98),(32.0,34.73),(32.5,34.89),(32.80,34.96),(32.95,35.15),(33.25,35.45),(33.3,35.68),(33.0,35.85),(32.7,36.0),(32.2,36.0),(31.75,35.85),(31.76,35.58),(31.95,35.53),(31.93,35.2)], 'at': (32.72,35.27)},
     {'n': 'Judah', 'ref': '1 Ki 12:21', 'c': TINT[0], 'poly': [(31.95,35.53),(31.93,35.2),(31.9,34.98),(31.6,34.85),(31.25,34.6),(30.6,34.5),(30.7,35.2),(31.0,35.45),(31.5,35.42),(31.76,35.45),(31.76,35.55)], 'at': (31.4,35.0)},
     {'n': 'Philistia', 'c': TINT[3], 'poly': [(31.95,34.70),(31.9,34.98),(31.6,34.85),(31.25,34.6),(31.2,34.25),(31.5,34.45),(31.67,34.55),(31.80,34.64)]},
     {'n': 'Phoenicia', 'ref': '1 Ki 16:31', 'c': TINT[2], 'poly': [(32.95,35.08),(33.27,35.20),(33.56,35.37),(34.1,35.64),(33.85,35.85),(33.3,35.68),(33.25,35.45),(32.95,35.15)]},
     {'n': 'Aram (Syria)', 'ref': '1 Ki 20:1', 'c': TINT[3], 'poly': [(33.3,35.68),(33.7,35.9),(34.0,36.5),(33.2,36.7),(32.7,36.4),(32.7,36.0),(33.0,35.85)]},
     {'n': 'Ammon', 'c': TINT[2], 'poly': [(31.72,35.9),(32.15,36.02),(32.1,36.4),(31.7,36.3)]},
     {'n': 'Moab', 'ref': '2 Ki 3:4', 'c': TINT[4], 'poly': [(31.70,35.6),(31.70,35.95),(31.05,36.05),(31.0,35.55),(31.3,35.58)]},
     {'n': 'Edom', 'ref': '2 Ki 8:20', 'c': TINT[2], 'poly': [(31.0,35.45),(31.02,35.95),(30.2,35.85),(29.55,35.1),(30.1,35.05),(30.7,35.2)]}],
    routes=[], points=[
     ('Jerusalem', '1 Ki 12:21', {'note': "Judah's capital."}), ('Shechem', '1 Ki 12:25', {'note': "Jeroboam's first capital."}),
     ('Tirzah', '1 Ki 15:33', {'note': "Israel's capital before Samaria."}), ('Samaria 1', '1 Ki 16:24', {'label': 'Samaria', 'note': "Omri's capital of Israel."}),
     ('Bethel 1', '1 Ki 12:29', {'label': 'Bethel', 'note': 'A golden calf.'}), ('Dan', '1 Ki 12:29', {'note': 'A golden calf.'})])
J[-1]['ch'] = chs('1 Ki 12-22; 2 Ki 1-17')

# ---------------------------------------------------------------- David
journey('david', "David's flight from Saul", 'OT', "From Saul's court at Gibeah through the wilderness of Judah to the Philistines at Ziklag.", routes=[{
    'name': "David's flight", 'ref': '1 Samuel 19–27', 'ch': '1 Sam 19-27', 'stops': [
    ('Gibeah 1', '1 Sam 19:10', {'label': 'Gibeah', 'note': 'Saul casts the javelin.'}),
    ('Naioth', '1 Sam 19:18', {'label': 'Naioth in Ramah', 'note': 'With Samuel.'}),
    ('Nob', '1 Sam 21:1', {'note': 'Ahimelech gives the shewbread and Goliath’s sword.'}),
    ('Gath 1', '1 Sam 21:10', {'label': 'Gath', 'note': 'David feigns madness before Achish.'}),
    ('Adullam', '1 Sam 22:1', {'label': 'Cave of Adullam'}),
    ('Mizpeh 3', '1 Sam 22:3', {'label': 'Mizpeh of Moab', 'note': 'His parents left with the king of Moab.'}),
    ('Hereth', '1 Sam 22:5', {'label': 'Forest of Hareth'}),
    ('Keilah', '1 Sam 23:5', {'note': 'Saved from the Philistines.'}),
    ('Ziph 1', '1 Sam 23:14', {'label': 'Wilderness of Ziph'}), ('Maon', '1 Sam 23:24', {'label': 'Wilderness of Maon'}),
    ('Engedi', '1 Sam 24:1', {'label': 'En-gedi', 'note': 'David spares Saul in the cave.'}),
    ('Carmel 1', '1 Sam 25:2', {'label': 'Carmel', 'note': 'Nabal and Abigail.'}),
    ('Hachilah', '1 Sam 26:1', {'label': 'Hill of Hachilah', 'note': 'David spares Saul again.'}),
    ('Gath 1', '1 Sam 27:2', {'label': 'Gath'}), ('Ziklag', '1 Sam 27:6', {'note': 'Given to David by Achish.'})]}])

# ---------------------------------------------------------------- Exile and return
EUPH_DOWN = [V('Hamath 1'), V('Carchemish'), W(39.0, 35.95), W(40.9, 34.55), W(42.83, 33.64)]
journey('exile', 'The exile and the return', 'OT', "Israel carried to Assyria (722 BC), Judah to Babylon (597–586 BC), and the return under Zerubbabel and Ezra. The roads are approximate: armies and caravans followed the Fertile Crescent rather than crossing the desert.", routes=[
  {'name': 'Israel to Assyria', 'ref': '2 Kings 17', 'ch': '2 Ki 17-18', 'stops': [
    ('Samaria 1', '2 Ki 17:5', {'label': 'Samaria', 'note': 'Besieged three years.'}), V('Damascus'), V('Hamath 1'), V('Carchemish'),
    ('Gozan', '2 Ki 17:6', {'label': 'Habor, the river of Gozan'}), ('Halah', '2 Ki 17:6'),
    (('Cities of the Medes', 48.5, 34.8), '2 Ki 17:6', {'unc': 1, 'note': 'Shown at Ecbatana, the chief city of Media.'})]},
  {'name': 'Judah to Babylon', 'ref': '2 Kings 24–25', 'ch': '2 Ki 24-25; Jer 39; Jer 52', 'stops': [
    ('Jerusalem', '2 Ki 25:1', {'note': 'Besieged by Nebuchadnezzar; the temple burnt (25:9).'}),
    ('Riblah 1', '2 Ki 25:6', {'label': 'Riblah', 'note': 'Zedekiah judged and blinded.'}), *EUPH_DOWN,
    ('Babylon 1', '2 Ki 25:11', {'label': 'Babylon'})]},
  {'name': 'The return', 'ref': 'Ezra 1–8', 'ch': 'Ezra 1-8', 'stops': [
    ('Babylon 1', 'Ezra 8:15', {'label': 'Babylon, by the river Ahava', 'note': 'Cyrus’ decree (Ezra 1:1); Ezra gathers the people (8:15).'}),
    W(42.83, 33.64), W(40.9, 34.55), (('Tadmor', 38.27, 34.56), None, {'via': 1, 'conf': 3}), V('Damascus'),
    ('Jerusalem', 'Ezra 8:32', {'note': 'The vessels brought to the house of God.'})]}])

# ---------------------------------------------------------------- Jesus
journey('jesus', 'The life of Jesus', 'NT', "His birth and childhood, the ministry in Galilee, and the last journey to Jerusalem. The order of events differs between the Gospels; this follows a common harmony.", routes=[
  {'name': 'Birth and childhood', 'ref': 'Matthew 2; Luke 2', 'ch': 'Matt 1-2; Lk 1-2', 'stops': [
    ('Bethlehem 1', 'Lk 2:4', {'label': 'Bethlehem'}), V('Gaza'), W(32.55, 31.0), ('Egypt', 'Matt 2:14', {'note': 'Fleeing Herod.'}),
    W(32.55, 31.0), V('Gaza'), V('Aphek 2'), ('Nazareth', 'Matt 2:23'), ('Jerusalem', 'Lk 2:42', {'note': 'At twelve, in the temple.'}), ('Nazareth', 'Lk 2:51')]},
  {'name': 'Early ministry', 'ref': 'John 1–4; Luke 4', 'ch': 'Matt 3-4; Mk 1; Lk 3-4; Jn 1-4', 'stops': [
    ('Nazareth', 'Mk 1:9'), ('Bethany 2', 'Jn 1:28', {'label': 'Bethabara beyond Jordan', 'note': 'Baptized by John.'}),
    ('Cana', 'Jn 2:1', {'note': 'Water made wine.'}), ('Capernaum', 'Jn 2:12'), ('Jerusalem', 'Jn 2:13', {'note': 'The temple cleansed; Nicodemus.'}),
    ('Sychar', 'Jn 4:5', {'note': 'The woman at the well.'}), ('Cana', 'Jn 4:46', {'note': 'The nobleman’s son healed.'}),
    ('Nazareth', 'Lk 4:16', {'note': 'Rejected in the synagogue.'}), ('Capernaum', 'Lk 4:31')]},
  {'name': 'Ministry in Galilee', 'ref': 'Mark 2–9', 'ch': 'Matt 5-18; Mk 2-9; Lk 5-9; Jn 5-7', 'stops': [
    ('Capernaum', 'Mk 2:1'), ('Nain', 'Lk 7:11', {'note': 'The widow’s son raised.'}),
    ('Gergesa', 'Matt 8:28', {'label': 'Gergesenes / Gadarenes', 'note': 'The legion cast into the swine.'}),
    ('Capernaum', 'Mk 5:21', {'note': 'Jairus’ daughter.', 'via': 1}), ('Nazareth', 'Mk 6:1'),
    ('Bethsaida 1', 'Lk 9:10', {'label': 'Bethsaida', 'note': 'The five thousand fed.'}),
    ('Tyre', 'Mk 7:24', {'note': 'The Syrophenician woman.'}), ('Sidon', 'Mk 7:31'), ('Decapolis', 'Mk 7:31'),
    ('Caesarea Philippi', 'Mk 8:27', {'note': '“Thou art the Christ.”'}), ('Capernaum', 'Mk 9:33')]},
  {'name': 'The last journey to Jerusalem', 'ref': 'Luke 9–19; John 11–12', 'ch': 'Matt 19-20; Mk 10; Lk 9-19; Jn 10-12', 'stops': [
    ('Capernaum', None, {'via': 1}), ('Samaria 2', 'Lk 9:52', {'label': 'A village of the Samaritans'}),
    (('Beyond Jordan', 35.66, 32.05), 'Mk 10:1', {'unc': 1, 'note': 'Perea.'}),
    ('Bethany 1', 'Jn 11:43', {'label': 'Bethany', 'note': 'Lazarus raised.'}),
    (('Ephraim', 35.30, 31.95), 'Jn 11:54', {'unc': 1, 'note': 'Near the wilderness; often placed at et-Taiyibeh.'}),
    ('Jericho 2', 'Lk 19:1', {'label': 'Jericho', 'note': 'Bartimaeus; Zacchaeus.'}),
    ('Bethany 1', 'Jn 12:1', {'label': 'Bethany', 'note': 'Mary anoints him.'}), ('Jerusalem', 'Mk 11:11')]}])

journey('holyweek', 'Holy Week in Jerusalem', 'NT', "From the entry into Jerusalem to the cross, the resurrection and the ascension. Sites inside the city follow tradition.", minw=0.06, routes=[{
    'name': 'Holy Week', 'ref': 'Matthew 21–28; John 12–20; Luke 24', 'ch': 'Matt 21-28; Mk 11-16; Lk 19-24; Jn 12-21', 'stops': [
    (('Bethany', 35.2614, 31.7714), 'Jn 12:1', {'conf': 3}),
    (('Bethphage', 35.2525, 31.7865), 'Matt 21:1', {'conf': 2, 'note': 'The colt brought.'}),
    (('The temple', 35.2354, 31.7781), 'Matt 21:12', {'conf': 3, 'note': 'The money changers driven out.'}),
    (('Mount of Olives', 35.2440, 31.7785), 'Matt 24:3', {'conf': 3, 'note': 'The sermon on the last things.'}),
    (('The upper room', 35.2290, 31.7716), 'Mk 14:15', {'conf': 1, 'note': 'Traditional site on Mount Zion.'}),
    (('Gethsemane', 35.2399, 31.7795), 'Matt 26:36', {'conf': 2}),
    (('High priest’s house', 35.2316, 31.7716), 'Jn 18:24', {'conf': 1, 'note': 'Caiaphas; Peter’s denial. Traditional site.'}),
    (('The praetorium', 35.2335, 31.7798), 'Jn 18:28', {'conf': 1, 'note': 'Before Pilate. Placed at the Antonia fortress; some prefer Herod’s palace.'}),
    (('Golgotha', 35.2296, 31.7785), 'Jn 19:17', {'conf': 2, 'note': 'The crucifixion and the garden tomb nearby (19:41). Church of the Holy Sepulchre.'}),
    (('Jerusalem', 35.2316, 31.7760), 'Lk 24:33', {'conf': 3, 'note': 'He appears to the eleven, as the two from Emmaus tell how he was known in the breaking of bread (Luke 24:13–35; Emmaus lay about seven miles off).'}),
    (('Bethany', 35.2614, 31.7714), 'Lk 24:50', {'conf': 3, 'note': 'The ascension (Acts 1:12: from the mount called Olivet).'})]}])

# ---------------------------------------------------------------- Paul
journey('paul', "Paul's journeys", 'NT', "His conversion and early years, three missionary journeys, and the voyage to Rome. Sea routes are drawn through open water and are approximate.", routes=[
  {'name': 'Conversion and early years', 'ref': 'Acts 9–12; Galatians 1', 'ch': 'Acts 9; Acts 11-12; Gal 1', 'stops': [
    ('Jerusalem', 'Acts 9:2'), ('Damascus', 'Acts 9:3', {'note': 'The light from heaven.'}),
    ('Arabia 2', 'Gal 1:17', {'label': 'Arabia', 'unc': 1}), ('Damascus', 'Gal 1:17', {'note': 'Let down the wall in a basket (Acts 9:25).'}),
    ('Jerusalem', 'Acts 9:26'), ('Caesarea', 'Acts 9:30'), ('Tarsus', 'Acts 9:30', {'note': 'His home city.'}),
    ('Antioch 1', 'Acts 11:26', {'label': 'Antioch', 'note': 'First called Christians.'}),
    ('Jerusalem', 'Acts 11:30', {'note': 'Famine relief.'}), ('Antioch 1', 'Acts 12:25', {'label': 'Antioch'})]},
  {'name': 'First journey', 'ref': 'Acts 13–14', 'ch': 'Acts 13-14', 'stops': [
    ('Antioch 1', 'Acts 13:1', {'label': 'Antioch'}), ('Seleucia', 'Acts 13:4'), ('Salamis', 'Acts 13:5'),
    ('Paphos', 'Acts 13:6', {'note': 'Elymas blinded; Sergius Paulus believes.'}), ('Perga', 'Acts 13:13', {'note': 'John Mark leaves.'}),
    ('Antioch 2', 'Acts 13:14', {'label': 'Antioch in Pisidia'}), ('Iconium', 'Acts 13:51'),
    ('Lystra', 'Acts 14:8', {'note': 'Called gods, then stoned.'}), ('Derbe', 'Acts 14:20'),
    ('Lystra', 'Acts 14:21', {'via': 1}), ('Iconium', None, {'via': 1}), ('Antioch 2', None, {'via': 1, 'label': 'Antioch in Pisidia'}),
    ('Attalia', 'Acts 14:25'), ('Antioch 1', 'Acts 14:26', {'label': 'Antioch'})]},
  {'name': 'Second journey', 'ref': 'Acts 15:36–18:22', 'ch': 'Acts 15-18', 'stops': [
    ('Antioch 1', 'Acts 15:36', {'label': 'Antioch'}), V('Tarsus'),
    ('Derbe', 'Acts 16:1'), ('Lystra', 'Acts 16:1', {'note': 'Timothy joins.'}), V('Iconium'), V('Antioch 2'), W(30.5, 39.8),
    ('Troas', 'Acts 16:8', {'note': 'The vision of the man of Macedonia.'}),
    ('Samothrace', 'Acts 16:11', {'label': 'Samothracia'}), ('Neapolis', 'Acts 16:11'),
    ('Philippi', 'Acts 16:12', {'note': 'Lydia; the jailer.'}), ('Amphipolis', 'Acts 17:1'), ('Apollonia', 'Acts 17:1'),
    ('Thessalonica', 'Acts 17:1'), ('Berea', 'Acts 17:10'),
    W(22.75, 40.3), W(23.55, 39.6), W(24.1, 39.0), W(24.75, 38.3), W(24.2, 37.7),
    ('Athens', 'Acts 17:15', {'note': 'Mars’ hill.'}), ('Corinth', 'Acts 18:1', {'note': 'Aquila and Priscilla; eighteen months.'}),
    ('Cenchreae', 'Acts 18:18', {'label': 'Cenchrea'}), W(24.0, 37.55),
    ('Ephesus', 'Acts 18:19'), W(28.0, 36.3), W(32.5, 34.3),
    ('Caesarea', 'Acts 18:22'), ('Jerusalem', 'Acts 18:22', {'note': 'He went up and saluted the church.', 'unc': 0}),
    ('Antioch 1', 'Acts 18:22', {'label': 'Antioch'})]},
  {'name': 'Third journey', 'ref': 'Acts 18:23–21:17', 'ch': 'Acts 18-21', 'stops': [
    ('Antioch 1', 'Acts 18:23', {'label': 'Antioch'}), V('Tarsus'), V('Derbe'), V('Lystra'), V('Iconium'),
    ('Antioch 2', 'Acts 18:23', {'label': 'Galatia and Phrygia', 'via': 1}),
    ('Ephesus', 'Acts 19:1', {'note': 'Two years; the riot (19:29).'}), ('Troas', '2 Cor 2:12', {'via': 1}),
    W(25.5, 40.3), ('Philippi', 'Acts 20:1', {'label': 'Macedonia'}), V('Thessalonica'), V('Berea'),
    ('Corinth', 'Acts 20:2', {'label': 'Greece', 'note': 'Three months; Romans written here.'}),
    ('Berea', None, {'via': 1}), ('Thessalonica', None, {'via': 1}),
    ('Philippi', 'Acts 20:6'), W(25.5, 40.3), ('Troas', 'Acts 20:6', {'note': 'Eutychus raised.'}), ('Assos', 'Acts 20:13'),
    ('Mitylene', 'Acts 20:14'), ('Chios', 'Acts 20:15'), ('Samos', 'Acts 20:15'), ('Trogyllium', 'Acts 20:15'),
    ('Miletus', 'Acts 20:15', {'note': 'Farewell to the Ephesian elders.'}), ('Cos', 'Acts 21:1', {'label': 'Coos'}),
    ('Rhodes 2', 'Acts 21:1', {'label': 'Rhodes'}), ('Patara', 'Acts 21:1'), W(33.0, 34.4),
    ('Tyre', 'Acts 21:3'), ('Ptolemais', 'Acts 21:7'), ('Caesarea', 'Acts 21:8', {'note': 'Agabus’ warning.'}),
    ('Jerusalem', 'Acts 21:17', {'note': 'Arrested in the temple (21:33).'})]},
  {'name': 'Voyage to Rome', 'ref': 'Acts 27–28', 'ch': 'Acts 23-28', 'stops': [
    ('Jerusalem', 'Acts 23:31', {'note': 'Taken by night toward Caesarea.', 'via': 1}),
    ('Caesarea', 'Acts 27:1', {'note': 'Two years in custody (24:27).'}), ('Sidon', 'Acts 27:3'),
    W(35.0, 35.75), W(33.2, 35.75), W(31.5, 36.05),
    ('Myra', 'Acts 27:5'), W(29.0, 36.15), W(28.0, 36.45), ('Cnidus', 'Acts 27:7'),
    ('Salmone', 'Acts 27:7'), W(26.0, 34.95), W(25.7, 34.85),
    ('Fair Havens', 'Acts 27:8'), ('Cauda', 'Acts 27:16', {'label': 'Clauda', 'note': 'Driven by the tempest Euroclydon.'}),
    ('Malta', 'Acts 28:1', {'label': 'Melita', 'note': 'Shipwrecked; the viper.'}), ('Syracuse', 'Acts 28:12'),
    ('Rhegium', 'Acts 28:13'), ('Puteoli', 'Acts 28:13'), ('Forum of Appius', 'Acts 28:15', {'label': 'Appii forum'}),
    ('Three Taverns', 'Acts 28:15'), ('Rome', 'Acts 28:16', {'note': 'Two whole years in his own hired house.'})]}])

# ---------------------------------------------------------------- Seven churches
journey('churches', 'The seven churches of Revelation', 'NT', "John on Patmos, and the letters to the churches of Asia in the order a messenger would travel the Roman road.", routes=[{
    'name': 'The seven churches', 'ref': 'Revelation 1–3', 'ch': 'Rev 1-3', 'stops': [
    ('Patmos', 'Rev 1:9'), ('Ephesus', 'Rev 2:1', {'note': 'Thou hast left thy first love.'}),
    ('Smyrna', 'Rev 2:8', {'note': 'Be thou faithful unto death.'}), ('Pergamum', 'Rev 2:12', {'label': 'Pergamos', 'note': 'Where Satan’s seat is.'}),
    ('Thyatira', 'Rev 2:18'), ('Sardis', 'Rev 3:1', {'note': 'A name that thou livest, and art dead.'}),
    ('Philadelphia', 'Rev 3:7', {'note': 'An open door.'}), ('Laodicea', 'Rev 3:14', {'note': 'Neither cold nor hot.'})]}])

for j in J:
    for r in j['routes']:
        for s in r['stops']:
            if s['n'] == '' : s.pop('n')
    j.pop('extra', None)
out = os.path.join(ROOT, 'maps', 'journeys.json')
json.dump(J, open(out, 'w'), ensure_ascii=False, separators=(',', ':'))
print(len(J), 'journeys', sum(len(j['routes']) for j in J), 'routes', os.path.getsize(out), 'bytes')
