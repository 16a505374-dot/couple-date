# -*- coding: utf-8 -*-
"""v51 로직·렌더 자체 점검 — 실제 app.js 의 함수를 떼어 내 quickjs 로 실행한다.

1) planTimeKey / planTimeText — 'HH:MM' 저장 형식과 '오후 6:30' 표시 형식
   (빈 값·null·망가진 값은 모두 '' 로 안전하게)
2) planSortRows — 같은 날이면 시간순, 종일·미정은 그날 맨 뒤, 같은 시간이면 만든 순
3) renderPlanList — 날짜 고른 목록 / 다가오는 약속 목록 둘 다 시간순인지
4) planNode — 시간이 있으면 '⏰ 오후 6:30' 한 줄, 없으면 그 줄 자체가 없는지
5) openPlanSheet — ⏰ 시간 칸(input[type=time])·「종일/미정」 버튼·자주 쓰는 시간 칩이
   실제로 붙고, 칩/비우기 버튼이 시간 칸을 바꾸는지 (390px 레이아웃 점검용 HTML 도 같이 뽑는다)

실행: python3 test/v51-logic-sim.py
"""
import json
import os
import sys

import quickjs

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
app = open(os.path.join(ROOT, 'app.js'), encoding='utf-8').read()
css = open(os.path.join(ROOT, 'style.css'), encoding='utf-8').read()


def fn(name, src=app):
    """`  function name(...) { ... }` 를 중괄호 세기로 정확히 잘라 낸다."""
    start = src.index('  function ' + name + '(')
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


NAMES = ['pad2', 'todayStr', 'parseYMD', 'ymd', 'addDays', 'dayDiff', 'el',
         'splitNick', 'nickOf', 'nameOf', 'emojiOf', 'nickLine', 'defaultEmoji',
         'planTimeKey', 'planTimeText', 'planTimeSort', 'planSortRows',
         'planColorKey', 'mdLabel', 'shortDow', 'planDdayLabel',
         'planNode', 'renderPlanList', 'whoChips', 'openPlanSheet']

pieces = [fn(n) for n in NAMES]
pieces.append(app[app.index('  var ANIMAL_PRESETS'):app.index('  function defaultEmoji')])
pieces.append(app[app.index('  var PLAN_COLORS = {'):app.index('  function planColorKey')])
pieces.append(app[app.index("  var DOW = ["):app.index('  function shortDow')])

for need, label in [('f-time-row', 'time row in the plan sheet'),
                    ('pc-time', 'time line in the plan card'),
                    ('planSortRows', 'time-aware sorting')]:
    assert need in '\n'.join(pieces), 'missing v51 code: ' + label

