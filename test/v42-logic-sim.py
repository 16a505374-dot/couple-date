#!/usr/bin/env python3
"""「토끼와 흑곰」 v42 자체 점검 — 실제 app.js 코드를 quickjs 로 그대로 돌린다.

검사 항목
  1) 보드 생성 300판 — 초기 매치 0 · 가능한 수 항상 존재 · 빈칸 0 · 특수블록 0
  2) 실제 gDoSwap 으로 200판 × 최대 200수 — 빈칸 0 · 남은 매치 0 · 점수/레벨 단조 증가
  3) 레벨업 — 목표 점수(gTarget) 넘을 때만 레벨업 · 이동 +7/+6/+5회(v69: Lv.13+ 3레벨마다 +5) · 배율 상승(상한 ×4.5)
  3-1) v69 고레벨 밸런스 — Lv.13+ 목표 2차 증가 · 배율 상한 · Lv.18+ 폭주 없음
  4) 특수 블록 — 4개 줄무늬 / 5개·ㄱ자 별 폭탄 생성 위치
  5) 폭탄 폭발 — 줄무늬는 줄 전체, 별은 3x3 이 함께 터짐
  6) ☀️ 날씨 — 90개 시·군 위경도 범위 · WMO 코드 → 아이콘/한글 · 지역 id 조회
  7) 🗓️ 약속 색상 — 6색 키 · 빈 값/모르는 값은 핑크 폴백

실행: python3 test/v42-logic-sim.py
"""
import json
import re
import sys

import quickjs

SRC = open('app.js', encoding='utf-8').read()
MAP_SRC = open('korea-map.js', encoding='utf-8').read()

fails = []
checks = 0


def ok(cond, label, extra=''):
    global checks
    checks += 1
    if not cond:
        fails.append(label + ((' — ' + str(extra)) if extra else ''))


def extract_fn(name):
    """`function name(...) { ... }` 본문을 중괄호 짝으로 잘라 낸다."""
    m = re.search(r'  (?:async )?function ' + re.escape(name) + r'\s*\(', SRC)
    if not m:
        raise SystemExit('함수를 찾지 못했어요: ' + name)
    start = m.start()
    body_start = SRC.index('{', m.end() - 1)
    depth = 0
    for k in range(body_start, len(SRC)):
        ch = SRC[k]
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                return SRC[start:k + 1]
    raise SystemExit('본문을 잘라내지 못했어요: ' + name)


def slice_between(start_marker, end_marker):
    i = SRC.index(start_marker)
    j = SRC.index(end_marker, i)
    return SRC[i:j]


# ── 실제 코드 조각 ──
G_BLOCK = slice_between('  var G = {', '  /* 손가락으로 밀면')
GAME_FNS = ['gIdx', 'gRow', 'gCol', 'gAdjacent', 'gRandType', 'gFormsMatchAt', 'gClearSpecs',
            'gNewGrid', 'gFindMatches', 'gSwapMakesMatch', 'gHasMove', 'gCollapse',
            'gMatchGroups', 'gPlanSpecials', 'gExpandClears', 'gTarget', 'gMult',
            'gResolve', 'gLevelCheck', 'gShuffle', 'gDoSwap', 'gDetonate', 'gBombTap',
            'gShakeFx', 'gWitchFx']
GAME_SRC = G_BLOCK + '\n' + '\n'.join(extract_fn(f) for f in GAME_FNS)

WX_SRC = slice_between('  var WX_TTL', '  async function wxFetch') + '\n' + extract_fn('wxCity') + '\n' + extract_fn('wxInfo')
PLAN_SRC = slice_between('  /* 🗓️ 약속 색상 태그', '  function planColorOfDay')
HOL_SRC = slice_between('  var HOLIDAYS = {', '  /* 그 달에 있는 공휴일') + '\n' + extract_fn('monthHolidayLine')
PLAN_COLOR = extract_fn('planColorKey')

