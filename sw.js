// Keeps the app working with no connection.
// The app itself and its dictionary are kept up front; each Bible version is kept in its own cache ("bible-kjv", ...),
// filled as chapters are read or when the version is downloaded from the Bibles panel.
const SHELL = "shell-v13";
// When a version's books change (Strong's numbers added to WEB, BSB and ASV in data version 2), the copies
// already kept on a device are fetched again once, so downloaded versions get the change too.
const DATA = {web: 2, bsb: 3, asv: 3};   // bump a version when its book files change; kept copies are fetched again
const SHELL_FILES = ["./", "index.html", "manifest.webmanifest", "data/books.json", "data/apocbooks.json", "data/versions.json", "data/strongs.json", "data/commentaries.json", "data/harmony.json",
  "icons/icon-192.png", "icons/icon-512.png", "icons/apple-touch-icon.png",
  "fonts/tex-gyre-schola-400.woff2", "fonts/tex-gyre-schola-400italic.woff2", "fonts/tex-gyre-schola-700.woff2", "fonts/tex-gyre-schola-700italic.woff2"];

self.addEventListener("install", e => { e.waitUntil(caches.open(SHELL).then(c => c.addAll(SHELL_FILES)).then(() => self.skipWaiting())); });
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k.startsWith("shell-") && k !== SHELL).map(k => caches.delete(k)))).then(() => self.clients.claim()));
  e.waitUntil(refreshData());
});

async function refreshData(){
  for (const [id, ver] of Object.entries(DATA)) {
    if (!(await caches.has("bible-" + id))) continue;
    const c = await caches.open("bible-" + id), mark = new Request("data-version");
    const have = await c.match(mark).then(r => r ? r.text() : "1").catch(() => "1");
    if (+have >= ver) continue;
    let ok = true;
    for (const req of await c.keys()) {
      if (req.url.endsWith("/data-version")) continue;
      try { const res = await fetch(req.url, {cache: "reload"}); if (res.ok) await c.put(req, res); else ok = false; } catch { ok = false; }
    }
    if (ok) await c.put(mark, new Response(String(ver)));   // offline part-way: try again next time
  }
}

const put = (cache, req, res) => { if (res.ok || res.type === "opaque") caches.open(cache).then(c => c.put(req, res)); };

self.addEventListener("fetch", e => {
  const req = e.request; if (req.method !== "GET") return;
  const url = new URL(req.url);
  // Google fonts for the menus: keep the first copy
  if (url.hostname === "fonts.googleapis.com" || url.hostname === "fonts.gstatic.com") {
    e.respondWith(caches.match(req).then(hit => hit || fetch(req).then(res => { put("fonts-v1", req, res.clone()); return res; })));
    return;
  }
  if (url.origin !== location.origin) return;
  const cm = url.pathname.match(/\/data\/cmt\/([a-z0-9]{2,24})\/p\d{1,3}\.json$/);
  if (cm) {   // a book of a built-in commentary: kept once read or downloaded
    e.respondWith(caches.match(req, {ignoreSearch: true}).then(hit => hit || fetch(req).then(res => { put("cmt-" + cm[1], req, res.clone()); return res; })));
    return;
  }
  if (/\/data\/(gram|lexs|thayer)\/p\d{1,2}\.json$|\/data\/(morph|gram|lexs|thayer|mounce|paras|heads|quotes\d*|maps\/base|maps\/places)\.json$/.test(url.pathname)) {   // lexicon and grammar: kept once looked at
    e.respondWith(caches.match(req, {ignoreSearch: true}).then(hit => hit || fetch(req).then(res => { put("step-v1", req, res.clone()); return res; })));
    return;
  }
  const m = url.pathname.match(/\/data\/([a-z0-9]{2,8})\/\d{1,2}\.json$/);
  if (m) {   // a book of a version: from this device if it's here, else fetch it and keep it
    e.respondWith(caches.match(req, {ignoreSearch: true}).then(hit => hit || fetch(req).then(res => { put("bible-" + m[1], req, res.clone()); return res; })));
    return;
  }
  if (req.mode === "navigate" || url.pathname.endsWith("/index.html")) {   // the app: newest when online, the kept copy when not
    e.respondWith(fetch(req).then(res => { put(SHELL, "index.html", res.clone()); return res; }).catch(() => caches.match("index.html")));
    return;
  }
  // everything else of ours: the kept copy, refreshed in the background
  e.respondWith(caches.match(req, {ignoreSearch: true}).then(hit => {
    const net = fetch(req).then(res => { if (res.ok) put(SHELL, req, res.clone()); return res; });
    return hit ? (net.catch(() => {}), hit) : net;
  }));
});
