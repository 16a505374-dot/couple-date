#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""「토끼와 흑곰」 v54 자체 점검 — 홈 화면 아이콘 숫자 배지(setAppBadge).

실제 app.js · sw.js 코드를 quickjs 로 그대로 돌려서 확인한다.

검사 항목
  1) 버전 — index.html 의 모든 자원이 ?v=54 · sw.js CACHE 'couple-date-v54' · ?v=53 잔여 0
  2) app.js 배지 계산 — 상대 톡 + 피드 새 글, 내가 보낸 것은 안 셈, 읽으면 0, 99 상한
  3) 피드 첫 실행 — v54 이전 사진이 배지로 뜨지 않게 기준선을 잡는다(initFeedSeen)
  4) 미지원 브라우저 — setAppBadge 없는 사파리 탭·구형 iOS 에서 예외 없이 조용히 넘어감
  5) sw.js push — 앱이 꺼져 있어도 push 마다 카운터 +1, badge_count 가 오면 그 값을 씀
  6) sw.js notificationclick — 앱 창이 있으면 포커스 + badge-sync 요청, 없으면 새 창
  7) 배선 — 캐시 이름·키가 app.js/sw.js 에서 같고, activate 가 배지 카운터를 지우지 않음
  8) 회귀 — v48~v53 기능 표식(스와이프 답장·작성자 칩·복권·약속 시간·90개 도시 가이드)이 그대로