STUBS = r"""
/* ── 화면·소리·DB 대신 쓰는 최소 스텁 (게임 로직만 실제 코드로 돌린다) ── */
var PAINT = 0, ANIM = 0, BURSTS = 0, SOUNDS = [], FLOATS = [], GEND = 0;
function waitMs() { return Promise.resolve(); }
function gPaint() { PAINT++; }
function gCellAnim() { ANIM++; }
function gBurst() { BURSTS++; }
function sfxFloat(t, k) { FLOATS.push([t, k]); }
function sfxMatch(c) { SOUNDS.push('match' + c); }
function sfxSpecial() { SOUNDS.push('special'); }
function sfxWitch() { SOUNDS.push('witch'); }
function el(tag, cls, text) {
  return { tag: tag, text: text || '', children: [], style: { setProperty: function () {} },
           classList: { add: function () {}, remove: function () {}, toggle: function () {} },
           appendChild: function (n) { this.children.push(n); }, setAttribute: function () {} };
}
function sfxLevelUp(l) { SOUNDS.push('level' + l); }
function sfxSwap() { SOUNDS.push('swap'); }
function sfxBounce() { SOUNDS.push('bounce'); }
function gHud() {}
function gLevelUpFx() {}
function gEnd() { GEND++; }
function gSaveBest() { return false; }   /* v69 — 이 시뮬레이터는 DB 저장을 하지 않는다 */
function gClearSel() {}
function gSlideMove() { return Promise.resolve(); }
function gSlideReset() {}
function gSlideResetAll() {}
function fmtNum(n) { return String(n); }
function pad2(n) { return (n < 10 ? '0' : '') + n; }
var S = { me: 'a', room: {} };
var SND = { bgmOn: true, sfxOn: true, playing: false };
var document = { querySelector: function () { return null; }, createElement: function () { return {}; } };
"""

ctx = quickjs.Context()
ctx.eval('var window = {};')
ctx.eval(MAP_SRC)
ctx.eval(STUBS)
ctx.eval(GAME_SRC)
ctx.eval(WX_SRC)
ctx.eval(PLAN_SRC)
ctx.eval(HOL_SRC)


def drain(limit=3000000):
    for _ in range(limit):
        if not ctx.execute_pending_job():
            return
    raise SystemExit('대기 중인 작업이 끝나지 않았어요 (limit %d)' % limit)


def js(expr):
    return ctx.eval(expr)


# ══════════ 1. 보드 생성 ══════════
bad_board = ctx.eval("""
(function () {
  var bad = { matches: 0, nomove: 0, blank: 0, spec: 0 };
  G.spec = [];
  for (var n = 0; n < 300; n++) {
    var built = gNewGrid();
    if (!built) bad.nomove++;
    if (gFindMatches().length) bad.matches++;
    for (var i = 0; i < G.N; i++) {
      if (G.grid[i] == null) bad.blank++;
      if (G.spec[i] != null) bad.spec++;
    }
    if (!gHasMove()) bad.nomove++;
  }
  return JSON.stringify(bad);
})()
""")
b = json.loads(bad_board)
ok(b['matches'] == 0, '보드 생성: 초기 매치가 남았다', b)
ok(b['nomove'] == 0, '보드 생성: 가능한 수가 없는 판이 있다', b)
ok(b['blank'] == 0, '보드 생성: 빈칸이 있다', b)
ok(b['spec'] == 0, '보드 생성: 처음부터 특수블록이 있다', b)

