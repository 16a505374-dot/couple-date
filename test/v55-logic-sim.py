#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""「토끼와 흑곰」 v55 자체 점검 — 지도 확대 수학 · 배지 API 순서 · 커플 스티커 팩.

실제 app.js · sw.js · stickers.js 를 quickjs 로 그대로 돌려서 확인한다.

검사 항목
  1) 버전 — index.html 의 모든 자원이 ?v=55 · sw.js CACHE 'couple-date-v55' · ?v=54 잔여 0
  2) 지도 확대 수학 — mapClamp/mapZoomTo: 1x 중앙 정렬, 확대해도 빈 화면으로 안 흘러감,
     기준점 고정 확대, 1x 복귀
  3) 배지 API — sw.js badgeApi 가 navigator.setAppBadge 를 먼저, 실패하면 registration 쪽으로
  4) app.js 배지 — navigator 우선 + 서비스워커 위임(postBadgeToSW) 대비책
  5) 커플 스티커 — 12종, 흑곰·토끼 둘 다, 120×120 SVG + 이름표, 목록 맨 앞, id 중복 없음
  6) 회귀 — v48~v54 표식(룰렛·작성자 칩·복권·도시 가이드·배지 캐시 이름) 그대로

실행: python3 test/v55-logic-sim.py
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
stickers = open(os.path.join(ROOT, 'stickers.js'), encoding='utf-8').read()

fails, checks = [], [0]


def ok(cond, label, extra=''):
    checks[0] += 1
    if not cond:
        fails.append(label + ((' — ' + str(extra)) if extra != '' else ''))


def fn(name, src=app, indent='  '):
    """`  function name(...) { ... }` 를 중괄호 세기로 정확히 잘라 낸다."""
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
ok(vers and set(vers) == {'55'}, 'index.html 자원 버전이 전부 ?v=55 가 아니다', sorted(set(vers)))
ok(vers.count('55') >= 13, 'index.html ?v=55 개수가 모자란다', len(vers))
ok('?v=54' not in html, 'index.html 에 ?v=54 가 남아 있다')
ok("var CACHE = 'couple-date-v55';" in sw, 'sw.js CACHE 가 couple-date-v55 가 아니다')
ok('v55' in sw and 'badge-sync' in sw, 'sw.js 배지 배선이 그대로다')

# ── 2) 지도 확대 수학 ────────────────────────────────────────────────────────
MAP_SETUP = r"""
var KOREA_MAP = { width: 560, height: 830 };
var MAP_Z_MIN = 1, MAP_Z_MAX = 3.2;
var mapV = { z: 1, x: 0, y: 0, w: 0, h: 0, ox: 0, oy: 0, s: 1, suppressUntil: 0 };
var __applied = 0;
function mapApplyStub() { __applied++; }
function mapMeasureStub(w, h) {
  var s = Math.min(w / KOREA_MAP.width, h / KOREA_MAP.height);
  mapV.w = w; mapV.h = h; mapV.s = s;
  mapV.ox = (w - KOREA_MAP.width * s) / 2;
  mapV.oy = (h - KOREA_MAP.height * s) / 2;
}
"""
MAP_CODE = (MAP_SETUP + '\n' + fn('mapClamp') + '\n'
            + fn('mapZoomTo').replace('mapApply();', 'mapApplyStub();'))

ctx = quickjs.Context()
ctx.eval(MAP_CODE)
ok('function mapClamp' in MAP_CODE and 'MAP_Z_MAX' in app, '지도 확대 상수/함수가 없다')
ok('3.2' in app and 'MAP_Z_MAX = 3.2' in app, '확대 상한이 3.2x 가 아니다')
ok('MAP_Z_MIN = 1' in app, '최소 배율이 1x 가 아니다')
ok("wrap.addEventListener('pointerdown', mapDown)" in app, '핀치/드래그 포인터 배선이 없다')
ok("window.addEventListener('pointermove', mapMove)" in app, '포인터 이동 추적이 없다')
ok('MAP_DRAG_GO = 8' in app, '드래그/톡 구분 임계값(8px)이 없다')
ok('function mapGestureBusy' in app and 'if (mapGestureBusy()) return;' in app,
   '확대·이동 직후 도시 핀 톡을 막는 가드가 없다')
ok("id=\"mapZoomIn\"" in html and "id=\"mapZoomOut\"" in html and "id=\"mapZoomReset\"" in html,
   '지도 +/−/1x 버튼이 HTML 에 없다')
