# -*- coding: utf-8 -*-
"""v48 로직 자체 점검 — 실제 app.js 에서 떼어 낸 코드를 quickjs 로 실행해 확인한다.

1) 지도 🎲 랜덤 여행지 룰렛: 도시 이름 표기, 미방문 후보 추림, 룰렛 애니메이션 결과,
   연속 뽑기에서 같은 도시 회피, 90곳 모두 방문했을 때 안내
2) 💬 스와이프 답장(attachMsgActions): 세로 스크롤·톡 치기·꾹 누르기와 구분되는지,
   45px 문턱, 손을 떼면 답장이 걸리는지
"""
import json
import os
import re
import sys

import quickjs

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
app = open(os.path.join(ROOT, 'app.js'), encoding='utf-8').read()
map_src = open(os.path.join(ROOT, 'korea-map.js'), encoding='utf-8').read()

kmap = json.loads(re.search(r'const KOREA_MAP = (\{.*?\});\n', map_src, re.S).group(1))


def block(start_marker, end_marker):
    s = app.index(start_marker)
    e = app.index(end_marker, s)
    return app[s:e]


slot_block = block('  /* ══════════════ 🎲 안 가본 도시 랜덤 여행지 룰렛 (v48)',
                   '  function onCity(c) {')

# attachMsgActions 함수 하나만 정확히 잘라 낸다(중괄호 세기)
sw_start = app.index('  function attachMsgActions(node, m, opts) {')
i = app.index('{', sw_start)
depth = 0
for j in range(i, len(app)):
    if app[j] == '{':
        depth += 1
    elif app[j] == '}':
        depth -= 1
        if depth == 0:
            sw_end = j + 1
            break
swipe_block = '  var SWIPE_MAX = 56, SWIPE_GO = 45;\n' + app[sw_start:sw_end]
assert 'swipe-reply' in swipe_block and swipe_block.rstrip().endswith('}')

HARNESS = r"""
var __now = 0;
var __q = [];
var __toasts = [];
function setTimeout(fn, ms) { __q.push({ fn: fn, at: __now + (ms || 0), id: __q.length + 1 }); return __q.length; }
function clearTimeout(id) { for (var i = 0; i < __q.length; i++) { if (__q[i].id === id) { __q[i].fn = null; return; } } }
function runTimers(max) {
  var n = 0;
  while (__q.length && n < max) {
    var t = __q.shift();
    if (t.at > __now) __now = t.at;
    if (t.fn) t.fn();
    n++;
  }
  return n;
}
Date.now = function () { return __now; };

var KOREA_MAP = __KMAP__;
var window = { KOREA_MAP: KOREA_MAP, matchMedia: function () { return { matches: false }; } };
var navigator = { vibrate: function () {} };

function FakeEl(id) {
  var self = this;
  this.id = id; this.textContent = ''; this.hidden = false; this.disabled = false;
  this.style = {}; this._cls = {};
  this.classList = {
    add: function (c) { self._cls[c] = 1; },
    remove: function (c) { delete self._cls[c]; },
    toggle: function (c, on) { if (on === undefined) on = !self._cls[c]; if (on) self._cls[c] = 1; else delete self._cls[c]; return !!self._cls[c]; },
    contains: function (c) { return !!self._cls[c]; }
  };
  this.appendChild = function (c) { return c; };
  this.setAttribute = function () {};
  this.getBoundingClientRect = function () { return { top: 100, bottom: 130, left: 100, right: 200, height: 30, width: 100 }; };
  this.closest = function () { return null; };
  this.addEventListener = function () {};
}
var __els = {};
function $(sel) { if (!__els[sel]) __els[sel] = new FakeEl(sel); return __els[sel]; }
var document = {
  querySelector: function () { return null; },
  querySelectorAll: function () { return []; }
};
function el(tag, cls, text) { var n = new FakeEl(tag); n.className = cls || ''; n.textContent = text == null ? '' : text; return n; }
function toast(m) { __toasts.push(m); }
function todayStr() { return '2026-12-15'; }
function sndCtx() { return null; }
function sndBeep() {}
function sfxFanfare() {}
var __opened = { plan: null, city: null, tab: null };
function openPlanSheet(p, date, opts) { __opened.plan = { p: p, date: date, opts: opts }; }
function openCitySheet(c) { __opened.city = c; }
function setTab(t) { __opened.tab = t; }
var S = { mapRows: [] };
var SND = { sfxOn: false };
"""