# ══════════ 2. 실제 gDoSwap 으로 길게 플레이 ══════════
ctx.eval("""
var PLAY = { games: 0, moves: 0, blanks: 0, resid: 0, scoreDrop: 0, lvDrop: 0,
             badSpecLen: 0, levelUps: 0, bonusMoves: 0, minBonus: 99, maxBonus: -1,
             maxScore: 0, maxLv: 1, lastMoves: 0 };
function findSwap() {
  for (var r = 0; r < G.R; r++) {
    for (var c = 0; c < G.C; c++) {
      var i = gIdx(r, c);
      if (c + 1 < G.C && gSwapMakesMatch(i, i + 1)) return [i, i + 1];
      if (r + 1 < G.R && gSwapMakesMatch(i, i + G.C)) return [i, i + G.C];
    }
  }
  return null;
}
async function playGame(seedGames) {
  G.on = true; G.started = true; G.mode = 'moves';
  G.score = 0; G.moves = G_START_MOVES; G.combo = 0; G.lv = 1; G.lastSwap = -1; G.busy = false;
  gNewGrid();
  var guard = 0;
  while (G.moves > 0 && guard++ < 400) {
    var sw = findSwap();
    if (!sw) { G.spec = G.spec; gNewGrid(); continue; }
    var beforeScore = G.score, beforeLv = G.lv, beforeMoves = G.moves;
    await gDoSwap(sw[0], sw[1]);
    PLAY.moves++;
    if (G.score < beforeScore) PLAY.scoreDrop++;
    if (G.lv < beforeLv) PLAY.lvDrop++;
    if (G.lv > beforeLv) {
      PLAY.levelUps += (G.lv - beforeLv);
      /* v69 — 레벨별 실제 보너스 이동을 모두 더해 기대값을 만진다 */
      var add = 0;
      for (var nl = beforeLv + 1; nl <= G.lv; nl++) {
        add += nl <= 12 ? Math.max(5, 8 - nl + 1) : (((nl - 13) % 3 === 0) ? 5 : 0);
      }
      var expect = beforeMoves - 1 + add;
      PLAY.bonusMoves += (G.moves - expect);
    }
    if (G.spec.length !== G.N) PLAY.badSpecLen++;
    for (var i = 0; i < G.N; i++) if (G.grid[i] == null) PLAY.blanks++;
    if (gFindMatches().length) PLAY.resid++;
    if (G.score > PLAY.maxScore) PLAY.maxScore = G.score;
    if (G.lv > PLAY.maxLv) PLAY.maxLv = G.lv;
  }
  PLAY.lastMoves = G.moves;
}
""")
ctx.eval("""
var PLAY_DONE = false;
(async function () {
  for (var g = 0; g < 200; g++) {
    PLAY.games++;
    await playGame(g);
  }
  PLAY_DONE = true;
})();
""")
drain()
ok(ctx.eval('PLAY_DONE') is True, '200판 플레이가 끝나지 않았다')
p = json.loads(ctx.eval('JSON.stringify(PLAY)'))
ok(p['blanks'] == 0, '플레이 중 빈칸이 생겼다', p['blanks'])
ok(p['resid'] == 0, '플레이 후에도 터질 매치가 남았다', p['resid'])
ok(p['scoreDrop'] == 0, '점수가 줄어든 수가 있다', p['scoreDrop'])
ok(p['lvDrop'] == 0, '레벨이 내려간 수가 있다', p['lvDrop'])
ok(p['badSpecLen'] == 0, '특수블록 배열 길이가 49가 아니다', p['badSpecLen'])
ok(p['levelUps'] > 0, '200판에서 레벨업이 한 번도 없었다', p['levelUps'])
ok(p['bonusMoves'] == 0, '레벨업 보너스 이동 기대값과 다르다', p['bonusMoves'])
ok(p['maxLv'] >= 2, '최고 레벨이 2 미만이다', p['maxLv'])
ok(p['maxScore'] >= 1200, '최고 점수가 Lv.2 목표(1200)에 못 미쳤다', p['maxScore'])
print('  · 200판 통계: 수 %d회 · 최고 %d점 · 최고 Lv.%d · 레벨업 %d회' % (p['moves'], p['maxScore'], p['maxLv'], p['levelUps']))

