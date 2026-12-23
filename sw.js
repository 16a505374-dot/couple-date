/* 우리 둘이 데이트 — 서비스워커
   같은 출처(GitHub Pages) 자원은 항상 네트워크 우선 → 새 버전이 바로 반영되고,
   오프라인일 때만 캐시를 쓴다. Supabase·CDN 등 외부 요청은 그대로 통과시킨다. */
var CACHE = 'couple-date-v74';
/* 홈 화면 아이콘 숫자 배지(v55) — 서비스워커에는 localStorage 가 없으므로
   안 읽은 개수 카운터를 Cache Storage 에 적어 둔다. 앱(app.js)도 같은 캐시를
   읽고 써서, 앱을 열었을 때 실제 안 읽은 개수로 숫자를 맞춘다. */
var BADGE_CACHE = 'couple-badge-v1';
var BADGE_KEY = './__badge';
var ASSETS = [
  './', 'index.html', 'style.css', 'app.js', 'stickers.js', 'korea-map.js', 'city-guides.js', 'spell.js', 'magnet-stores.js',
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
      /* couple-badge-v1 은 배지 카운터라 지우면 안 된다 (버전이 올라가도 숫자 유지) */
      return Promise.all(keys.filter(function (k) { return k !== CACHE && k !== BADGE_CACHE; }).map(function (k) { return caches.delete(k); }));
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

/* ══════════ 홈 화면 아이콘 숫자 배지 (v55) ══════════
   iOS 16.4+ / 안드로이드 크롬은 앱 아이콘에 빨간 숫자를 띄울 수 있다.
   앱이 꺼져 있어도 push 가 올 때마다 카운터를 +1 해서 숫자를 올리고,
   앱을 열면 app.js 가 실제 안 읽은 개수(톡 + 피드 새 글)로 다시 맞춘다. */
function badgeSupported() {
  return !!badgeApi();
}
/* v55 — WebKit 공식 예제가 쓰는 self.navigator.setAppBadge 를 먼저, 실패하거나 없으면
   self.registration.setAppBadge 로 넘어간다. (일부 iOS 에서 registration 쪽이 조용히
   무시되거나 navigator 쪽만 동작하는 경우가 있어 둘 다 시도한다.) */
function badgeApi() {
  try {
    var nav = (typeof self.navigator !== 'undefined' && self.navigator) ? self.navigator : null;
    var reg = (typeof self.registration !== 'undefined' && self.registration) ? self.registration : null;
    var navOk = !!(nav && typeof nav.setAppBadge === 'function');
    var regOk = !!(reg && typeof reg.setAppBadge === 'function');
    if (!navOk && !regOk) return null;
    function viaNav(n) {
      if (n > 0) return nav.setAppBadge(n);
      return typeof nav.clearAppBadge === 'function' ? nav.clearAppBadge() : nav.setAppBadge(0);
    }
    function viaReg(n) {
      if (n > 0) return reg.setAppBadge(n);
      return typeof reg.clearAppBadge === 'function' ? reg.clearAppBadge() : reg.setAppBadge(0);
    }
    /* promise 를 돌려주지 않는 구현도 있으니 반환값은 있는 경우에만 기다린다.
       던지거나 거절(reject)하면 다음 방법으로 한 번 더 시도한다. */
    function run(n, first, second) {
      var out;
      try { out = first(n); }
      catch (err) { return second ? run(n, second, null) : Promise.resolve(); }
      if (out && typeof out.catch === 'function') {
        return out.catch(function () { return second ? run(n, second, null) : undefined; });
      }
      return Promise.resolve(out);
    }
    return {
      set: function (n) { return run(n, navOk ? viaNav : viaReg, navOk && regOk ? viaReg : null); },
      clear: function () { return run(0, navOk ? viaNav : viaReg, navOk && regOk ? viaReg : null); }
    };
  } catch (err) {}
  return null;
}
async function badgeRead() {
  try {
    var c = await caches.open(BADGE_CACHE);
    var r = await c.match(BADGE_KEY);
    if (!r) return 0;
    var n = Number(await r.text());
    return isFinite(n) && n > 0 ? Math.floor(n) : 0;
  } catch (err) { return 0; }
}
async function badgeWrite(n) {
  try {
    var c = await caches.open(BADGE_CACHE);
    await c.put(BADGE_KEY, new Response(String(n), { headers: { 'Content-Type': 'text/plain' } }));
  } catch (err) {}
}
/* 카운터를 저장하고 아이콘 숫자를 0(지움) 또는 n 으로 맞춘다. 지원하지 않는 브라우저는 조용히 넘어간다. */
async function badgeApply(n) {
  n = Math.max(0, Math.min(99, Math.floor(Number(n) || 0)));
  await badgeWrite(n);
  var api = badgeApi();
  if (!api) return n;
  try {
    if (n > 0) await api.set(n);
    else await api.clear();
  } catch (err) {}
  return n;
}
/* 푸시가 한꺼번에 여러 개 와도 읽기→+1→쓰기가 겹치지 않게 줄을 세운다 */
var badgeChain = Promise.resolve();
function badgeQueued(fn) {
  var run = function () {
    try { return Promise.resolve(fn()); } catch (err) { return Promise.resolve(0); }
  };
  badgeChain = badgeChain.then(run, run).catch(function () {});
  return badgeChain;
}

/* ══════════ 잠금화면 푸시 알림 ══════════ */
var lastPush = { tag: '', at: 0 };
self.addEventListener('push', function (e) {
  var data = {};
  try {
    data = e.data ? e.data.json() : {};
  } catch (err) {
    try { data = { body: e.data ? e.data.text() : '' }; } catch (err2) { data = {}; }
  }
  var title = data.title || '토끼와 흑곰';
  /* v60 — tag 로 항상 같은 칸을 덮어쓴다(잠금화면에 알림이 쌓이지 않게).
     같은 tag 의 푸시가 3초 안에 또 오면 renotify 를 끄서, 연달아 온 톡이
     진동·소리를 여러 번 울리지 않고 내용만 갱신되게 한다. */
  var tag = data.tag || 'couple-chat';
  var now = Date.now();
  var burst = (lastPush.tag === tag) && (now - lastPush.at < 3000);
  lastPush = { tag: tag, at: now };
  var options = {
    body: data.body || '새로운 톡이 도착했어요',
    icon: 'icon-192.png',
    badge: 'icon-192.png',
    tag: tag,
    renotify: !burst,
    data: { url: data.url || './' }
  };
  /* 보낸 쪽이 개수를 알려 주면(badge_count) 그 값을, 아니면 지금까지 쌓인 숫자에 +1 */
  var count = (typeof data.badge_count === 'number' && data.badge_count >= 0)
    ? badgeQueued(function () { return badgeApply(data.badge_count); })
    : badgeQueued(function () {
        return badgeRead().then(function (n) { return badgeApply(n + 1); });
      });
  e.waitUntil(Promise.all([
    count.catch(function () {}),
    self.registration.showNotification(title, options)
  ]));
});

self.addEventListener('notificationclick', function (e) {
  e.notification.close();
  var target = (e.notification.data && e.notification.data.url) || './';
  e.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(function (list) {
      var hit = null;
      for (var i = 0; i < list.length; i++) {
        if (list[i].url.indexOf(self.location.origin) === 0) { hit = list[i]; break; }
      }
      /* 앱이 이미 떠 있으면 그 창을 앞으로 올리고, 화면이 실제 안 읽은 개수로
         배지를 다시 맞추게 한다 (앱이 없으면 새 창을 열고 그 화면이 맞춘다).
         알림을 눌렀다고 무조건 0 으로 지우지는 않는다 — 눌러서 열어도 톡을
         아직 안 읽었을 수 있기 때문. */
      var focused = hit && 'focus' in hit ? hit.focus() : Promise.resolve();
      return focused.then(function () {
        if (hit) {
          if (hit.postMessage) hit.postMessage({ type: 'badge-sync' });
          return;
        }
        if (self.clients.openWindow) return self.clients.openWindow(target);
      });
    })
  );
});

/* 앱(app.js)이 보내는 배지 요청 — 창에서 직접 setAppBadge 를 못 쓰는 환경의 대비책 */
self.addEventListener('message', function (e) {
  var d = (e && e.data) || {};
  if (d.type === 'badge-set' || d.type === 'badge-sync') {
    var n = Number(d.count);
    e.waitUntil(badgeQueued(function () {
      return badgeApply(isFinite(n) && n > 0 ? n : 0);
    }).catch(function () {}));
  }
});
