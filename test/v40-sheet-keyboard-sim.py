#!/usr/bin/env python3
"""v40 iOS 바텀시트 · 키보드 수정 점검 — 실제 app.js 의 키보드 레이아웃 코드를 quickjs 로 돌린다.

제보 증상(아이폰): 「다이어리 → 약속/일정 추가」 시트에서 입력칸을 누르면 키보드가
올라오는데 시트가 화면 아래에 깔린 채 올라오지 않고 본문도 스크롤되지 않았다.

원인: 다른 탭(다이어리)에서는 톡 입력창(.chat-input)이 숨겨져 있어 getBoundingClientRect
가 0 인데, 키보드 보정(kbFixInput)이 그 0 을 기준으로 앱 높이를 +304px 키워 버렸다.
그래서 #app(그리고 그 안의 .sheet) 아랫변이 키보드 아래로 내려갔다.

이 스크립트는 가짜 DOM 지오메트리 위에서 진짜 함수를 돌려 다음을 확인한다.
  1) 톡 화면이 아닐 때 시트 아랫변 == 키보드 위 끝
  2) 남아 있던 kbFix(+80)를 시트 보정이 되돌리는지
  3) 톡 화면 + 톡 입력창에서는 예전처럼 입력창이 키보드 위에 붙는지
  4) 키보드가 내려가면 --app-h · --sheet-max 가 지워지는지
  5) 시트 안 입력칸이 키보드 위로 스크롤되는지(sheetScrollToField)

실행: python3 test/v40-sheet-keyboard-sim.py
"""
import json
import re
import sys

import quickjs

SRC = open('app.js', encoding='utf-8').read()


def extract_fn(name):
    m = re.search(r'  (?:async )?function ' + re.escape(name) + r'\s*\(', SRC)
    if not m:
        raise SystemExit('함수를 찾지 못했어요: ' + name)
    start = m.start()
    brace = SRC.index('{', m.end() - 1)
    depth = 0
    for k in range(brace, len(SRC)):
        if SRC[k] == '{':
            depth += 1
        elif SRC[k] == '}':
            depth -= 1
            if depth == 0:
                return SRC[start:k + 1]
    raise SystemExit('중괄호 짝을 못 찾았어요: ' + name)


harness = r"""
/* ───────── 가짜 화면 지오메트리 ───────── */
var GEO = {
  innerHeight: 640,
  vv: { height: 640, offsetTop: 0 },     /* 키보드가 올라오면 height 가 줄어든다 */
  chatVisible: false,                    /* 다이어리 탭이면 false (톡 화면 숨김) */
  chatH: 56,
  sheetOpen: true,
  sheetContent: 520,
  sheetBodyH: 300,
  active: null
};
var CSS = {};
function setProp(k, v) { CSS[k] = v; }
function removeProp(k) { delete CSS[k]; }
function cssNum(k, def) { var v = CSS[k]; return v ? parseFloat(v) : def; }

var document = {
  documentElement: { style: { setProperty: setProp, removeProperty: removeProp }, scrollTop: 0 },
  body: { classList: { _on: false, toggle: function (c, on) { this._on = !!on; }, contains: function () { return this._on; } }, scrollTop: 0 },
  get activeElement() { return GEO.active; }
};
var window = {
  get innerHeight() { return GEO.innerHeight; },
  get visualViewport() { return GEO.vv; },
  scrollTo: function () {}
};
var kbOpen = false, kbBase = 0, kbFix = 0, kbTop = 0, kbSeen = -1;
var kbTimers = [];

function appTop() { return kbOpen ? kbTop : 0; }
function appH() { return kbOpen ? Math.max(200, kbBase + kbFix) : GEO.innerHeight; }
function appBottom() { return appTop() + appH(); }
var SHEET_SCROLL = { scrollTop: 0 };
function sheetBodyTop() { return appBottom() - GEO.sheetContent + 26; } /* 그랩 바 아래 본문 시작 */

function el(rect, extra) {
  var n = { getBoundingClientRect: function () { return rect(); } };
  if (extra) Object.keys(extra).forEach(function (k) { n[k] = extra[k]; });
  return n;
}
var NODES = {};
function $(sel) {
  if (NODES[sel]) return NODES[sel];
  NODES[sel] = makeNode(sel);
  return NODES[sel];
}
function makeNode(sel) {
  if (sel === '.chat-input') {
    return el(function () {
      return GEO.chatVisible
        ? { top: appBottom() - GEO.chatH, bottom: appBottom(), height: GEO.chatH }
        : { top: 0, bottom: 0, height: 0 };
    });
  }
  if (sel === '#v-chat') {
    return { classList: { contains: function (c) { return c === 'on' && GEO.chatVisible; } } };
  }
  if (sel === '#sheet') {
    return el(function () {
      var h = Math.min(GEO.sheetContent, cssNum('--sheet-max', 0.86 * appH()));
      return { top: appBottom() - h, bottom: appBottom(), height: h };
    }, { classList: { contains: function () { return GEO.sheetOpen; } }, contains: function () { return true; } });
  }
  if (sel === '#sheetBody') {
    var bodyNode = el(function () {
      return { top: sheetBodyTop(), bottom: sheetBodyTop() + GEO.sheetBodyH, height: GEO.sheetBodyH };
    });
    bodyNode.scrollTop = 0;
    return bodyNode;
  }
  if (sel === '#hdr') {
    return el(function () { return { top: appTop(), bottom: appTop() + 52, height: 52 }; }, { hidden: true });
  }
  return null;
}
function fitAppHeight() { setProp('--app-h', GEO.innerHeight + 'px'); }
function setTimeout(fn) { return 0; }  /* 타이머는 테스트에서 즉시 무시 */
function clearTimeout() {}
function sheetOpenNow() { return GEO.sheetOpen; }

"""