실행: python3 test/v54-logic-sim.py
"""
import os
import re
import sys

import quickjs

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
app = open(os.path.join(ROOT, 'app.js'), encoding='utf-8').read()
html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
sw = open(os.path.join(ROOT, 'sw.js'), encoding='utf-8').read()

fails = []
checks = 0


def ok(cond, label, extra=''):
    global checks
    checks += 1
    if not cond:
        fails.append(label + ((' — ' + str(extra)) if extra else ''))


def fn(name, src=app, indent='  '):
    """`  function name(...) { ... }` 를 중괄호 세기로 정확히 잘라 낸다.
    `async function` 이면 async 까지 함께 가져와야 문법이 맞는다."""
    try:
        start = src.index(indent + 'function ' + name + '(')
    except ValueError:
        start = src.index(indent + 'async function ' + name + '(')
    if src[max(0, start - 6):start] == 'async ':
        start -= 6
    i = src.index('{', start)
    depth = 0
    for j in range(i, len(src)):
        if src[j] == '{':
            depth += 1
        elif src[j] == '}':
            depth -= 1
            if depth == 0:
                return src[start:j + 1]
    raise AssertionError('unbalanced: ' + name)


def drain(ctx, limit=400):
    for _ in range(limit):
        if not ctx.execute_pending_job():
            return


# ── 1) 버전 ──────────────────────────────────────────────────────────────────
vers = re.findall(r'\?v=(\d+)', html)
ok(vers and set(vers) == {'54'}, 'index.html 자원 버전이 전부 ?v=54 가 아니다', sorted(set(vers)))
ok(vers.count('54') >= 13, 'index.html ?v=54 개수가 모자란다', len(vers))
ok('?v=53' not in html, 'index.html 에 ?v=53 이 남아 있다')
ok("var CACHE = 'couple-date-v54';" in sw, 'sw.js CACHE 가 couple-date-v54 가 아니다')

# ── 2~4) app.js 배지 계산 ────────────────────────────────────────────────────
badge_start = app.index("  var BADGE_CACHE = 'couple-badge-v1';")
badge_end = app.index("  /* ── 읽음 표시 (카카톡식", badge_start) if "  /* ── 읽음 표시 (카카톡식" in app \
    else app.index("  /* ── 읽음 표시 (카톡식", badge_start)
badge_src = app[badge_start:badge_end]
ok('function syncAppBadge(' in badge_src, 'syncAppBadge 함수가 없다')
ok("if (!appBadgeSupported()) return;" in badge_src, '배지 미지원 브라우저 가드가 없다')
ok("typeof navigator.setAppBadge !== 'function'" in badge_src and
   "typeof navigator.clearAppBadge === 'function'" in badge_src,
   'setAppBadge/clearAppBadge 지원 여부를 각각 확인하지 않는다')
ok('BADGE_MAX = 99' in badge_src, '배지 99 상한이 없다')

HARNESS_APP = r"""
/* ── 최소 스텁 ───────────────────────────────────────────── */
var __ls = {};
var localStorage = {
  getItem: function (k) { return Object.prototype.hasOwnProperty.call(__ls, k) ? __ls[k] : null; },
  setItem: function (k, v) { __ls[k] = String(v); },
  removeItem: function (k) { delete __ls[k]; }
};
var __badges = [];
var navigator = {
  setAppBadge: function (n) { __badges.push(n); return Promise.resolve(); },
  clearAppBadge: function () { __badges.push(0); return Promise.resolve(); }
};
function Response(body) { this.body = String(body); }
var __cachePut = [];
var caches = {
  open: function (name) {
    var store = { name: name, put: function (k, res) { __cachePut.push([name, k, res.body]); return Promise.resolve(); } };
    return { then: function (cb) { cb(store); return { catch: function () {} }; } };
  }
};
var S = { code: '', me: 'a', msgs: [], feed: [] };
var BADGE_CACHE = 'couple-badge-v1';
function __reset(code, me) {
  S.code = code; S.me = me; S.msgs = []; S.feed = [];
  __ls = {}; __badges = []; __cachePut = [];
  lastBadgeApplied = -1;
}
"""

APP_CODE = HARNESS_APP + '\n' + fn('seenKey') + '\n' + fn('getSeenId') + '\n' + badge_src

ctx = quickjs.Context()
ctx.eval(APP_CODE)

# 지원 브라우저: 상대 톡 2개 안 읽음 → 2
ctx.eval("""
__reset('room1', 'a');
S.msgs = [{id: 1, sender: 'b'}, {id: 2, sender: 'a'}, {id: 3, sender: 'b'}];
syncAppBadge(true);
""")
drain(ctx)
ok(ctx.eval('JSON.stringify(__badges)') == '[2]', '안 읽은 상대 톡 2개인데 배지가 2가 아니다',
   ctx.eval('JSON.stringify(__badges)'))
ok(ctx.eval('__cachePut.length > 0 && __cachePut[__cachePut.length - 1][2] === "2"'),
   '서비스워커와 공유할 배지 카운터 캐시에 2가 안 적혔다', ctx.eval('JSON.stringify(__cachePut)'))

# 읽으면 0 (clearAppBadge)
ctx.eval("""
__ls['cd_seen_room1_a'] = '3';
syncAppBadge(true);
""")
drain(ctx)
ok(ctx.eval('__badges[__badges.length - 1]') == 0, '톡을 다 읽었는데 배지가 안 지워졌다',
   ctx.eval('JSON.stringify(__badges)'))

# 내가 보낸 톡은 세지 않는다
ctx.eval("""
__reset('room1', 'a');
S.msgs = [{id: 4, sender: 'a'}, {id: 5, sender: 'a'}];
syncAppBadge(true);
""")
drain(ctx)
ok(ctx.eval('__badges[__badges.length - 1]') == 0, '내가 보낸 톡이 배지로 세어졌다')

# 피드 첫 실행 — 지난 사진은 배지로 뜨지 않고, 그 뒤 새 글만 센다
ctx.eval("""
__reset('room1', 'a');
S.feed = [{id: 7, sender: 'b'}, {id: 8, sender: 'b'}, {id: 9, sender: 'a'}];
initFeedSeen();
syncAppBadge(true);
""")
drain(ctx)
ok(ctx.eval("__ls['cd_feed_seen_room1_a']") == '8', '피드 기준선이 상대의 마지막 사진(8)이 아니다',
   ctx.eval("String(__ls['cd_feed_seen_room1_a'])"))
ok(ctx.eval('__badges[__badges.length - 1]') == 0, '첫 실행에서 지난 사진이 배지로 떴다',
   ctx.eval('JSON.stringify(__badges)'))

ctx.eval("""
S.feed.push({id: 10, sender: 'b'});
syncAppBadge(true);
""")
drain(ctx)
ok(ctx.eval('__badges[__badges.length - 1]') == 1, '상대 새 사진 1장인데 배지가 1이 아니다',
   ctx.eval('JSON.stringify(__badges)'))

# 톡 1 + 새 글 1 = 2 → 피드를 보면 1 로 줄고, 톡을 읽으면 0
ctx.eval("""
S.msgs = [{id: 11, sender: 'b'}];
syncAppBadge(true);
""")
drain(ctx)
ok(ctx.eval('__badges[__badges.length - 1]') == 2, '톡+피드 합산이 2가 아니다',
   ctx.eval('JSON.stringify(__badges)'))
ctx.eval("markFeedSeen();")
drain(ctx)
ok(ctx.eval('__badges[__badges.length - 1]') == 1, '피드를 보고도 배지가 톡 1로 줄지 않았다',
   ctx.eval('JSON.stringify(__badges)'))
ctx.eval("__ls['cd_seen_room1_a'] = '11'; syncAppBadge(true);")
drain(ctx)
ok(ctx.eval('__badges[__badges.length - 1]') == 0, '톡까지 읽었는데 배지가 0이 아니다')

# 99 상한
ctx.eval("""
__reset('room1', 'a');
var many = [];
for (var i = 1; i <= 150; i++) many.push({id: i, sender: 'b'});
S.msgs = many;
syncAppBadge(true);
""")
drain(ctx)
ok(ctx.eval('__badges[__badges.length - 1]') == 99, '배지가 99 에서 멈추지 않는다',
   ctx.eval('JSON.stringify(__badges)'))

# 방에 들어가기 전(S.code 없음)에는 아무것도 건드리지 않는다
ctx.eval("__reset('', 'a'); syncAppBadge(true);")
drain(ctx)
ok(ctx.eval('__badges.length') == 0, '방에 들어가기 전에 아이콘 배지를 건드렸다')

# 4) 미지원 브라우저 — 예외 없이 조용히, 캐시 카운터만 맞춘다
ctx.eval("""
__reset('room1', 'a');
navigator = {};
S.msgs = [{id: 1, sender: 'b'}];
var __threw = false;
try { syncAppBadge(true); } catch (e) { __threw = true; }
""")
drain(ctx)
ok(ctx.eval('__threw') is False, 'setAppBadge 가 없는 브라우저에서 예외가 났다')
ok(ctx.eval('__cachePut.length > 0'), '미지원 브라우저에서 카운터 캐시도 안 적혔다')

# setAppBadge 가 거부(reject)해도 앱은 멈추지 않는다
ctx.eval("""
navigator = { setAppBadge: function () { return Promise.reject(new Error('denied')); },
              clearAppBadge: function () { return Promise.reject(new Error('denied')); } };
