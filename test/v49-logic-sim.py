# -*- coding: utf-8 -*-
"""v49 로직·렌더 자체 점검 — 실제 app.js 의 함수를 떼어 내 quickjs 로 실행한다.

1) authDaysMap(): 그 날짜의 일기·약속 sender 를 a·b 한 번씩만 모으는지
   (같은 사람이 여러 개 써도 1개, 둘 다면 둘 다, sender 없는 옛 글은 제외)
2) renderPlanCalendar(): 날짜 칸 DOM — 숫자 옆 .dy-auth 안에 동물 이모지가
   a→b 순서로 들어가고, 작성자 없는 날은 예전 그대로(.dy-num 하나)인지
3) 위 렌더 결과를 test/v49-cal-preview.html 로 떨궈 레이아웃 점검(v49-layout-check.py)에 넘긴다.

실행: python3 test/v49-logic-sim.py
"""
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


NAMES = ['pad2', 'todayStr', 'parseYMD', 'ymd', 'splitNick', 'nameOf', 'emojiOf',
         'defaultEmoji', 'nickOf', 'planDaysMap', 'diaryDaysMap', 'authDaysMap',
         'authSides', 'mdLabel', 'planColorOfDay', 'planColorKey', 'dyInitCal', 'renderPlanCalendar']

pieces = [fn(n) for n in NAMES]
# 상수 블록
pieces.append(app[app.index('  var ANIMAL_PRESETS'):app.index('  function defaultEmoji')])
pieces.append(app[app.index('  var PLAN_COLORS = {'):app.index('  function planColorKey')])
pieces.append(app[app.index("  var DOW = ["):app.index('  function shortDow')])

for need, label in [('dy-auth', 'cell author chips in renderPlanCalendar'),
                    ('authDaysMap', 'author day map')]:
    assert need in '\n'.join(pieces), 'missing v49 code: ' + label

HARNESS = r"""
/* ── 최소 DOM 스텁: 만든 트리를 HTML 로 되살릴 수 있게 한다 ── */
function Node(tag) {
  this.tag = tag; this._cls = ''; this._text = null; this.kids = []; this.attrs = {}; this.styleProps = {};
  var self = this;
  this.style = { setProperty: function (k, v) { self.styleProps[k] = v; } };
  this.classList = {
    add: function () {}, remove: function () {}, toggle: function () {}, contains: function () { return false; }
  };
  this.appendChild = function (c) { self.kids.push(c); return c; };
  this.setAttribute = function (k, v) { self.attrs[k] = String(v); };
  this.addEventListener = function () {};
  this.textContent = { toString: function () { return ''; } };
}
function setText(n, v) { n._text = v; n.kids = []; }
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
  if (n._cls) at += ' class="' + esc(n._cls) + '"';
  Object.keys(n.attrs).forEach(function (k) { at += ' ' + k + '="' + esc(n.attrs[k]) + '"'; });
  var st = Object.keys(n.styleProps).map(function (k) { return k + ':' + n.styleProps[k]; }).join(';');
  if (st) at += ' style="' + esc(st) + '"';
  var inner = (n._text != null && n._text !== '') ? esc(n._text) : n.kids.map(html).join('');
  return '<' + n.tag + at + '>' + inner + '</' + n.tag + '>';
}
var __grid = new Node('div');
__grid._cls = 'cal-grid';
var document = {
  createElement: function (t) { return new Node(t); },
  querySelector: function () { return null; },
  querySelectorAll: function () { return []; }
};
function el(tag, cls, text) { var n = new Node(tag); n.className = cls || ''; n.textContent = (text == null ? '' : text); return n; }
var __els = { '#dyCalGrid': __grid };
function $(sel) { return __els[sel] || null; }
function holidayOf() { return null; }         /* 공휴일은 v42 기능 — 여기선 비운다 */
var __holNote = [];
function renderHolidayNote(y, mo) { __holNote.push(y + '-' + mo); }
var S = { me: 'a', room: { nick_a: '유진 🐻', nick_b: '은지 🐰' }, plans: [], diaries: [], dyY: 2026, dyM: 11, dyDate: '' };
"""