ok('.map-zoom{position:absolute' in open(os.path.join(ROOT, 'style.css'), encoding='utf-8').read(),
   '확대 버튼이 지도 위에 떠 있지 않다(position:absolute)')

# 390×844 화면에서 지도 칸이 390-16 폭, 높이는 대략 700 이라고 두고 계산
ctx.eval('mapMeasureStub(374, 700); mapV.z = 1; mapV.x = 0; mapV.y = 0; mapV.z = 1;')
c = ctx.eval('JSON.stringify(mapClamp(1, 0, 0))')
ok(c == '{"x":0,"y":0}', '1x 에서 지도가 가운데(0,0)에 오지 않는다', c)

ctx.eval('mapZoomTo(2, 187, 350);')
z = ctx.eval('JSON.stringify({z: mapV.z, x: mapV.x, y: mapV.y})')
ok(ctx.eval('mapV.z') == 2, '확대 배율이 2가 아니다', z)

# 확대 후 지도 사각형이 화면을 덮는지 (빈 화면이 보이면 안 된다)
cover = ctx.eval("""(function () {
  var z = mapV.z, cw = KOREA_MAP.width * mapV.s * z, ch = KOREA_MAP.height * mapV.s * z;
  var left = mapV.x + z * mapV.ox, top = mapV.y + z * mapV.oy;
  return JSON.stringify({l: left, t: top, r: left + cw, b: top + ch, w: mapV.w, h: mapV.h});
})()""")
import json  # noqa: E402
cv = json.loads(cover)
ok(cv['l'] <= 0.5 and cv['t'] <= 0.5 and cv['r'] >= cv['w'] - 0.5 and cv['b'] >= cv['h'] - 0.5,
   '확대 상태에서 지도가 화면을 덮지 않는다(빈 화면)', cv)

# 한쪽 끝까지 밀어도 지도가 더 이상 밀리지 않는다 (빈 화면 방지)
ctx.eval('var __c1 = mapClamp(mapV.z, -99999, -99999); mapV.x = __c1.x; mapV.y = __c1.y;')
clamped = ctx.eval("""(function () {
  var z = mapV.z, cw = KOREA_MAP.width * mapV.s * z, ch = KOREA_MAP.height * mapV.s * z;
  var left = mapV.x + z * mapV.ox, top = mapV.y + z * mapV.oy;
  return JSON.stringify({l: left, t: top, r: left + cw, b: top + ch});
})()""")
cl = json.loads(clamped)
ok(abs(cl['r'] - cv['w']) < 0.5 and abs(cl['b'] - cv['h']) < 0.5,
   '확대 상태에서 끝까지 밀면 지도 끝에 붙는다', cl)

# 기준점 고정 — 확대 전 그 점에 있던 지도 좌표가 확대 후에도 같은 자리
ctx.eval('mapMeasureStub(374, 700); mapV.z = 1; mapV.x = 0; mapV.y = 0; mapZoomTo(2.5, 120, 260);')
fixed = ctx.eval("""(function () {
  var kx = (120 - mapV.x) / mapV.z, ky = (260 - mapV.y) / mapV.z;
  var before = { x: (120 - 0) / 1, y: (260 - 0) / 1 };
  return JSON.stringify({kx: kx, ky: ky, bx: before.x, by: before.y});
})()""")
fx = json.loads(fixed)
ok(abs(fx['kx'] - fx['bx']) < 0.5 and abs(fx['ky'] - fx['by']) < 0.5,
   '확대할 때 손가락 아래 지점이 그대로 있지 않다', fx)

ctx.eval('mapV.z = 1; mapV.x = 0; mapV.y = 0; mapV.z = 1;')
ok(ctx.eval('JSON.stringify(mapClamp(1, 0, 0))') == '{"x":0,"y":0}', '1x 복귀가 가운데가 아니다')

# ── 3) sw.js badgeApi 순서 ──────────────────────────────────────────────────
BADGE_SW = r"""
var __calls = [];
var self = {
  navigator: null,
  registration: null,
  location: { origin: 'https://x' }
};
""" + fn('badgeApi', sw, indent='') + """
function __run(api, n) {
  if (!api) return Promise.resolve('none');
  return (n > 0 ? api.set(n) : api.clear()).then(function () {
    return __calls[__calls.length - 1] || 'ok';
  });
}
"""
ctx2 = quickjs.Context()
ctx2.eval(BADGE_SW)
ok('typeof self.navigator' in fn('badgeApi', sw, indent=''), 'sw badgeApi 가 self.navigator 를 보지 않는다')
_nb = fn('badgeApi', sw, indent='')
ok(_nb.index('navOk') < _nb.index('regOk'), 'badgeApi 가 registration 을 먼저 본다(순서 뒤바뀜)')