# ══════════ 3. 레벨 목표 · 배율 ══════════
tg = [ctx.eval('gTarget(%d)' % lv) for lv in range(1, 14)]
ok(tg[0] == 500 and tg[1] == 1200 and tg[2] == 2200, '레벨 목표가 브리프와 다르다', tg[:3])
ok(all(tg[i] < tg[i + 1] for i in range(len(tg) - 1)), '레벨 목표가 단조 증가가 아니다', tg)
mult = [ctx.eval('gMult(%d)' % lv) for lv in (1, 2, 3, 4, 9, 20)]
ok(abs(mult[0] - 1.0) < 1e-9 and abs(mult[1] - 1.2) < 1e-9 and abs(mult[2] - 1.5) < 1e-9,
   '배율 Lv.1 x1.0 / Lv.2 x1.2 / Lv.3 x1.5 가 아니다', mult)
ok(all(mult[i] <= mult[i + 1] for i in range(len(mult) - 1)), '배율이 단조 증가가 아니다', mult)
# v69 — Lv.13+ 목표 2차 증가 · 배율 상한 ×4.5
ok(tg[11] == 20200 and ctx.eval('gTarget(13)') == 23200 and ctx.eval('gTarget(14)') == 27700
   and ctx.eval('gTarget(15)') == 33700, 'Lv.13~15 목표가 2차 공식과 다르다', [ctx.eval('gTarget(%d)' % l) for l in (12, 13, 14, 15)])
ok(ctx.eval('gTarget(30)') > tg[12], 'Lv.30 목표가 Lv.13보다 크지 않다', ctx.eval('gTarget(30)'))
ok(abs(ctx.eval('gMult(12)') - 4.0) < 1e-9 and abs(ctx.eval('gMult(13)') - 4.3) < 1e-9
   and abs(ctx.eval('gMult(14)') - 4.5) < 1e-9 and abs(ctx.eval('gMult(60)') - 4.5) < 1e-9,
   'v69 배율 상한(×4.5)이 적용되지 않았다', [ctx.eval('gMult(%d)' % l) for l in (12, 13, 14, 60)])
ok(all(ctx.eval('gTarget(%d)' % l) < ctx.eval('gTarget(%d)' % (l + 1)) for l in range(1, 40)),
   'Lv.1~40 목표가 단조 증가가 아니다')

# 레벨업 시 이동 보너스 (v69 — Lv.2 +7, Lv.3 +6, Lv.4~12 +5, Lv.13+ 3레벨마다 +5)
ctx.eval("""
async function runLvCheck(lv, score) {
  G.on = true; G.started = true; G.mode = 'moves'; G.moves = 0; G.combo = 0; G.score = 0;
  G.lv = lv; G.moves = 5; G.score = score;
  await gLevelCheck();
  return [G.lv, G.moves];
}
var LVOUT = null;
""")
for lv, score, want_lv, want_bonus in [(1, 500, 2, 7), (1, 1200, 3, 7 + 6), (5, 4800, 6, 5), (8, 10200, 9, 5),
                                        (12, 20200, 13, 5), (13, 23200, 14, 0), (14, 27700, 15, 0), (15, 33700, 16, 5)]:
    ctx.eval("(async function(){ LVOUT = await runLvCheck(%d, %d); })();" % (lv, score))
    drain()
    got = json.loads(ctx.eval('JSON.stringify(LVOUT)'))
    ok(got[0] == want_lv, 'Lv.%d + %d점에서 레벨이 %d 가 아니다' % (lv, score, want_lv), got)
    ok(got[1] == 5 + want_bonus, '레벨업 보너스 이동이 %d 가 아니다' % want_bonus, got)

# 타임어택은 시간 +15초
ctx.eval("""
var TOUT = null;
(async function () {
  G.on = true; G.started = true; G.mode = 'time'; G.left = 20; G.lv = 1; G.score = 500; G.moves = 0;
  await gLevelCheck();
  TOUT = [G.lv, G.left];
})();
""")
drain()
t = json.loads(ctx.eval('JSON.stringify(TOUT)'))
ok(t == [2, 35], '타임어택 레벨업이 시간 +15초가 아니다', t)

