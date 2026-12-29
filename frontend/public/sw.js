/* UwanjaOS service worker.
 *
 * One job: let the site open with no signal (a match at a rural ground), so the
 * match-day screen can still load and keep its queue. It never stores data
 * from the API: the match-day page keeps its own copy and its own queue.
 *
 *  - Pages: network first. The last page that loaded is kept and shown if the
 *    network is down or too slow.
 *  - /assets/*: file names carry a content hash, so a copy is kept for good.
 * Change VERSION to throw every old copy away.
 */
const VERSION = "v1";
const SHELL = `uwanjaos-shell-${VERSION}`;
const ASSETS = `uwanjaos-assets-${VERSION}`;
const SHELL_KEY = "/__shell";
const SLOW_MS = 5000;
const MAX_ASSETS = 80;

// On install, fetch the page and the files it uses, so the very first visit can
// already be reopened with no signal. A failure here never blocks the install.
async function precache() {
  try {
    const response = await fetch("/", { cache: "reload" });
    if (!response.ok || !response.headers.get("content-type")?.includes("text/html")) return;
    const html = await response.clone().text();
    await (await caches.open(SHELL)).put(SHELL_KEY, response);
    const assets = await caches.open(ASSETS);
    const urls = [...new Set([...html.matchAll(/(?:src|href)="(\/assets\/[^"]+)"/g)].map((m) => m[1]))];
    for (const extra of ["/uwanjaos_icon.png", "/favicon.svg"]) urls.push(extra);
    await Promise.all(urls.map((u) => assets.add(u).catch(() => {})));
  } catch {
    // offline during install: it will cache as the pages load
  }
}

self.addEventListener("install", (event) => {
  event.waitUntil(precache().then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    (async () => {
      for (const key of await caches.keys()) {
        if (key !== SHELL && key !== ASSETS) await caches.delete(key);
      }
      await self.clients.claim();
    })()
  );
});

async function page(request) {
  const cache = await caches.open(SHELL);
  const saved = await cache.match(SHELL_KEY, { ignoreVary: true });
  const live = fetch(request).then((response) => {
    // A server error (a sleeping host waking up) is no better than no network.
    if (!response.ok && saved && response.status >= 500) throw new Error("server error");
    if (response.ok && response.headers.get("content-type")?.includes("text/html")) {
      cache.put(SHELL_KEY, response.clone());
    }
    return response;
  });
  if (!saved) return live;
  // With a saved copy, give a slow connection a few seconds, then use the copy.
  const slow = new Promise((resolve) => setTimeout(() => resolve(saved), SLOW_MS));
  try {
    return await Promise.race([live, slow]);
  } catch {
    return saved;
  }
}

async function asset(request) {
  const cache = await caches.open(ASSETS);
  // ignoreVary: a module script asks slightly differently (Origin header) from
  // the fetch that stored it, and a hashed file never differs anyway.
  const hit = await cache.match(request, { ignoreVary: true });
  if (hit) return hit;
  const response = await fetch(request);
  if (response.ok) {
    cache.put(request, response.clone());
    const keys = await cache.keys();
    if (keys.length > MAX_ASSETS) await cache.delete(keys[0]);
  }
  return response;
}

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;
  if (/^\/(api|_allauth|admin|media|static)\//.test(url.pathname)) return;
  if (request.mode === "navigate") {
    event.respondWith(page(request));
  } else if (url.pathname.startsWith("/assets/") || url.pathname === "/uwanjaos_icon.png") {
    event.respondWith(asset(request));
  }
});