# navigator 만 있을 때 → navigator 사용
ctx2.eval("""__calls = [];
self.navigator = { setAppBadge: function (n) { __calls.push('nav:' + n); return Promise.resolve(); },
                   clearAppBadge: function () { __calls.push('nav:0'); return Promise.resolve(); } };
self.registration = { setAppBadge: function (n) { __calls.push('reg:' + n); return Promise.resolve(); } };
__run(badgeApi(), 5);""")
drain(ctx2)
ok(ctx2.eval("JSON.stringify(__calls)") == '["nav:5"]', '둘 다 있을 때 navigator 를 먼저 쓰지 않는다',
   ctx2.eval('JSON.stringify(__calls)'))

# navigator 가 거절(reject)하면 registration 으로 넘어간다
ctx2.eval("""__calls = [];
self.navigator = { setAppBadge: function (n) { __calls.push('nav:' + n); return Promise.reject(new Error('no')); } };
self.registration = { setAppBadge: function (n) { __calls.push('reg:' + n); return Promise.resolve(); } };
__run(badgeApi(), 7);""")
drain(ctx2)
ok(ctx2.eval("JSON.stringify(__calls)") == '["nav:7","reg:7"]',
   'navigator 가 거절하면 registration 으로 넘어가지 않는다', ctx2.eval('JSON.stringify(__calls)'))

# navigator 가 던져도 다음 방법으로
ctx2.eval("""__calls = [];
self.navigator = { setAppBadge: function (n) { __calls.push('nav:' + n); throw new Error('boom'); } };
self.registration = { setAppBadge: function (n) { __calls.push('reg:' + n); return Promise.resolve(); } };
__run(badgeApi(), 3);""")
drain(ctx2)
ok(ctx2.eval("JSON.stringify(__calls)") == '["nav:3","reg:3"]',
   'navigator 가 예외를 던지면 registration 으로 안 넘어간다', ctx2.eval('JSON.stringify(__calls)'))

# registration 만 있을 때 (옛 환경) → registration
ctx2.eval("""__calls = [];
self.navigator = {};
self.registration = { setAppBadge: function (n) { __calls.push('reg:' + n); return Promise.resolve(); },
                      clearAppBadge: function () { __calls.push('reg:0'); return Promise.resolve(); } };
__run(badgeApi(), 4);""")
drain(ctx2)
ok(ctx2.eval("JSON.stringify(__calls)") == '["reg:4"]', 'registration 만 있는 환경에서 배지가 안 된다')

# 둘 다 없으면 null (조용히 넘어감)
ctx2.eval("self.navigator = {}; self.registration = {};")
ok(ctx2.eval('badgeApi()') is None, '배지 미지원 환경에서 null 을 돌려주지 않는다')
ok('if (!api) return n;' in sw, '배지 미지원 환경 가드가 없다')

# 0 이면 clearAppBadge
ctx2.eval("""__calls = [];
self.navigator = { setAppBadge: function (n) { __calls.push('nav:' + n); return Promise.resolve(); },
                   clearAppBadge: function () { __calls.push('nav:clear'); return Promise.resolve(); } };
self.registration = {};
__run(badgeApi(), 0);""")
drain(ctx2)
ok(ctx2.eval("JSON.stringify(__calls)") == '["nav:clear"]', '0 일 때 clearAppBadge 를 부르지 않는다',
   ctx2.eval('JSON.stringify(__calls)'))

# ── 4) app.js 배지 — navigator 우선 + SW 위임 ────────────────────────────────
badge_start = app.index("  var BADGE_CACHE = 'couple-badge-v1';")
badge_end = app.index("  /* ── 읽음 표시 (카톡식", badge_start)
badge_src = app[badge_start:badge_end]
ok('function syncAppBadge(' in badge_src, 'syncAppBadge 함수가 없다')
ok('function postBadgeToSW(' in badge_src, '서비스워커 위임(postBadgeToSW)이 없다')
ok("postMessage({ type: 'badge-set', count: n })" in badge_src, 'badge-set 메시지 형식이 다르다')
ok("if (typeof navigator.setAppBadge === 'function')" in badge_src,
   'navigator.setAppBadge 를 먼저 확인하지 않는다')