HARNESS = r"""
/* ── 최소 DOM 스텁: 트리를 HTML 로 되살릴 수 있게 한다 ── */
function Node(tag) {
  this.tag = tag; this._cls = ''; this.kids = []; this.attrs = {}; this.styleProps = {};
  this.type = ''; this.value = ''; this._text = '';
  this._on = {};
  this._cl = [];
  var self = this;
  this.style = { setProperty: function (k, v) { self.styleProps[k] = v; } };
  this.classList = {
    add: function (c) { if (self._cl.indexOf(c) < 0) self._cl.push(c); self._syncCls(); },
    remove: function (c) { var i = self._cl.indexOf(c); if (i >= 0) self._cl.splice(i, 1); self._syncCls(); },
    toggle: function (c, force) {
      var has = self._on_has(c);
      var want = (force === undefined) ? !has : !!force;
      if (want) this.add(c); else this.remove(c);
      return want;
    },
    contains: function (c) { return self._on_has(c); }
  };
  this._on_has = function (c) {
    return String(self._cls || '').split(/\s+/).indexOf(c) >= 0;
  };
  this._syncCls = function () {
    var base = String(self._cls || '').split(/\s+/).filter(function (x) { return x && !self._isToggle(x); });
    self._cls = base.concat(self._cl).join(' ');
  };
  this._isToggle = function (c) { return self._cl.indexOf(c) >= 0 || c === 'on'; };
  this.appendChild = function (c) { self.kids.push(c); return c; };
  this.setAttribute = function (k, v) { self.attrs[k] = String(v); };
  this.getAttribute = function (k) { return self.attrs[k]; };
  this.addEventListener = function (ev, h) { self._on[ev] = h; };
  this.click = function () { if (self._on.click) return self._on.click({ stopPropagation: function () {} }); };
  this.querySelectorAll = function () { return []; };
}
Object.defineProperty(Node.prototype, 'className', {
  get: function () { return this._cls; },
  set: function (v) { this._cls = v || ''; }
});
Object.defineProperty(Node.prototype, 'textContent', {
  get: function () {
    if (this._text != null && this._text !== '') return this._text;
    return this.kids.map(function (k) { return k.textContent; }).join('');
  },
  set: function (v) { this._text = (v == null ? '' : String(v)); this.kids = []; }
});
function esc(s) {
  return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}
function html(n) {
  var at = '';
  if (n._cls) at = ' class="' + esc(n._cls) + '"';
  Object.keys(n.attrs).forEach(function (k) { at += ' ' + k + '="' + esc(n.attrs[k]) + '"'; });
  if (n.type) at += ' type="' + esc(n.type) + '"';
  if (n.tag === 'input' || n.tag === 'button') at += ' value="' + esc(n.value || '') + '"';
  var st = Object.keys(n.styleProps).map(function (k) { return k + ':' + n.styleProps[k]; }).join(';');
  if (st) at += ' style="' + esc(st) + '"';
  var inner = (n._text != null && n._text !== '') ? esc(n._text) : n.kids.map(html).join('');
  var body = (n.tag === 'input') ? '' : inner;
  return '<' + n.tag + at + '>' + body + '</' + n.tag + '>';
}
var __els = {};
function $(sel) { return __els[sel] || null; }
var document = {
  createElement: function (t) { return new Node(t); },
  createTextNode: function (t) { var n = new Node('#text'); n.textContent = t; return n; },
  querySelector: function () { return null; },
  querySelectorAll: function () { return []; }
};
function el(tag, cls, text) { var n = new Node(tag); n.className = cls || ''; n.textContent = (text == null ? '' : text); return n; }
function openSheet() {}
function closeSheet() {}
function sheetScrollToFieldSoon() {}
var __toasts = [];
function toast(t) { __toasts.push(t); }
var __saves = [];
var sb = {
  from: function () {
    return {
      update: function (row) { return { eq: function () { __saves.push({ kind: 'update', row: row }); return { error: null }; } }; },
      insert: function (row) { __saves.push({ kind: 'insert', row: row }); return { error: null }; }
    };
  }
};
async function reloadPlans() {}
function renderPlanCalendar() {}
var S = { me: 'a', code: 'test', room: { nick_a: '유진 🐻', nick_b: '은지 🐰' },
          plans: [], diaries: [], dyY: 2026, dyM: 11, dyDate: '' };
"""