# ══════════ 4. 특수 블록 생성 ══════════
spec_test = ctx.eval("""
(function () {
  function blank() { G.spec = []; for (var i = 0; i < G.N; i++) { G.spec[i] = null; } G.grid = new Array(G.N);
    for (var j = 0; j < G.N; j++) G.grid[j] = null; }
  function fill() { for (var i = 0; i < G.N; i++) if (G.grid[i] == null) G.grid[i] = 5; }
  var out = {};
  /* 가로 4개 */
  blank();
  for (var i = 0; i < G.N; i++) G.grid[i] = (i % 2 === 0) ? 0 : 1;
  for (var c = 0; c < 4; c++) G.grid[gIdx(3, c)] = 2;
  fill();
  for (var c2 = 0; c2 < 4; c2++) G.grid[gIdx(3, c2)] = 2;
  G.lastSwap = gIdx(3, 3);
  out.h4 = gPlanSpecials();
  /* 가로 5개 */
  blank();
  for (var i2 = 0; i2 < G.N; i2++) G.grid[i2] = (i2 % 2 === 0) ? 0 : 1;
  fill();
  for (var c3 = 1; c3 <= 5; c3++) G.grid[gIdx(2, c3)] = 3;
  G.lastSwap = -1;
  out.h5 = gPlanSpecials();
  /* 세로 4개 */
  blank();
  for (var i3 = 0; i3 < G.N; i3++) G.grid[i3] = (i3 % 2 === 0) ? 0 : 1;
  fill();
  for (var r = 1; r <= 4; r++) G.grid[gIdx(r, 4)] = 4;
  G.lastSwap = -1;
  out.v4 = gPlanSpecials();
  /* ㄱ자(T) — 가로 3 + 세로 3 이 한 칸에서 만남 */
  blank();
  for (var i4 = 0; i4 < G.N; i4++) G.grid[i4] = (i4 % 3 === 0) ? 0 : 2;
  fill();
  for (var c4 = 2; c4 <= 4; c4++) G.grid[gIdx(2, c4)] = 3;
  for (var r2 = 2; r2 <= 4; r2++) G.grid[gIdx(r2, 3)] = 3;
  G.lastSwap = -1;
  out.cross = gPlanSpecials();
  return JSON.stringify(out);
})()
""")
sp = json.loads(spec_test)
ok(len(sp['h4']) == 1 and sp['h4'][0]['kind'] == 'bear-r', '가로 4개 → 흑곰 폭탄(가로)이 아니다', sp['h4'])
ok(sp['h4'][0]['i'] == ctx.eval('gIdx(3,3)'), '가로 4개 폭탄이 방금 옮긴 칸에 생기지 않았다', sp['h4'])
ok(len(sp['h5']) == 1 and sp['h5'][0]['kind'] == 'witch', '가로 5개 → 토끼마녀 폭탄이 아니다', sp['h5'])
ok(len(sp['v4']) == 1 and sp['v4'][0]['kind'] == 'bear-c', '세로 4개 → 흑곰 폭탄(세로)이 아니다', sp['v4'])
ok(any(s['kind'] == 'witch' for s in sp['cross']), 'ㄱ자 매치 → 토끼마녀 폭탄이 아니다', sp['cross'])