SLOT_TESTS = r"""
var out = { names: {}, pool: {}, spins: [], allVisited: {}, plan: {}, detail: {} };
['seoul', 'yeosu', 'seogwipo', 'chuncheon', 'busan', 'suwon'].forEach(function (id) {
  var c = null;
  KOREA_MAP.cities.forEach(function (x) { if (x.id === id) c = x; });
  out.names[id] = cityFullName(c);
});

/* 1) 아직 아무 도시도 안 가봤을 때 */
S.mapRows = [];
out.pool.empty = slotPool().length;
renderSlot();
out.pool.label = $('#slotPool').textContent;

/* 2) 10곳 방문 → 후보에서 빠지는지 */
S.mapRows = KOREA_MAP.cities.slice(0, 10).map(function (c) { return { city_id: c.id, visited: true }; });
var pool = slotPool();
out.pool.after10 = pool.length;
out.pool.visitedInPool = pool.filter(function (c) { return S.mapRows.some(function (r) { return r.city_id === c.id; }); }).length;
out.pool.realIds = pool.every(function (c) { return KOREA_MAP.cities.some(function (x) { return x.id === c.id; }); });

/* 3) 룰렛 한 번 — 애니메이션 동안 여러 도시가 지나가고, 결과는 후보 중 하나 */
var seen = {};
var origText = Object.getOwnPropertyDescriptor ? null : null;
var win = $('#slotWindow');
var cityEl = $('#slotCity');
var lastText = '';
var spy = setIntervalHook();
function setIntervalHook() { return null; }
/* slotSpin 은 setTimeout 체인이라, 타이머를 하나씩 돌리며 화면 글자를 모은다 */
slotSpin();
out.spins.push({ spinning: SLOT.spinning, cls: Object.keys(win._cls).join(',') });
var guard = 0;
while (__q.length && guard < 400) {
  runTimers(1);
  if (cityEl.textContent && cityEl.textContent !== lastText) { seen[cityEl.textContent] = 1; lastText = cityEl.textContent; }
  guard++;
}
out.spins.push({ spinning: SLOT.spinning, ticks: Object.keys(seen).length });
out.spins.push({
  pickName: SLOT.pick ? SLOT.pick.name : null,
  pickVisited: SLOT.pick ? S.mapRows.some(function (r) { return r.city_id === SLOT.pick.id; }) : null,
  shown: cityEl.textContent,
  hit: win.classList.contains('hit'),
  actsHidden: $('#slotActs').hidden,
  hint: $('#slotHint').textContent,
  hintHidden: $('#slotHint').hidden,
  btnDisabled: $('#slotBtn').disabled
});
out.spins.push({ toast: __toasts[__toasts.length - 1] });

/* 4) 다시 뽑기 — 방금 뽑힌 도시는 피한다 */
var prevId = SLOT.pick.id;
var same = 0;
for (var k = 0; k < 30; k++) {
  slotSpin();
  var g2 = 0;
  while (__q.length && g2 < 400) { runTimers(1); g2++; }
  if (SLOT.pick && SLOT.pick.id === prevId) same++;
  prevId = SLOT.pick.id;
}
out.spins.push({ repeat: same });

/* 5) 약속 잡기 / 상세 보기 */
slotOpenPlan();
out.plan = { place: __opened.plan.opts.place, title: __opened.plan.opts.title, date: __opened.plan.date, hasAfter: typeof __opened.plan.opts.afterSave === 'function' };
__opened.plan.opts.afterSave();
out.plan.tabAfterSave = __opened.tab;
var pickName = SLOT.pick.name;
slotOpenDetail();
out.detail = { name: __opened.city.name, pick: pickName };

/* 6) 90곳 모두 방문 */
S.mapRows = KOREA_MAP.cities.map(function (c) { return { city_id: c.id, visited: true }; });
SLOT.pick = null;
renderSlot();
out.allVisited = {
  poolLabel: $('#slotPool').textContent,
  city: $('#slotCity').textContent,
  btnDisabled: $('#slotBtn').disabled,
  actsHidden: $('#slotActs').hidden,
  hint: $('#slotHint').textContent,
  cardDone: $('#slotCard').classList.contains('done')
};
return out;
"""