TESTS = r"""
var out = { key: {}, text: {}, order: {}, cards: {}, sheet: {}, sheetEdit: {}, sheetHtml: '', cardHtml: '' };

/* ── 1) 저장 형식 · 표시 형식 ── */
out.key.normal = planTimeKey('18:30');
out.key.oneDigit = planTimeKey('9:05');
out.key.pad = planTimeKey('09:05');
out.key.empty = planTimeKey('');
out.key.nullv = planTimeKey(null);
out.key.undef = planTimeKey(undefined);
out.key.bad = planTimeKey('25:00');
out.key.badmin = planTimeKey('12:75');
out.key.legacy = planTimeKey('저녁');       /* 옛 자유 입력이 섞여도 안 터지게 */
out.key.sortNone = planTimeSort(null);
out.key.sortVal = planTimeSort('9:05');

out.text.evening = planTimeText('18:30');
out.text.nine = planTimeText('09:00');
out.text.noon = planTimeText('12:00');
out.text.midnight = planTimeText('00:05');
out.text.noonHalf = planTimeText('12:30');
out.text.none = planTimeText('');
out.text.legacy = planTimeText(null);

/* ── 2) 정렬 ── */
var rowsIn = [
  { id: 7, plan_date: '2026-12-20', plan_time: '', title: '종일 데이트' },
  { id: 3, plan_date: '2026-12-20', plan_time: '19:00', title: '저녁' },
  { id: 9, plan_date: '2026-12-20', plan_time: '12:00', title: '점심' },
  { id: 5, plan_date: '2026-12-20', plan_time: null, title: '옛 약속(시간 없음)' },
  { id: 4, plan_date: '2026-12-20', plan_time: '19:00', title: '같은 시간 나중 id' },
  { id: 1, plan_date: '2026-12-19', plan_time: '23:00', title: '전날 밤' }
];
out.order.sameDay = planSortRows(rowsIn).map(function (r) { return r.id; });
out.order.untouched = rowsIn.map(function (r) { return r.id; });     /* 원본은 그대로 */
out.order.upcoming = planSortRows(rowsIn.filter(function (r) { return r.plan_date >= '2026-12-20'; }))
  .map(function (r) { return r.id; });

/* ── 3) renderPlanList — 날짜 고른 목록 ── */
__els['#dyPlanList'] = new Node('div');
__els['#dyPlanHead'] = new Node('div');
S.plans = rowsIn;
S.dyDate = '2026-12-20';
renderPlanList();
var host = __els['#dyPlanList'];
var cards = host.kids.filter(function (k) { return k._cls === 'plan-card'; });
out.order.listTitle = cards.map(function (c) {
  var t = null;
  c.kids.forEach(function (body) {
    if (body._cls !== 'pc-body') return;
    body.kids.forEach(function (row) {
      if (row._cls === 'pc-top') row.kids.forEach(function (x) { if (x._cls === 'pc-title') t = x.textContent; });
    });
  });
  return t;
});
out.order.headNow = __els['#dyPlanHead'].textContent;
out.cards.timeLine = (function () {
  var found = [];
  cards.forEach(function (c) {
    c.kids.forEach(function (body) {
      if (body._cls !== 'pc-body') return;
      body.kids.forEach(function (row) { if (row._cls === 'pc-time') found.push(row.textContent); });
    });
  });
  return found;
})();

/* ── 4) 다가오는 약속 목록도 시간순 ── */
S.dyDate = '';
renderPlanList();
out.order.headUpcoming = __els['#dyPlanHead'].textContent;
out.order.upcomingListIds = __els['#dyPlanList'].kids.filter(function (k) { return k._cls === 'plan-card'; }).length;

/* ── 5) planNode 한 장 HTML (시간 있음/없음) ── */
out.cardHtml = html(planNode({ id: 99, plan_date: '2026-12-20', plan_time: '18:30',
  title: '은지 생일 저녁', place: '황리단길', memo: '예약 6시 30분', color: 'purple', sender: 'b' }));
out.noTimeCardHtml = html(planNode({ id: 98, plan_date: '2026-12-20',
  title: '종일 데이트', color: 'mint', sender: 'a' }));

/* ── 6) openPlanSheet — 새 약속 / 고치기 ── */
function sheetFields(node) {
  var res = { time: null, clear: null, chips: [], label: null };
  function hasCls(n, c) { return String(n._cls || '').split(/\s+/).indexOf(c) >= 0; }
  (function walk(n) {
    n.kids.forEach(function (k) {
      if (k.tag === 'input' && k.type === 'time') res.time = k;
      if (hasCls(k, 'f-time-clear')) res.clear = k;
      if (hasCls(k, 'f-time-chips')) res.chips = k.kids;
      if (k.tag === 'label' && String(k.textContent).indexOf('시간') >= 0) res.label = k.textContent;
      walk(k);
    });
  })(node);
  return res;
}
__els['#sheetBody'] = new Node('div');
S.dyDate = '2026-12-20';
openPlanSheet(null, null, {});
var wrapNew = __els['#sheetBody'].kids[0];
var fNew = sheetFields(wrapNew);
out.sheet.label = fNew.label;
out.sheet.timeType = fNew.time ? fNew.time.type : null;
out.sheet.timeValueNew = fNew.time ? fNew.time.value : null;
out.sheet.timeStep = fNew.time ? fNew.time.step : null;
out.sheet.clearText = fNew.clear ? fNew.clear.textContent : null;
out.sheet.clearOnNew = fNew.clear ? fNew.clear._on_has('on') : null;
out.sheet.chipTimes = fNew.chips.map(function (c) { return c.getAttribute('data-time'); });
out.sheet.chipLabels = fNew.chips.map(function (c) { return c.textContent; });
out.sheet.chipOnNew = fNew.chips.map(function (c) { return c._on_has('on'); });

/* 칩을 톡 치면 시간 칸이 채워지고 그 칩만 켜진다 */
fNew.chips[1].click();
out.sheet.afterChipValue = fNew.time.value;
out.sheet.afterChipOn = fNew.chips.map(function (c) { return c._on_has('on'); });
out.sheet.afterChipClearOn = fNew.clear._on_has('on');

/* 「종일/미정」을 누르면 다시 비워진다 */
fNew.clear.click();
out.sheet.afterClearValue = fNew.time.value;
out.sheet.afterClearChipOn = fNew.chips.map(function (c) { return c._on_has('on'); });
out.sheet.afterClearClearOn = fNew.clear._on_has('on');

out.sheetHtml = html(wrapNew);

/* 고치기 시트 — 저장된 시간이 그대로 채워지고 그 칩이 켜진다 */
openPlanSheet({ id: 42, plan_date: '2026-12-21', plan_time: '18:30', title: '저녁 약속',
  place: '집 앞', memo: '', color: 'mint', sender: 'a' }, null, {});
var fEdit = sheetFields(__els['#sheetBody'].kids[0]);
out.sheetEdit.timeValue = fEdit.time.value;
out.sheetEdit.chipOn = fEdit.chips.map(function (c) { return c._on_has('on'); });
out.sheetEdit.clearOn = fEdit.clear._on_has('on');

/* 옛 행(plan_time 없음/NULL)을 고치면 빈 칸 + 종일/미정 켜짐 */
openPlanSheet({ id: 43, plan_date: '2026-12-22', title: '옛 약속', color: 'pink', sender: 'a' }, null, {});
var fOld = sheetFields(__els['#sheetBody'].kids[0]);
out.sheetEdit.legacyValue = fOld.time.value;
out.sheetEdit.legacyClearOn = fOld.clear._on_has('on');
"""