# ══════════ 5. 폭탄 폭발 범위 · 연쇄 ══════════
boom = ctx.eval("""
(function () {
  function reset() {
    G.spec = []; G.grid = new Array(G.N);
    for (var i = 0; i < G.N; i++) { G.grid[i] = 1; G.spec[i] = null; }
  }
  reset(); G.spec[gIdx(3, 3)] = 'bear-r';
  var a = gExpandClears([gIdx(3, 3)]);
  var rowOk = a.cells.length === 7 && a.detonated === 1 && a.bears === 1;

  reset(); G.spec[gIdx(2, 2)] = 'witch';
  var b = gExpandClears([gIdx(2, 2)]);
  var witchOnly = b.cells.length;   /* 전부 같은 종류(1)라 3x3 + 같은 종류 = 한 판 전부 */

  /* 종류가 섞인 판에서 마녀 폭탄은 3x3 + 같은 종류만 */
  reset();
  for (var i2 = 0; i2 < G.N; i2++) G.grid[i2] = (i2 % 4 === 0) ? 2 : 1;
  G.spec[gIdx(3, 3)] = 'witch';
  var w = gExpandClears([gIdx(3, 3)]);

  /* 흑곰 → 마녀 연쇄 */
  reset();
  G.spec[gIdx(0, 0)] = 'bear-r';
  G.spec[gIdx(0, 5)] = 'witch';
  var c = gExpandClears([gIdx(0, 0)]);

  /* 마녀 안에 흑곰이 있으면 3x3 안의 흑곰도 연쇄 */
  reset();
  G.spec[gIdx(2, 2)] = 'witch';
  G.spec[gIdx(3, 3)] = 'bear-c';
  var d = gExpandClears([gIdx(2, 2)]);

  return JSON.stringify({
    rowOk: rowOk, rowLen: a.cells.length, witchAll: witchOnly,
    mixed: w.cells.length, mixedWitch: w.witches,
    chain: c.cells.length, chainDet: c.detonated, chainWitch: c.witches,
    nest: d.cells.length, nestDet: d.detonated
  });
})()
""")
bm = json.loads(boom)
ok(bm['rowOk'], '흑곰 폭탄이 가로 줄 7칸을 지우지 않는다', bm)
ok(bm['witchAll'] == 49, '한 종류뿐인 판에서 마녀 폭탄이 전부(49칸)를 지우지 않는다', bm)
ok(bm['mixed'] > 9, '마녀 폭탄이 3x3 + 같은 종류를 함께 지우지 않는다', bm)
ok(bm['mixedWitch'] == 1, '마녀 폭탄 발동 수가 1이 아니다', bm)
ok(bm['chain'] > 9 and bm['chainDet'] == 2 and bm['chainWitch'] == 1, '흑곰→마녀 연쇄 폭발이 아니다', bm)
ok(bm['nest'] > 9 and bm['nestDet'] == 2, '3x3 안의 흑곰이 연쇄로 터지지 않는다', bm)

# ══════════ 5-1. 폭탄 스왑 · 더블 탭 발동 ══════════
ctx.eval("""
async function bombSwapTest() {
  G.on = true; G.started = true; G.mode = 'moves'; G.score = 0; G.moves = 30; G.combo = 0; G.lv = 1;
  G.busy = false; G.lastSwap = -1;
  gNewGrid();
  for (var i = 0; i < G.N; i++) G.spec[i] = null;
  G.spec[24] = 'bear-r';
  await gDoSwap(24, 25);
  return { score: G.score, moves: G.moves, s24: G.spec[24], s25: G.spec[25],
           bombs: G.spec.filter(function (x) { return !!x; }).length,
           blanks: G.grid.filter(function (x) { return x == null; }).length,
           resid: gFindMatches().length };
}
async function bombTapTest() {
  G.on = true; G.started = true; G.mode = 'moves'; G.score = 0; G.moves = 30; G.combo = 0; G.lv = 1;
  G.busy = false; G.lastSwap = -1;
  gNewGrid();
  for (var i = 0; i < G.N; i++) G.spec[i] = null;
  G.spec[10] = 'witch';
  await gBombTap(10);
  return { score: G.score, moves: G.moves, bombs: G.spec.filter(function (x) { return !!x; }).length,
           blanks: G.grid.filter(function (x) { return x == null; }).length, resid: gFindMatches().length };
}
var SWAPOUT = null, TAPOUT = null;
""")
ctx.eval("(async function(){ SWAPOUT = await bombSwapTest(); })();")
drain()
ctx.eval("(async function(){ TAPOUT = await bombTapTest(); })();")
drain()
sw = json.loads(ctx.eval('JSON.stringify(SWAPOUT)'))
tp = json.loads(ctx.eval('JSON.stringify(TAPOUT)'))
ok(sw['score'] > 0, '흑곰 폭탄을 스왑했는데 점수가 안 올랐다', sw)
ok(sw['moves'] == 29, '폭탄 스왑이 수를 1 줄이지 않았다', sw)
ok(sw['s24'] is None and sw['s25'] is None, '바꾼 폭탄이 발동되지 않고 그 자리에 남았다', sw)
ok(sw['blanks'] == 0 and sw['resid'] == 0, '폭탄 발동 뒤 보드가 깨졌다', sw)
ok(tp['score'] > 0, '마녀 폭탄 더블 탭에 점수가 안 올랐다', tp)
ok(tp['moves'] >= 29, '더블 탭이 수를 1 줄이지 않았다', tp)   # 큰 점수로 레벨업하면 보너스 이동이 더해진다
ok(tp['blanks'] == 0 and tp['resid'] == 0, '더블 탭 발동 뒤 보드가 깨졌다', tp)