TESTS = r"""
var out = { map: {}, cells: {}, aria: {}, html: '' };

/* ── 1) authDaysMap ── */
S.diaries = [
  { id: 1, entry_date: '2026-12-01', sender: 'a' },   /* 같은 사람 여러 개 */
  { id: 2, entry_date: '2026-12-01', sender: 'a' },
  { id: 3, entry_date: '2026-12-01', sender: 'b' },   /* 같은 날 둘 다 */
  { id: 4, entry_date: '2026-12-05', sender: 'b' },
  { id: 5, entry_date: '2026-12-06', sender: null },  /* 옛 글: 작성자 없음 */
  { id: 6, entry_date: '2026-12-07' }                 /* sender 컬럼 자체가 없음 */
];
S.plans = [
  { id: 11, plan_date: '2026-12-03', sender: 'b' },
  { id: 12, plan_date: '2026-12-03', sender: 'b' },   /* 중복 */
  { id: 13, plan_date: '2026-12-20', sender: 'a' },   /* 일기 없이 약속만 */
  { id: 14, plan_date: null, sender: 'a' }
];
var m = authDaysMap();
out.map.d1 = authSides(m['2026-12-01']);
out.map.d3 = authSides(m['2026-12-03']);
out.map.d5 = authSides(m['2026-12-05']);
out.map.d6 = authSides(m['2026-12-06']);
out.map.d7 = authSides(m['2026-12-07']);
out.map.d20 = authSides(m['2026-12-20']);
out.map.emptyDays = Object.keys(m).sort();

/* ── 2) renderPlanCalendar 셀 DOM ── */
S.dyY = 2026; S.dyM = 11;
renderPlanCalendar();
function cells() { return __grid.kids; }
var byDate = {};
cells().forEach(function (c) { byDate[c.attrs['data-date']] = c; });
function authOf(cell) {
  var hit = null;
  cell.kids.forEach(function (k) { if (k._cls === 'dy-main') hit = k; });
  if (!hit) return null;
  var au = null, num = null;
  hit.kids.forEach(function (k) { if (k._cls === 'dy-auth') au = k; if (k._cls === 'dy-num') num = k; });
  return { num: num ? num.textContent : null, cls: hit._cls,
           icons: au ? au.kids.map(function (i) { return i.textContent; }) : [] };
}
out.cells.d1 = authOf(byDate['2026-12-01']);
out.cells.d3 = authOf(byDate['2026-12-03']);
out.cells.d5 = authOf(byDate['2026-12-05']);
out.cells.d20 = authOf(byDate['2026-12-20']);
out.cells.d6 = authOf(byDate['2026-12-06']);
/* 작성자 없는 날은 예전 그대로: .dy-main 없이 .dy-num 하나 */
var plain = byDate['2026-12-25'];
out.cells.plainKids = plain.kids.map(function (k) { return k._cls || k.tag; });
out.cells.plainText = plain.textContent;
out.aria.d1 = byDate['2026-12-01'].attrs['aria-label'];
out.aria.d25 = byDate['2026-12-25'].attrs['aria-label'];
out.cells.today = byDate[ymd(new Date())] ? true : false;
out.cells.count = cells().length;

/* ── 3) 두 달(1월)도 같은 규칙인지 + 달 이동 후에도 유지 ── */
S.plans = S.plans.concat([{ id: 21, plan_date: '2026-11-30', sender: 'b' }]);
S.dyM = 10; renderPlanCalendar();
var prev = __grid.kids.filter(function (c) { return c.attrs['data-date'] === '2026-11-30'; })[0];
out.cells.cross = authOf(prev);

/* ── 4) 미리보기 HTML (레이아웃 점검용) ── */
S.dyM = 11; renderPlanCalendar();
out.html = __grid.kids.map(html).join('');
out.gridClass = __grid._cls;
"""

boot = HARNESS + '\n'.join(pieces) + TESTS
ctx = quickjs.Context()
ctx.eval('var __RESULT__ = (function(){' + boot + '\nreturn out;})();')
data = ctx.get('__RESULT__')
res = data.json() if hasattr(data, 'json') else data
import json
r = json.loads(ctx.eval('JSON.stringify(__RESULT__)'))

fails = []


def check(label, got, want):
    ok = got == want
    print(('  ✓ ' if ok else '  ✗ ') + label + ' → ' + repr(got) + ('' if ok else ' (기대 ' + repr(want) + ')'))
    if not ok:
        fails.append(label)