for fn in ['kbTyping', 'resetDocScroll', 'kbVisible', 'kbApplyHeight', 'kbFixInput', 'kbFixHeader',
           'kbFixSheet', 'applyKeyboardLayout', 'kbSetOpen', 'sheetScrollToField',
           'sheetScrollToFieldSoon']:
    harness += extract_fn(fn) + '\n\n'

harness += r"""
function activeField(id, tag) {
  return { tagName: tag || 'INPUT', id: id, type: 'text', isConnected: true,
    getBoundingClientRect: function () { return { top: 380, bottom: 404, height: 24 }; } };
}
var T = { pass: 0, fail: [] };
function ok(c, m) { if (c) T.pass++; else T.fail.push(m); }
function eq(a, b, m) { ok(JSON.stringify(a) === JSON.stringify(b), m + ' (실제 ' + JSON.stringify(a) + ')'); }
function reset() {
  CSS = {}; NODES = {}; GEO.chatVisible = false; GEO.sheetOpen = true; GEO.vv = { height: 640, offsetTop: 0 };
  GEO.innerHeight = 640; GEO.active = null; kbOpen = false; kbBase = 0; kbFix = 0; kbTop = 0; kbSeen = -1;
  document.body.classList._on = false;
}
/* 키보드 336px: 보이는 높이 304 */
function keyboardUp() { GEO.vv.height = 304; }

/* ① 제보 상황 — 다이어리 탭 시트에서 '무슨 약속?' 입력칸에 커서 */
reset();
GEO.active = activeField('planTitle', 'INPUT');
CSS['--app-h'] = '640px';           /* 시트를 열 때는 전체 높이 */
keyboardUp();
applyKeyboardLayout();
eq(kbOpen, true, '① 시트 입력 중 키보드 열림 감지');
eq(Math.round(appH()), 304, '① 앱 높이 = 보이는 높이(304) — 톡 입력창 0 에 흔들리지 않음');
eq(Math.round(appBottom()), 304, '① 시트 아랫변 = 키보드 위 끝');
ok(cssNum('--sheet-max', 0) <= 284, '① 시트 최대 높이 = visualViewport 높이 - 20px');
ok(document.body.classList._on, '① kb-open 클래스 켜짐');

/* ② 남아 있던 보정값(+80)을 시트 보정이 되돌리는지 */
reset();
GEO.active = activeField('planMemo', 'TEXTAREA');
keyboardUp();
kbOpen = true; kbBase = 304; kbFix = 80; kbSeen = 304;
applyKeyboardLayout();
eq(Math.round(appBottom()), 304, '② 굳은 +80 보정을 되돌려 시트가 키보드 위로');

/* ③ 톡 화면 — 톡 입력창은 예전처럼 키보드 위에 */
reset();
GEO.chatVisible = true;
GEO.active = activeField('chatInput', 'INPUT');
keyboardUp();
applyKeyboardLayout();
eq(Math.round(appH()), 304, '③ 톡 화면 앱 높이 = 보이는 높이');
eq(Math.round(appBottom()), 304, '③ 톡 입력창 아랫끝 = 키보드 위 끝');

/* ④ 키보드가 내려가면 값이 남지 않는지 */
reset();
GEO.active = activeField('planTitle', 'INPUT');
keyboardUp();
applyKeyboardLayout();
GEO.active = null;
GEO.vv.height = 640;
applyKeyboardLayout();
eq(kbOpen, false, '④ 키보드 내려가면 kb-open 해제');
ok(CSS['--app-h'] === undefined || parseFloat(CSS['--app-h']) === GEO.innerHeight, '④ --app-h 는 화면 전체 높이로 되돌아감');
eq(CSS['--sheet-max'], undefined, '④ --sheet-max 지워짐');

/* ⑤ 시트 안 입력칸이 키보드 위로 스크롤되는지 */
reset();
GEO.active = activeField('planTitle', 'INPUT');
keyboardUp();
applyKeyboardLayout();
var body = $('#sheetBody');
GEO.active.getBoundingClientRect = function () {
  return { top: body.getBoundingClientRect().top + 200 - body.scrollTop, bottom: body.getBoundingClientRect().top + 224 - body.scrollTop, height: 24 };
};
sheetScrollToField(GEO.active);
ok(body.scrollTop > 0, '⑤ 입력칸이 화면 아래에 있으면 시트 본문이 스크롤됨 (scrollTop ' + body.scrollTop + ')');
ok(body.scrollTop <= GEO.sheetBodyH, '⑤ 스크롤이 본문 범위를 넘지 않음');

/* ⑥ 시트를 닫으면 보정하지 않는다 */
reset();
GEO.sheetOpen = false;
GEO.active = activeField('floating', 'INPUT');
keyboardUp();
applyKeyboardLayout();
eq(Math.round(appH()), GEO.innerHeight, '⑥ 시트 밖 입력칸에서는 앱 높이를 건드리지 않음');

JSON.stringify({ pass: T.pass, fail: T.fail })
"""

ctx = quickjs.Context()
try:
    ctx.eval(harness)
    out = ctx.eval("JSON.stringify({ pass: T.pass, fail: T.fail })")
except Exception as e:  # noqa: BLE001
    print('실행 중 오류:', str(e)[:1500])
    sys.exit(1)

res = json.loads(out)
print('통과 %d개' % res['pass'])
for f in res['fail']:
    print('  - 실패:', f)
if res['fail']:
    sys.exit(1)
print('✅ v40 시트·키보드 레이아웃 점검 모두 통과')