# ══════════ 6. 날씨 데이터 ══════════
wx = ctx.eval("""
(function () {
  var cities = KOREA_MAP.cities, bad = [], ids = {}, dup = [];
  for (var i = 0; i < cities.length; i++) {
    var c = cities[i];
    if (!(c.lat >= 33 && c.lat <= 38.7 && c.lng >= 124.5 && c.lng <= 132)) bad.push(c.name);
    if (ids[c.id]) dup.push(c.id);
    ids[c.id] = true;
  }
  return JSON.stringify({
    n: cities.length, bad: bad, dup: dup,
    daegu: wxCity('daegu') && wxCity('daegu').name,
    pohang: wxCity('pohang') && (wxCity('pohang').lat + ',' + wxCity('pohang').lng),
    none: wxCity('nope') === null,
    empty: wxCity('') === null,
    sunny: wxInfo(0), cloudy: wxInfo(3), rain: wxInfo(63), snow: wxInfo(73), thunder: wxInfo(95), unknown: wxInfo(999)
  });
})()
""")
w = json.loads(wx)
ok(w['n'] == 90, '시·군이 90개가 아니다', w['n'])
ok(not w['bad'], '대한민국 범위를 벗어난 좌표가 있다', w['bad'])
ok(not w['dup'], '도시 id 가 중복된다', w['dup'])
ok(w['daegu'] == '대구', 'daegu → 대구 조회 실패', w['daegu'])
ok(w['none'] and w['empty'], '없는 지역 id 가 null 이 아니다', w)
ok(w['sunny']['tx'] == '맑음' and '☀' in w['sunny']['em'], 'WMO 0 → ☀️ 맑음 이 아니다', w['sunny'])
ok(w['cloudy']['tx'] == '흐림', 'WMO 3 → 흐림 이 아니다', w['cloudy'])
ok('비' in w['rain']['tx'], 'WMO 63 → 비 가 아니다', w['rain'])
ok('눈' in w['snow']['tx'], 'WMO 73 → 눈 이 아니다', w['snow'])
ok('천둥' in w['thunder']['tx'], 'WMO 95 → 천둥번개 가 아니다', w['thunder'])
ok(w['unknown']['tx'] == '날씨', '모르는 WMO 코드 폴백이 이상하다', w['unknown'])