boot = HARNESS + '\n'.join(pieces) + TESTS + '\n'
ctx = quickjs.Context()
ctx.eval('var __RESULT__ = (function(){' + boot + '\nreturn out;})();')
r = json.loads(ctx.eval('JSON.stringify(__RESULT__)'))

fails = []


def check(label, got, want):
    ok = got == want
    print(('  ✓ ' if ok else '  ✗ ') + label + ' → ' + repr(got) + ('' if ok else ' (기대 ' + repr(want) + ')'))
    if not ok:
        fails.append(label)


print('[1] 저장 형식 planTimeKey')
check("'18:30' 그대로", r['key']['normal'], '18:30')
check("'9:05' → '09:05'", r['key']['oneDigit'], '09:05')
check("'09:05' 그대로", r['key']['pad'], '09:05')
check("빈 값 → ''", r['key']['empty'], '')
check('null → \'\'', r['key']['nullv'], '')
check("undefined → ''", r['key']['undef'], '')
check("'25:00' → ''", r['key']['bad'], '')
check("'12:75' → ''", r['key']['badmin'], '')
check("옛 자유 입력 '저녁' → ''", r['key']['legacy'], '')
check('정렬키: 시간 없음 → 99:99', r['key']['sortNone'], '99:99')
check("정렬키: '9:05' → 09:05", r['key']['sortVal'], '09:05')

print('[2] 표시 형식 planTimeText')
check("'18:30' → 오후 6:30", r['text']['evening'], '오후 6:30')
check("'09:00' → 오전 9:00", r['text']['nine'], '오전 9:00')
check("'12:00' → 오후 12:00", r['text']['noon'], '오후 12:00')
check("'00:05' → 오전 12:05", r['text']['midnight'], '오전 12:05')
check("'12:30' → 오후 12:30", r['text']['noonHalf'], '오후 12:30')
check('빈 값 → 안 보임', r['text']['none'], '')
check('null → 안 보임', r['text']['legacy'], '')

print('[3] 같은 날 시간순 정렬 planSortRows')
check('12/19 밤 → 12/20 12:00 → 19:00(id3) → 19:00(id4) → 종일·옛 약속(id5·id7)', r['order']['sameDay'], [1, 9, 3, 4, 5, 7])
check('입력 배열은 건드리지 않음', r['order']['untouched'], [7, 3, 9, 5, 4, 1])
check('날짜 먼저 → 그다음 시간(종일은 id 순으로 뒤)', r['order']['upcoming'], [9, 3, 4, 5, 7])

print('[4] 목록 렌더 renderPlanList')
check('날짜 목록 순서(제목)', r['order']['listTitle'], ['점심', '저녁', '같은 시간 나중 id', '옛 약속(시간 없음)', '종일 데이트'])
check('날짜 목록 머리말', r['order']['headNow'], '🗓️ 12월 20일 (일) 약속')
check('카드의 ⏰ 줄은 시간 있는 3개만', r['cards']['timeLine'], ['⏰ 오후 12:00', '⏰ 오후 7:00', '⏰ 오후 7:00'])
check('다가오는 약속 머리말', r['order']['headUpcoming'], '🗓️ 다가오는 약속')
check('다가오는 목록 카드 수(오늘 12/15 이후 6개)', r['order']['upcomingListIds'], 6)