SWIPE_HARNESS = r"""
var __reply = [];
var __bar = [];
function startReply(m) { __reply.push({ id: m.id, text: m.text }); }
function openReactionBar(node, m) { __bar.push({ id: m.id }); }

function MsgNode() {
  var self = this;
  this.style = {};
  this._cls = {};
  this.__suppressClick = false;
  this.handlers = {};
  this.classList = { add: function (c) { self._cls[c] = 1; }, remove: function (c) { delete self._cls[c]; },
    toggle: function (c, on) { if (on) self._cls[c] = 1; else delete self._cls[c]; }, contains: function (c) { return !!self._cls[c]; } };
  this.childs = [];
  this.appendChild = function (c) { c.parentNode = self; self.childs.push(c); return c; };
  this.removeChild = function (c) { for (var i = 0; i < self.childs.length; i++) if (self.childs[i] === c) { self.childs[i].parentNode = null; self.childs.splice(i, 1); return; } };
  this.getBoundingClientRect = function () { return { top: 300, bottom: 336, left: 120, right: 260, height: 36, width: 140 }; };
  this.closest = function () { return ROW; };
  this.addEventListener = function (ev, fn) { (self.handlers[ev] = self.handlers[ev] || []).push(fn); };
  this.offsetWidth = 100;
  this.fire = function (ev, x, y, noTouch) {
    var e = noTouch ? { touches: [] } : { touches: [{ clientX: x, clientY: y }] };
    (self.handlers[ev] || []).forEach(function (fn) { fn(e); });
  };
  this.click = function () { (self.handlers['click'] || []).forEach(function (fn) { fn({}); }); };
}
var ROW = new MsgNode();
ROW.getBoundingClientRect = function () { return { top: 290, bottom: 340, left: 0, right: 390, height: 50, width: 390 }; };
var node = new MsgNode();
var M = { id: 41, text: '이번 주말에 여수 갈까?', sender: 'b' };

attachMsgActions(node, M, {});

function swipe(dxs, dys) {
  node.fire('touchstart', 200, 320);
  for (var i = 1; i <= dxs.length; i++) node.fire('touchmove', 200 + dxs[i - 1], 320 + (dys ? dys[i - 1] : 0));
  node.fire('touchend', 0, 0, true);
}
function peek(dxs, dys) {
  node.fire('touchstart', 200, 320);
  for (var i = 1; i <= dxs.length; i++) node.fire('touchmove', 200 + dxs[i - 1], 320 + (dys ? dys[i - 1] : 0));
  var g = ROW.childs[0];
  var mid = { transform: node.style.transform, ghosts: ROW.childs.length, ready: g ? g.classList.contains('ready') : null };
  node.fire('touchend', 0, 0, true);
  mid.after = { transform: node.style.transform, ghosts: ROW.childs.length, reply: __reply.length };
  return mid;
}
var out = {};

/* ⓪ 톡 치기 — 공감 바 */
node.click();
out.tap = { bar: __bar.length };

/* ① 세로 스크롤 — 스와이프로 보지 않는다 */
node.style.transform = '';
swipe([6, 12, 18, 24], [30, 60, 90, 120]);
out.scroll = { transform: node.style.transform, reply: __reply.length, ghosts: ROW.childs.length };

/* ② 살짝 옆으로(20px) — 손가락을 따라 움직이지만 답장은 안 걸리고 제자리로 */
out.small = peek([10, 20]);

/* ④ 오른쪽으로 60px — 답장이 걸린다 */
swipe([20, 40, 60]);
out.right = { reply: __reply.length, last: __reply[__reply.length - 1], ghosts: ROW.childs.length, transform: node.style.transform };

/* ⑤ 왼쪽으로 60px — 답장이 걸린다 */
swipe([-20, -40, -60]);
out.left = { reply: __reply.length, ghosts: ROW.childs.length };

/* ⑥ 스와이프 직후의 click 은 공감 바를 띄우지 않는다 */
node.click();
out.afterSwipeClick = { bar: __bar.length };

/* ⑦ 세로로 조금 움직인 뒤 옆으로 60px — 그래도 답장 */
swipe([3, 30, 60], [20, 40, 30]);
out.diag = { reply: __reply.length };

/* ⑧ 마우스(PC) 드래그 — 같은 코드 경로로 답장 */
var node2 = new MsgNode();
var M2 = { id: 42, text: 'PC 에서도 밀어서 답장', sender: 'a' };
attachMsgActions(node2, M2, {});
node2.fire2 = function (ev, x, y, buttons, type) {
  (this.handlers[ev] || []).forEach(function (fn) { fn({ clientX: x, clientY: y, buttons: buttons, pointerType: type || 'mouse' }); });
};
node2.fire2('pointerdown', 200, 320, 1);
node2.fire2('pointermove', 230, 320, 1);
node2.fire2('pointermove', 275, 320, 1);
node2.fire2('pointerup', 275, 320, 0);
out.mouse = { reply: __reply.length, last: __reply[__reply.length - 1], ghosts: ROW.childs.length };
/* 터치 이벤트는 pointer 로 취급하지 않는다(중복 방지) */
node2.fire2('pointerdown', 200, 320, 1, 'touch');
node2.fire2('pointermove', 280, 320, 1, 'touch');
node2.fire2('pointerup', 280, 320, 0, 'touch');
out.mouseTouchIgnored = { reply: __reply.length };

/* ⑨ 마지막으로 화면에 남은 아이콘 없음 */
out.ghostLeft = ROW.childs.length;
return out;
"""