var __threw2 = false;
try { syncAppBadge(true); } catch (e) { __threw2 = true; }
""")
drain(ctx)
ok(ctx.eval('__threw2') is False, '알림 권한이 없어 setAppBadge 가 거부되면 예외가 났다')

# ── 5~6) sw.js push 카운터 ───────────────────────────────────────────────────
sw_start = sw.index('/* ══════════ 홈 화면 아이콘 숫자 배지 (v54)')
sw_badge = sw[sw_start:]

SW_HARNESS = r"""
var self = {
  __handlers: {},
  __notifs: [],
  __waits: [],
  addEventListener: function (t, fn) { (self.__handlers[t] = self.__handlers[t] || []).push(fn); },
  skipWaiting: function () { return Promise.resolve(); },
  registration: {
    __badges: [],
    setAppBadge: function (n) { self.registration.__badges.push(n); return Promise.resolve(); },
    clearAppBadge: function () { self.registration.__badges.push(0); return Promise.resolve(); },
    showNotification: function (t, o) { self.__notifs.push([t, o]); return Promise.resolve(); }
  },
  clients: {
    __opened: [],
    __focused: 0,
    __messages: [],
    matchAll: function () { return Promise.resolve(self.clients.__list || []); },
    openWindow: function (u) { self.clients.__opened.push(u); return Promise.resolve(); }
  },
  location: { origin: 'https://16a505374-dot.github.io' }
};
function Response(body) { this.body = String(body); }
Response.prototype.text = function () { return Promise.resolve(this.body); };
var CACHE = 'couple-date-v54';
var BADGE_CACHE = 'couple-badge-v1';
var BADGE_KEY = './__badge';
var __store = {};
var caches = {
  open: function (name) {
    __store[name] = __store[name] || {};
    var st = __store[name];
    return Promise.resolve({
      match: function (k) { return Promise.resolve(st[k] === undefined ? undefined : new Response(st[k])); },
      put: function (k, res) { st[k] = res.body; return Promise.resolve(); },
      add: function () { return Promise.resolve(); },
      keys: function () { return Promise.resolve(Object.keys(st)); }
    });
  },
  keys: function () { return Promise.resolve(Object.keys(__store)); },
  delete: function (k) { delete __store[k]; return Promise.resolve(true); },
  match: function () { return Promise.resolve(undefined); }
};
function __push(data) {
  var ev = {
    data: data === null ? null : { json: function () { return data; }, text: function () { return 'x'; } },
    waitUntil: function (p) { self.__waits.push(p); }
  };
  var hs = self.__handlers['push'] || [];
  for (var i = 0; i < hs.length; i++) hs[i](ev);
}
function __click(hasClient) {
  self.clients.__list = hasClient ? [{
    url: 'https://16a505374-dot.github.io/couple-date/',
    focus: function () { self.clients.__focused++; return Promise.resolve(); },
    postMessage: function (m) { self.clients.__messages.push(m); }
  }] : [];
  var ev = {
    notification: { close: function () {}, data: { url: './' } },
    waitUntil: function (p) { self.__waits.push(p); }
  };
  var hs = self.__handlers['notificationclick'] || [];
  for (var i = 0; i < hs.length; i++) hs[i](ev);
}
"""

ctx2 = quickjs.Context()
ctx2.eval(SW_HARNESS + '\n' + fn('badgeSupported', sw_badge, indent='') + '\n'
          + fn('badgeApi', sw_badge, indent='') + '\n'
          + fn('badgeRead', sw_badge, indent='') + '\n'
          + fn('badgeWrite', sw_badge, indent='') + '\n'
          + fn('badgeApply', sw_badge, indent='') + '\n'
          + sw_badge[sw_badge.index('/* 푸시가 한꺼번에'):sw_badge.index("/* ══════════ 잠금화면 푸시 알림")] + '\n'
          + sw_badge[sw_badge.index("self.addEventListener('push'"):])

# 앱이 꺼진 상태로 push 3번 → 1, 2, 3
ctx2.eval('__push(null);')
drain(ctx2)
ctx2.eval('__push(null);')
drain(ctx2)
ctx2.eval('__push({title: "은지 · 토끼와 흑곰", body: "안녕"});')
drain(ctx2)
ok(ctx2.eval('JSON.stringify(self.registration.__badges)') == '[1,2,3]',
   'push 마다 카운터가 1·2·3 으로 안 올라간다', ctx2.eval('JSON.stringify(self.registration.__badges)'))
ok(ctx2.eval('self.__notifs.length') == 3, 'push 마다 알림이 안 떴다', ctx2.eval('self.__notifs.length'))
ok(ctx2.eval("(__store['couple-badge-v1'] || {})['./__badge']") == '3',
   '서비스워커 카운터 캐시가 3이 아니다', ctx2.eval('JSON.stringify(__store)'))

# badge_count 가 실려 오면 그 값을 그대로
ctx2.eval('__push({badge_count: 7});')
drain(ctx2)
ok(ctx2.eval('self.registration.__badges[self.registration.__badges.length - 1]') == 7,
   'badge_count 7 을 안 썼다', ctx2.eval('JSON.stringify(self.registration.__badges)'))

# 0 으로 초기화
ctx2.eval('badgeApply(0);')
drain(ctx2)
ok(ctx2.eval('self.registration.__badges[self.registration.__badges.length - 1]') == 0,
   'badgeApply(0) 이 배지를 안 지웠다')

# 6) notificationclick — 앱 창이 있으면 포커스 + badge-sync, 없으면 새 창
ctx2.eval('__click(true);')
drain(ctx2)
ok(ctx2.eval('self.clients.__focused') == 1, '알림을 눌러도 앱 창이 앞으로 안 온다')
ok(ctx2.eval("JSON.stringify(self.clients.__messages)") == '[{"type":"badge-sync"}]',
   '앱에 badge-sync 를 안 보냈다', ctx2.eval('JSON.stringify(self.clients.__messages)'))
ctx2.eval('__click(false);')
drain(ctx2)
ok(ctx2.eval('self.clients.__opened.length') == 1, '앱이 없을 때 새 창이 안 열렸다',
   ctx2.eval('JSON.stringify(self.clients.__opened)'))

# 배지 미지원 SW 에서도 push/click 이 예외 없이 지나간다
ctx3 = quickjs.Context()
ctx3.eval(SW_HARNESS + '\n' +
          fn('badgeSupported', sw_badge, indent='') + '\n' +
          fn('badgeApi', sw_badge, indent='') + '\n' +
          fn('badgeRead', sw_badge, indent='') + '\n' +
          fn('badgeWrite', sw_badge, indent='') + '\n' +
          fn('badgeApply', sw_badge, indent='') + '\n' +
          sw_badge[sw_badge.index('/* 푸시가 한꺼번에'):sw_badge.index("/* ══════════ 잠금화면 푸시 알림")] + '\n' +
          sw_badge[sw_badge.index("self.addEventListener('push'"):] +
          '\ndelete self.registration.setAppBadge; delete self.registration.clearAppBadge;')
ctx3.eval('__push(null); __click(false);')
drain(ctx3)
ok(ctx3.eval('self.__notifs.length') == 1 and ctx3.eval('self.clients.__opened.length') == 1,
   '배지 미지원 SW 에서 push/click 이 안 돌았다')

# iOS 16.4 — 서비스워커 등록 객체에 setAppBadge 가 없고 self.navigator 에만 있는 경우
ctx4 = quickjs.Context()
ctx4.eval(SW_HARNESS + '\n' +
          fn('badgeSupported', sw_badge, indent='') + '\n' +
          fn('badgeApi', sw_badge, indent='') + '\n' +
          fn('badgeRead', sw_badge, indent='') + '\n' +
          fn('badgeWrite', sw_badge, indent='') + '\n' +
          fn('badgeApply', sw_badge, indent='') + '\n' +
          sw_badge[sw_badge.index('/* 푸시가 한꺼번에'):sw_badge.index("/* ══════════ 잠금화면 푸시 알림")] + '\n' +
          sw_badge[sw_badge.index("self.addEventListener('push'"):] +
          '''
delete self.registration.setAppBadge; delete self.registration.clearAppBadge;
self.navigator = {
  __badges: [],
  setAppBadge: function (n) { self.navigator.__badges.push(n); return Promise.resolve(); },
  clearAppBadge: function () { self.navigator.__badges.push(0); return Promise.resolve(); }
};''')
ctx4.eval('__push(null); __push(null);')
drain(ctx4)
ok(ctx4.eval('JSON.stringify(self.navigator.__badges)') == '[1,2]',
   'iOS 처럼 self.navigator 에만 setAppBadge 가 있을 때 카운터가 안 올라간다',
   ctx4.eval('JSON.stringify(self.navigator.__badges)'))
ctx4.eval('badgeApply(0);')
drain(ctx4)
ok(ctx4.eval('self.navigator.__badges[self.navigator.__badges.length - 1]') == 0,
   'iOS 경로에서 배지 지우기가 안 됐다')

# ── 7) 배선 ──────────────────────────────────────────────────────────────────
badge_cache_app = re.search(r"var BADGE_CACHE = '([^']+)'", app).group(1)
badge_key_app = re.search(r"var BADGE_KEY = '([^']+)'", app).group(1)
badge_cache_sw = re.search(r"var BADGE_CACHE = '([^']+)'", sw).group(1)
badge_key_sw = re.search(r"var BADGE_KEY = '([^']+)'", sw).group(1)
ok(badge_cache_app == badge_cache_sw, 'app.js/sw.js 배지 캐시 이름이 다르다',
   badge_cache_app + ' / ' + badge_cache_sw)
ok(badge_key_app == badge_key_sw, 'app.js/sw.js 배지 키가 다르다', badge_key_app + ' / ' + badge_key_sw)
ok("k !== CACHE && k !== BADGE_CACHE" in sw, 'activate 가 배지 카운터 캐시를 지울 수 있다')
ok("hit.postMessage({ type: 'badge-sync' })" in sw, 'notificationclick 의 badge-sync 요청이 없다')

uc = fn('updateChatBadge')
ok('syncAppBadge()' in uc, 'updateChatBadge 가 아이콘 배지를 안 맞춘다')
vis = app[app.index("  document.addEventListener('visibilitychange', function () {"):]
vis = vis[:vis.index('});')]
ok('syncAppBadge(true)' in vis, '앱으로 돌아올 때 배지를 다시 안 맞춘다')
ok("d.type === 'badge-sync'" in app and 'syncAppBadge(true)' in app[app.index("d.type === 'badge-sync'"):][:120],
   '서비스워커 badge-sync 메시지를 앱이 안 받는다')
st = fn('setTab')
ok('markFeedSeen()' in st, '피드 탭을 열어도 새 글을 읽음으로 안 친다')
ok('initFeedSeen();' in app[app.index('async function loadAllOnce'):][:2200], '첫 로드에서 피드 기준선을 안 잡는다')
ok('initFeedSeen();' in fn('reloadFeed'), '피드 새로고침에서 기준선을 안 잡는다')

# ── 8) 회귀 (v48~v53) ────────────────────────────────────────────────────────
ok("var CACHE = 'couple-date-v54';" in sw and "self.addEventListener('fetch'" in sw, 'sw.js 오프라인 캐시 회귀')
ok("self.addEventListener('push'" in sw and "showNotification" in sw, '웹 푸시 회귀')
ok("function swipeReply" in app or "startReply(" in app, '스와이프 답장 회귀')
ok('LOT_FREE = 3' in app, 'v52 복권 회귀')
ok("plan_time" in app, 'v51 약속 시간 회귀')
ok('CITY_GUIDES' in app or 'city-guides' in html, 'v53 도시 가이드 회귀')
ok("var CACHE = 'couple-date-v54';" in sw and "city-guides.js" in sw, 'sw.js 프리캐시 목록 회귀')

# ── 9) v54 지도 탭 한 화면 핏 ───────────────────────────────────────────
css = open(os.path.join(ROOT, 'style.css'), encoding='utf-8').read()
ok('map-hero' not in html and 'map-count' not in html, '지도 상단 제목·3칸 통계 카드가 남아 있다')
ok('mapCities' not in html and 'mapCities' not in app, 'mapCities 잔여 참조가 있다')
ok('mapProvs' not in app and 'mapMemos' not in app, 'mapProvs/mapMemos 잔여 참조가 있다(런타임 오류)')
ok('id="mapVisited"' in html, '다녀온 도시 배지(#mapVisited)가 없다')
ok("cities.length + '/' + KOREA_MAP.cities.length + ' 도시'" in app, '배지에 N/90 도시 문구가 없다')
ok('.map-stage{flex:1 1 auto' in css.replace(' ', '').replace('\n', '') or
   'flex:1 1 auto;min-height:220px' in css, '지도 칸(.map-stage)이 남는 높이를 안 차지한다')
ok('.map-bar .slot-window{height:46px' in css.replace('\n', ''), '랭기 바가 슬림 높이(46px)가 아니다')
ok('.map-wrap svg{width:100%;height:100%' in css, '지도 svg 가 칸에 맞춰지지 않는다')
ok('<div class="map-bar" id="slotCard">' in html, '랭기 바 구조가 바뀌었다(#slotCard)')
ok("if (cnt) cnt.textContent" in app, '#slotPool 이 없을 때 가드가 없다')

print('검사 %d건' % checks)
if fails:
    print('\n실패 %d건:' % len(fails))
    for f in fails:
        print(' -', f)
    sys.exit(1)
print('통과 — v54 배지 계산·push 카운터·배선·버전 모두 정상')
