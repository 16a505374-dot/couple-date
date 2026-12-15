/* 우리 둘이 데이트 — 서비스워커
   같은 출처(GitHub Pages) 자원은 항상 네트워크 우선 → 새 버전이 바로 반영되고,
   오프라인일 때만 캐시를 쓴다. Supabase·CDN 등 외부 요청은 그대로 통과시킨다. */
var CACHE = 'couple-date-v53';
var ASSETS = [
  './', 'index.html', 'style.css', 'app.js', 'stickers.js', 'korea-map.js', 'city-guides.js',
  'manifest.json', 'icon-192.png', 'icon-512.png', 'icon-512-opaque.png', 'apple-touch-icon.png', 'favicon-32.png',
  'assets/avatar-bear.png', 'assets/avatar-rabbit.png',
  'assets/bomb-bear.png', 'assets/bomb-witch.png',
  'assets/pang-icon.png',
  'assets/tile-0.png', 'assets/tile-1.png', 'assets/tile-2.png',
  'assets/tile-3.png', 'assets/tile-4.png', 'assets/tile-5.png'
];

self.addEventListener('install', function (e) {
  e.waitUntil(
    caches.open(CACHE).then(function (c) {
      return Promise.all(ASSETS.map(function (u) {
        return c.add(new Request(u, { cache: 'reload' })).catch(function () {});
      }));
    }).then(function () { return self.skipWaiting(); })
  );
});

self.addEventListener('activate', function (e) {
  e.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(keys.filter(function (k) { return k !== CACHE; }).map(function (k) { return caches.delete(k); }));
    }).then(function () { return self.clients.claim(); })
  );
});

self.addEventListener('fetch', function (e) {
  var req = e.request;
  if (req.method !== 'GET') return;
  var url;
  try { url = new URL(req.url); } catch (err) { return; }
  if (url.origin !== self.location.origin) return; /* Supabase/CDN은 그대로 */

  e.respondWith(
    fetch(new Request(req, { cache: 'no-store' })).then(function (res) {
      if (res && res.status === 200) {
        var copy = res.clone();
        caches.open(CACHE).then(function (c) { c.put(req, copy); });
      }
      return res;
    }).catch(function () {
      /* 오프라인 — ?v=46 같은 버전 꼬리표가 붙은 요청도 프리캐시된 같은 파일로 응답한다 */
      return caches.match(req, { ignoreSearch: true }).then(function (hit) {
        return hit || (req.mode === 'navigate' ? caches.match('index.html') : Response.error());
      });
    })
  );
});

/* ══════════ 잠금화면 푸시 알림 ══════════ */
self.addEventListener('push', function (e) {
  var data = {};
  try {
    data = e.data ? e.data.json() : {};
  } catch (err) {
    try { data = { body: e.data ? e.data.text() : '' }; } catch (err2) { data = {}; }
  }
  var title = data.title || '토끼와 흑곰';
  var options = {
    body: data.body || '새로운 톡이 도착했어요',
    icon: 'icon-192.png',
    badge: 'icon-192.png',
    tag: data.tag || 'couple-chat',
    renotify: true,
    data: { url: data.url || './' }
  };
  e.waitUntil(self.registration.showNotification(title, options));
});

self.addEventListener('notificationclick', function (e) {
  e.notification.close();
  var target = (e.notification.data && e.notification.data.url) || './';
  e.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(function (list) {
      for (var i = 0; i < list.length; i++) {
        if (list[i].url.indexOf(self.location.origin) === 0) {
          if ('focus' in list[i]) return list[i].focus();
        }
      }
      if (self.clients.openWindow) return self.clients.openWindow(target);
    })
  );
});