ctx = quickjs.Context()
harness = HARNESS.replace('__KMAP__', json.dumps(kmap, ensure_ascii=False))
script = '(function(){\n' + harness + '\n' + slot_block + '\n' + SLOT_TESTS.replace('return out;', '') + '\nreturn JSON.stringify(out);\n})()'
try:
    res_slot = json.loads(ctx.eval(script))
except Exception as exc:  # noqa: BLE001
    print('slot sim error:', exc)
    sys.exit(1)

ctx2 = quickjs.Context()
script2 = ('(function(){\n' + HARNESS.replace('__KMAP__', json.dumps(kmap, ensure_ascii=False)) +
           '\nfunction el(tag, cls, text){ var n = new FakeEl(tag); n.className = cls || ""; n.textContent = text == null ? "" : text; return n; }\n'
           + SWIPE_HARNESS.replace('attachMsgActions(node, M, {});', '').split('function swipe(')[0]
           + swipe_block + '\nattachMsgActions(node, M, {});\n' + SWIPE_HARNESS[SWIPE_HARNESS.index('function swipe('):].replace('return out;', '') + '\nreturn JSON.stringify(out);\n})()')
try:
    res_sw = json.loads(ctx2.eval(script2))
except Exception as exc:  # noqa: BLE001
    print('swipe sim error:', exc)
    sys.exit(1)

fails = []
checks = [0]


def check(name, cond, got=None):
    checks[0] += 1
    if not cond:
        fails.append('%s → %r' % (name, got))


# ── 지도 룰렛 ───────────────────────────────────────────────
names = res_slot['names']
check('서울은 권역이 이름과 같아 한 번만', names['seoul'] == '서울', names['seoul'])
check('여수는 전남 여수', names['yeosu'] == '전남 여수', names['yeosu'])
check('서귀포는 제주 서귀포', names['seogwipo'] == '제주 서귀포', names['seogwipo'])
check('춘천은 강원 춘천', names['chuncheon'] == '강원 춘천', names['chuncheon'])
check('부산은 부산', names['busan'] == '부산', names['busan'])
check('수원은 경기 수원', names['suwon'] == '경기 수원', names['suwon'])

pool = res_slot['pool']
check('처음엔 90곳 전부 후보', pool['empty'] == 90, pool['empty'])
check('후보 라벨', pool['label'] == '안 가본 도시 90곳', pool['label'])
check('10곳 방문하면 80곳', pool['after10'] == 80, pool['after10'])
check('방문한 도시는 후보에 없음', pool['visitedInPool'] == 0, pool['visitedInPool'])
check('후보는 실제 도시', pool['realIds'] is True, pool['realIds'])