print('[1] authDaysMap — 그날 쓴 사람 모으기')
check('12/01 일기 a·a·b → a,b (중복 제거)', r['map']['d1'], ['a', 'b'])
check('12/03 약속 b·b → b', r['map']['d3'], ['b'])
check('12/05 일기 b → b', r['map']['d5'], ['b'])
check('12/06 sender null → 없음', r['map']['d6'], [])
check('12/07 sender 컬럼 없음 → 없음', r['map']['d7'], [])
check('12/20 약속 a → a', r['map']['d20'], ['a'])
check('작성자 있는 날짜만 (빈 plan_date 제외)', r['map']['emptyDays'],
      ['2026-12-01', '2026-12-03', '2026-12-05', '2026-12-20'])

print('[2] renderPlanCalendar — 날짜 칸 DOM')
check('12/01 숫자 유지 + 🐻🐰', r['cells']['d1'], {'num': '1', 'cls': 'dy-main', 'icons': ['🐻', '🐰']})
check('12/03 약속만 쓴 상대 🐰', r['cells']['d3'], {'num': '3', 'cls': 'dy-main', 'icons': ['🐰']})
check('12/05 🐰', r['cells']['d5'], {'num': '5', 'cls': 'dy-main', 'icons': ['🐰']})
check('12/20 🐻', r['cells']['d20'], {'num': '20', 'cls': 'dy-main', 'icons': ['🐻']})
check('12/06 작성자 없음 → 아이콘 없음', r['cells']['d6'], None)
check('12/25 예전 그대로 .dy-num 하나', r['cells']['plainKids'], ['dy-num'])
check('12/25 숫자 텍스트', r['cells']['plainText'], '25')
check('칸 수(2026-12 달력 35칸)', r['cells']['count'], 35)
print('[3] 접근성 라벨')
check('12/01 라벨에 쓴 사람', r['aria']['d1'], '12월 1일 일기 쓴 사람 유진·은지')
check('12/25 라벨은 그대로', r['aria']['d25'], '12월 25일')
print('[4] 이웃 달 이동')
check('11/30(지난달 칸)도 🐰', r['cells']['cross'], {'num': '30', 'cls': 'dy-main', 'icons': ['🐰']})

GEN = os.path.join(HERE, '_gen')
os.makedirs(GEN, exist_ok=True)
preview = os.path.join(GEN, 'v49-cal-preview.html')
doc = u"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>v49 달력 작성자 미리보기</title>
<style>%s</style>
<style>body{margin:0;background:#fffaf3;font-family:-apple-system,'Apple SD Gothic Neo',system-ui,sans-serif}
#v-diary{padding:0}</style>
</head><body>
<div id="v-diary">
  <div class="card mini-cal">
    <div class="cal-head"><b>2026년 12월</b><div class="nav"></div></div>
    <div class="cal-dow"><span>일</span><span>월</span><span>화</span><span>수</span><span>목</span><span>금</span><span>토</span></div>
    <div class="cal-grid" id="dyCalGrid">%s</div>
    <div class="dy-cal-foot"><span><i class="pl"></i>약속</span><span><i class="di"></i>일기</span><span class="dy-auth-legend">🐻🐰 쓴 사람</span></div>
  </div>
</div>
</body></html>""" % (css, r['html'])
open(preview, 'w', encoding='utf-8').write(doc)
print('\n미리보기: ' + os.path.relpath(preview, ROOT))

# 브라우저 레이아웃 점검(v49-layout-check)에 넘길 조각 — 달력 그리드 + 범례만
frag = os.path.join(GEN, 'v49-cal-fragment.html')
open(frag, 'w', encoding='utf-8').write(
    '<div class="card mini-cal"><div class="cal-head"><b>2026년 12월</b><div class="nav"></div></div>'
    '<div class="cal-dow"><span>일</span><span>월</span><span>화</span><span>수</span><span>목</span><span>금</span><span>토</span></div>'
    '<div class="cal-grid" id="dyCalGrid">' + r['html'] + '</div>'
    '<div class="dy-cal-foot"><span><i class="pl"></i>약속</span><span><i class="di"></i>일기</span>'
    '<span class="dy-auth-legend">🐻🐰 쓴 사람</span></div></div>')
print('조각: ' + os.path.relpath(frag, ROOT))

print('\n결과: ' + ('모두 통과' if not fails else str(len(fails)) + '건 실패'))
sys.exit(1 if fails else 0)