# ══════════ 7. 약속 색상 ══════════
pc = ctx.eval("""
JSON.stringify({
  keys: PLAN_COLOR_KEYS,
  pink: planColorKey({ color: '' }),
  unknown: planColorKey({ color: 'gold' }),
  blue: planColorKey({ color: 'blue' }),
  nullish: planColorKey(null),
  hexes: PLAN_COLOR_KEYS.map(function (k) { return PLAN_COLORS[k].hex; })
})
""")
c = json.loads(pc)
ok(c['keys'] == ['pink', 'blue', 'mint', 'amber', 'purple', 'orange'], '약속 색상 6색이 아니다', c['keys'])
ok(c['pink'] == 'pink' and c['nullish'] == 'pink' and c['unknown'] == 'pink', '색상 폴백이 핑크가 아니다', c)
ok(c['blue'] == 'blue', '유효한 색상이 그대로 유지되지 않는다', c)
ok(len(set(c['hexes'])) == 6, '색상 값이 겹친다', c['hexes'])

# ══════════ 8. 공휴일 ══════════
hol = json.loads(ctx.eval("""
(function () {
  var keys = Object.keys(HOLIDAYS).sort();
  function dow(ds) { var p = ds.split('-'); return new Date(+p[0], +p[1]-1, +p[2]).getDay(); }
  var bad = [], subs = [];
  keys.forEach(function (ds) {
    if (!/^\\d{4}-\\d{2}-\\d{2}$/.test(ds)) bad.push(ds);
    var p = ds.split('-');
    if (new Date(+p[0], +p[1]-1, +p[2]).getDate() !== +p[2]) bad.push(ds + ' (없는 날짜)');
    if (HOLIDAYS[ds][1].indexOf('대체') >= 0) { subs.push(ds); if (dow(ds) === 0 || dow(ds) === 6) bad.push(ds + ' (대체공휴일이 주말)'); }
  });
  return JSON.stringify({
    n2026: keys.filter(function (k) { return k.indexOf('2026') === 0; }).length,
    n2027: keys.filter(function (k) { return k.indexOf('2027') === 0; }).length,
    bad: bad, subs: subs.length,
    xmas26: holidayOf('2026-12-25'), seol27: holidayOf('2027-02-09'), chuseok26: holidayOf('2026-09-25'),
    none: holidayOf('2026-12-24'), empty: holidayOf(''),
    dec26: monthHolidayLine(2026, 11), feb27: monthHolidayLine(2027, 1), nov26: monthHolidayLine(2026, 10)
  });
})()
"""))
ok(hol['n2026'] == 22, '2026년 공휴일이 22일이 아니다', hol['n2026'])
ok(hol['n2027'] == 24, '2027년 공휴일이 24일이 아니다', hol['n2027'])
ok(not hol['bad'], '공휴일 날짜·대체공휴일 검사 실패', hol['bad'])
ok(hol['subs'] == 11, '대체공휴일이 11일(2026 4 + 2027 7)이 아니다', hol['subs'])
ok(hol['xmas26']['name'] == '크리스마스(기독탄신일)', '2026-12-25 성탄절이 아니다', hol['xmas26'])
ok(hol['seol27']['short'] == '설날 대체', '2027-02-09 설날 대체공휴일이 아니다', hol['seol27'])
ok(hol['chuseok26']['name'] == '추석', '2026-09-25 추석이 아니다', hol['chuseok26'])
ok(hol['none'] is None and hol['empty'] is None, '공휴일이 아닌 날이 null 이 아니다', hol)
ok('25일 성탄절' in hol['dec26'], '2026년 12월 공휴일 줄이 이상하다', hol['dec26'])
ok('7일 설날' in hol['feb27'] and '9일 설날 대체' in hol['feb27'], '2027년 2월 공휴일 줄이 이상하다', hol['feb27'])
ok(hol['nov26'] == '', '공휴일 없는 달에 빈 문자열이 아니다', hol['nov26'])

# ══════════ 결과 ══════════
print('검사 %d개 · 실패 %d개' % (checks, len(fails)))
for f in fails:
    print('  ✗ ' + f)
if fails:
    sys.exit(1)
print('  ✓ 게임 로직 · 날씨 데이터 · 약속 색상 모두 통과')