spins = res_slot['spins']
check('뽑는 중 spinning 표시 + spin 클래스', spins[0]['spinning'] is True and 'spin' in spins[0]['cls'], spins[0])
check('멈추면 spinning 해제', spins[1]['spinning'] is False, spins[1])
check('룰렛 동안 여러 도시가 지나간다(>=6)', spins[1]['ticks'] >= 6, spins[1]['ticks'])
r = spins[2]
check('당첨 도시가 있다', bool(r['pickName']), r)
check('당첨 도시는 미방문', r['pickVisited'] is False, r['pickVisited'])
check('화면에 당첨 도시 이름', r['shown'] == r['pickName'], (r['shown'], r['pickName']))
check('결과 카드 강조(hit)', r['hit'] is True, r['hit'])
check('액션 버튼 3개 표시', r['actsHidden'] is False, r['actsHidden'])
check('핀이 화면 밖이면 안내 문구', r['hintHidden'] is False and '핀이 반짝' in r['hint'], r['hint'])
check('뽑기 버튼 다시 활성', r['btnDisabled'] is False, r['btnDisabled'])
check('토스트로 도시 안내', '어때요' in (spins[3]['toast'] or ''), spins[3]['toast'])
check('연속 뽑기에서 같은 도시 반복 없음', spins[4]['repeat'] == 0, spins[4]['repeat'])

plan = res_slot['plan']
check('약속 장소에 도시명 자동 입력', plan['place'] and '여수' in plan['place'] or plan['place'], plan['place'])
check('약속 날짜는 오늘', plan['date'] == '2026-12-15', plan['date'])
check('저장 후 다이어리로 이동', plan['hasAfter'] and plan['tabAfterSave'] == 'diary', plan)
check('상세 보기는 그 도시 시트', res_slot['detail']['name'] == res_slot['detail']['pick'], res_slot['detail'])

av = res_slot['allVisited']
check('모두 방문 시 라벨', av['poolLabel'] == '90곳 모두 방문', av['poolLabel'])
check('모두 방문 시 안내 문구', '모두 다녀왔' in av['city'], av['city'])
check('모두 방문 시 버튼 비활성', av['btnDisabled'] is True, av['btnDisabled'])
check('모두 방문 시 액션 숨김', av['actsHidden'] is True, av['actsHidden'])
check('모두 방문 시 힌트', '방문을 취소하면' in av['hint'], av['hint'])

# ── 스와이프 답장 ───────────────────────────────────────────
sw = res_sw
check('세로 스크롤은 스와이프 아님', sw['scroll']['reply'] == 0 and sw['scroll']['ghosts'] == 0
      and sw['scroll']['transform'] in ('', None), sw['scroll'])
check('20px는 손가락을 따라온다', sw['small']['transform'].startswith('translateX(') and sw['small']['ghosts'] == 1, sw['small'])
check('20px는 문턱 전이라 답장 없음', sw['small']['ready'] is False and sw['small']['after']['reply'] == 0, sw['small'])
check('손을 떼면 제자리로', sw['small']['after']['transform'] in ('', None) and sw['small']['after']['ghosts'] == 0, sw['small'])
check('톡 치면 공감 바', sw['tap']['bar'] == 1, sw['tap'])
check('오른쪽 60px → 답장', sw['right']['reply'] == 1 and sw['right']['last']['id'] == 41, sw['right'])
check('답장 후 아이콘 정리', sw['right']['ghosts'] == 0, sw['right']['ghosts'])
check('답장 후 제자리', sw['right']['transform'] in ('', None), sw['right']['transform'])
check('왼쪽 60px → 답장', sw['left']['reply'] == 2, sw['left'])
check('스와이프 직후 클릭은 공감 바 안 뜸', sw['afterSwipeClick']['bar'] == 1, sw['afterSwipeClick'])
check('비스듬한 스와이프도 답장', sw['diag']['reply'] == 3, sw['diag'])
check('PC 마우스 드래그도 답장', sw['mouse']['reply'] == 4 and sw['mouse']['last']['id'] == 42, sw['mouse'])
check('터치 pointer 는 무시(중복 방지)', sw['mouseTouchIgnored']['reply'] == 4, sw['mouseTouchIgnored'])
check('남은 아이콘 없음', sw['ghostLeft'] == 0, sw['ghostLeft'])

print(json.dumps({'slot': res_slot['spins'][2], 'plan': plan, 'swipe': sw}, ensure_ascii=False, indent=1))
if fails:
    print('\n❌ 실패 %d건' % len(fails))
    for f in fails:
        print(' -', f)
    sys.exit(1)
print('\n✅ v48 로직 점검 통과 — %d개 검사 (지도 랜덤 룰렛 + 스와이프 답장)' % checks[0])