print('[5] 약속 카드 HTML')
check('카드에 ⏰ 오후 6:30', '⏰ 오후 6:30' in r['cardHtml'], True)
check('pc-time 클래스', 'class="pc-time"' in r['cardHtml'], True)
check('시간 없는 카드에는 ⏰ 줄 없음', 'pc-time' not in r['noTimeCardHtml'], True)

print('[6] 약속 시트 — ⏰ 시간 칸')
check('라벨', r['sheet']['label'], '⏰ 시간 (안 써도 돼요)')
check('input type=time', r['sheet']['timeType'], 'time')
check('5분 단위 step', r['sheet']['timeStep'], 300)
check('새 약속은 빈 시간', r['sheet']['timeValueNew'], '')
check('「종일/미정」 버튼', r['sheet']['clearText'], '종일/미정')
check('새 약속이면 종일/미정 켜짐', r['sheet']['clearOnNew'], True)
check('자주 쓰는 시간 칩', r['sheet']['chipTimes'], ['12:00', '18:30', '20:00'])
check('칩 표시(점심/저녁/밤)', r['sheet']['chipLabels'], ['점심 12:00', '저녁 6:30', '밤 8:00'])
check('처음엔 켜진 칩 없음', r['sheet']['chipOnNew'], [False, False, False])
check('저녁 칩 → 시간 칸 18:30', r['sheet']['afterChipValue'], '18:30')
check('저녁 칩만 켜짐', r['sheet']['afterChipOn'], [False, True, False])
check('시간이 차면 종일/미정 꺼짐', r['sheet']['afterChipClearOn'], False)
check('종일/미정 → 시간 비움', r['sheet']['afterClearValue'], '')
check('비우면 칩 다 꺼짐', r['sheet']['afterClearChipOn'], [False, False, False])
check('비우면 종일/미정 다시 켜짐', r['sheet']['afterClearClearOn'], True)

print('[7] 고치기 시트 — 저장된 시간 복원')
check('18:30 그대로 채워짐', r['sheetEdit']['timeValue'], '18:30')
check('저녁 칩 켜짐', r['sheetEdit']['chipOn'], [False, True, False])
check('종일/미정 꺼짐', r['sheetEdit']['clearOn'], False)
check('옛 행(시간 없음)은 빈 칸', r['sheetEdit']['legacyValue'], '')
check('옛 행은 종일/미정 켜짐', r['sheetEdit']['legacyClearOn'], True)

GEN = os.path.join(HERE, '_gen')
os.makedirs(GEN, exist_ok=True)

# 390px 아이폰 시트 폭에서 시간 칸이 넘치지 않는지 눈으로 보는 점검용 페이지
sheet_page = os.path.join(GEN, 'v51-sheet-preview.html')
doc = u"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>v51 약속 시트 시간 칸 미리보기 (390px)</title>
<style>%s</style>
<style>body{margin:0;background:#efe6dc;font-family:-apple-system,'Apple SD Gothic Neo',system-ui,sans-serif}
.frame{width:390px;margin:0 auto;background:#fff;min-height:100vh;padding:14px 16px 30px;box-sizing:border-box}
.sheet{position:static !important;transform:none !important;visibility:visible !important;width:390px;margin:0 auto;box-sizing:border-box}
#sheetBody{overflow:visible !important;padding:0 16px !important}
</style>
</head><body>
<div class="frame">
<div class="sheet on"><div class="grab"></div><div id="sheetBody">%s</div></div>
</div>
<div class="frame" style="margin-top:16px">
  <div style="font-weight:800;font-size:13px;color:#8b6a4f;margin-bottom:8px">🗓️ 약속 카드 (시간 포함)</div>
  %s
</div>
</body></html>""" % (css, r['sheetHtml'], r['cardHtml'])
open(sheet_page, 'w', encoding='utf-8').write(doc)
print('\n미리보기: ' + os.path.relpath(sheet_page, ROOT))

print('\n결과: ' + ('모두 통과' if not fails else str(len(fails)) + '건 실패'))
sys.exit(1 if fails else 0)