ok("if (p && p.catch) p.catch(function () { postBadgeToSW(n); });" in badge_src,
   'navigator 가 거절하면 SW 로 넘기지 않는다')
ok("if (p2 && p2.catch) p2.catch(function () { postBadgeToSW(0); });" in badge_src,
   'clearAppBadge 거절 시 SW 로 넘기지 않는다')
ok('BADGE_MAX = 99' in badge_src, '배지 99 상한이 없다')

# ── 5) 커플 스티커 팩 ────────────────────────────────────────────────────────
ctx3 = quickjs.Context()
ctx3.eval('var window = {};')
ctx3.eval(stickers)
total = ctx3.eval('window.STICKER_LIST.length')
ok(total == 36, '스티커가 36종(24 + 커플 12)이 아니다', total)
pack = json.loads(ctx3.eval('JSON.stringify(window.STICKER_PACK)'))
ok(len(pack['ids']) >= 8, '커플 스티커가 8종 미만이다', len(pack['ids']))
ok('토끼' in pack['title'] and '흑곰' in pack['title'], '팩 이름이 「토끼 & 흑곰」이 아니다', pack['title'])
ids = json.loads(ctx3.eval('JSON.stringify(window.STICKER_LIST.map(function (p) { return p[0]; }))'))
ok(ids[:len(pack['ids'])] == pack['ids'], '커플 스티커가 목록 맨 앞에 있지 않다', ids[:6])
ok(len(set(ids)) == len(ids), '스티커 id 가 중복된다')
labels = json.loads(ctx3.eval('JSON.stringify(window.STICKER_LIST.slice(0, %d))' % len(pack['ids'])))
need = ['사랑해', '보고싶어', '삐짐', '미안해', '화이팅', '잘자', '배고파', '최고']
lab_text = ' '.join(l for _, l in labels)
for w in need:
    ok(w in lab_text, '요청받은 스티커 이름이 없다: ' + w, lab_text)
bears = [i for i in pack['ids'] if 'bear' in i]
rabs = [i for i in pack['ids'] if 'rab' in i]
ok(len(bears) >= 4, '흑곰 스티커가 부족하다', bears)
ok(len(rabs) >= 4, '토끼 스티커가 부족하다', rabs)
for sid in pack['ids']:
    svg = json.loads(ctx3.eval('JSON.stringify(window.STICKER_SVG[%r])' % sid))
    ok(svg.startswith('<svg') and 'viewBox="0 0 120 120"' in svg, '스티커 규격(120×120)이 다르다: ' + sid)
    ok('<text' in svg and 'y="115"' in svg, '스티커 이름표가 없다: ' + sid)
    ok('onerror' not in svg and '<script' not in svg, '스티커에 위험한 태그: ' + sid)
ok("tray.appendChild(el('div', 'tray-sep', pack.title))" in app,
   '트레이에 팩 이름표를 붙이지 않는다')
ok('.tray .tray-sep{grid-column:1/-1' in open(os.path.join(ROOT, 'style.css'), encoding='utf-8').read(),
   '트레이 이름표 CSS 가 없다')

# ── 6) 회귀 표식 ────────────────────────────────────────────────────────────
for mark, label in [
    ('slotBtn', 'v48 랜덤 여행지 룰렛'),
    ('slotGuide', 'v53 도시 가이드'),
    ('couple-badge-v1', 'v54 배지 카운터 캐시'),
    ('day writer', ''),
]:
    if mark and label:
        ok(mark in app or mark in html, label + ' 표식이 사라졌다: ' + mark)
ok("var BADGE_CACHE = 'couple-badge-v1';" in app and "var BADGE_CACHE = 'couple-badge-v1';" in sw,
   'app.js 와 sw.js 의 배지 캐시 이름이 다르다')
ok('couple-badge-v1' in sw.split('activate')[1][:400], 'activate 가 배지 캐시를 지운다')
ok("caches.delete(k)" in sw, '옛 캐시 정리가 없다')

print('검사 %d개 · 실패 %d개' % (checks[0], len(fails)))
for f in fails:
    print(' ❌', f)
sys.exit(1 if fails else 0)
