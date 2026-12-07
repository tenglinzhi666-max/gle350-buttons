/* 离线缓存
   说明     : 30 段讲解音频（audio/*.mp3，共约 6MB）不进首屏预取，
              听过的会自动缓存；也可以在「核对」页点一次按钮全部下载
   install  : 只缓存界面骨架，首次打开要快
   activate : 后台静默预取 14 张实拍图，取完就彻底离线可用
   fetch    : 缓存优先，命中不到再联网，并把结果写回缓存 */
const V = 'gle350-v4';
const SHELL = ['./', './index.html', './data.js', './narration.js', './manifest.webmanifest', './icon.svg'];
const PHOTOS = ['01-climate','02-console','03-key','04-wl','05-wr','06-stalk','07-gear',
  '08-door','09-doorp','10-roof','11-rearac','12-light','13-trunk','14-misc']
  .map(n => './img/' + n + '.jpg');

self.addEventListener('install', e => {
  e.waitUntil(caches.open(V).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter(k => k !== V).map(k => caches.delete(k)));
    await self.clients.claim();
    const c = await caches.open(V);
    for (const p of PHOTOS) { try { await c.add(p); } catch (_) {} }
  })());
});

self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET' || new URL(e.request.url).origin !== location.origin) return;
  e.respondWith((async () => {
    const hit = await caches.match(e.request);
    if (hit) return hit;
    try {
      const res = await fetch(e.request);
      const copy = res.clone();
      caches.open(V).then(c => c.put(e.request, copy)).catch(() => {});
      return res;
    } catch (_) {
      return (await caches.match('./index.html')) || Response.error();
    }
  })());
});
