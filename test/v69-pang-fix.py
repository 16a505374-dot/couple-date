#!/usr/bin/env python3
"""「토끼와 흑곰」 v69 흑곰팡 수정 자체 점검 — 실제 app.js 코드를 quickjs 로 그대로 돌린다.

진단(2026-12-21 새벽)에서 찾은 두 가지 결정적 문제를 고친 뒤를 검증한다.
  1) 고레벨 밸런스 — Lv.13+ 목표 2차 증가 · 배율 상한 ×4.5 · Lv.13+ 보너스 3레벨마다 +5
     · 레벨업 대기 350ms · Lv.18 / 37,708점 / 남은 수 30 에서 500수 넘게 폭주하지 않고 판이 끝난다
  2) 중간 최고점 자동 저장(gSaveBest) — 레벨업(debounce 700ms) · 닫기/한 판 끝(즉시)
     · 이미 저장한 값보다 클 때만 · integer 상한 2,147,483,647 가드 · gEnd 신기록 판정 유지
  3) 3×3·4×4 같은 블록 — gResolve 무한 루프 없이 정리 · 40회 상한 · try/finally 로 G.busy 복구
  4) 기존 동작(특수 블록 · 점수 · 레벨업 순서) 회귀 없음

실행: python3 test/v69-pang-fix.py
"""
import json
import re
import sys

import quickjs

SRC = open('app.js', encoding='utf-8').read()

fails = []
checks = 0


def ok(cond, label, extra=''):
    global checks
    checks += 1
    if not cond:
        fails.append(label + ((' — ' + str(extra)) if extra else ''))


def extract_fn(name):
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


def slice_between(a, b):
    i = SRC.index(a)
    j = SRC.index(b, i)
    return SRC[i:j]


# ── 실제 코드 조각 ──
# 게임 상태 · 레벨 표 · gTarget/gMult · v69 gSaveBest 도우미까지 들어 있는 블록
G_BLOCK = slice_between('  /* v69 — 최고점·최고 레벨 자동 저장 값', '  /* 손가락으로 밀면')
GAME_FNS = ['gIdx', 'gRow', 'gCol', 'gAdjacent', 'gRandType', 'gFormsMatchAt', 'gClearSpecs',
            'gNewGrid', 'gFindMatches', 'gSwapMakesMatch', 'gHasMove', 'gCollapse',
            'gMatchGroups', 'gPlanSpecials', 'gExpandClears', 'gResolve', 'gLevelCheck',
            'gShuffle', 'gDoSwap', 'gDetonate', 'gBombTap', 'gBombPlan', 'gUseItem',
            'gShakeFx', 'gWitchFx', 'gEnd']
GAME_SRC = G_BLOCK + '\n' + '\n'.join(extract_fn(f) for f in GAME_FNS)

STUBS = r"""
var WAITS = [], WAIT_TOTAL = 0, LEVELUP_SND = [];
var DB = { calls: [], failNext: false };
var sb = {
  from: function (t) {
    return {
      update: function (upd) {
        var row = { t: t, upd: JSON.parse(JSON.stringify(upd)) };
        return {
          eq: function (col, code) {
            row.col = col; row.code = code;
            DB.calls.push(row);
            if (DB.failNext) { DB.failNext = false; return Promise.resolve({ error: { message: 'boom' } }); }
            return Promise.resolve({ error: null });
          }
        };
      }
    };
  }
};
var TIMERS = [], TID = 0;
function setTimeout(fn, ms) { TID++; TIMERS.push({ id: TID, fn: fn, ms: ms }); return TID; }
function clearTimeout(id) { TIMERS = TIMERS.filter(function (t) { return t.id !== id; }); }
function clearInterval() {}
function runTimers() { var l = TIMERS.slice(); TIMERS = []; l.forEach(function (t) { t.fn(); }); }
function waitMs(ms) { WAITS.push(ms); WAIT_TOTAL += ms; return Promise.resolve(); }
function gPaint() {}
function gCellAnim() {}
function gBurst() {}
function sfxFloat() {}
function sfxMatch() {}
function sfxSpecial() {}
function sfxWitch() {}
function sfxLevelUp(l) { LEVELUP_SND.push(l); }
function sfxSwap() {}
function sfxBounce() {}
function sfxItem() {}
function sfxFanfare() {}
function bgmStop() {}
function gHud() {}
function gLevelUpFx() {}
function gClearSel() {}
function gSlideMove() { return Promise.resolve(); }
function gSlideReset() {}
function gSlideResetAll() {}
function fmtNum(n) { return String(n); }
function pad2(n) { return n; }
var TOASTS = [];
function toast(m) { TOASTS.push(m); }
function lotEnsure() {}
function lotTakeItem() {}
function openLot() {}
function lotGrantBonus() { return true; }
function renderQuickBar() {}
function renderGameCard() {}
function gBoardRows() { return {}; }
function nameOf() { return '은지'; }
function partnerSide() { return 'b'; }
function el(tag, cls, text) {
  return { tag: tag, text: text || '', children: [], style: { setProperty: function () {} },
           classList: { add: function () {}, remove: function () {}, toggle: function () {} },
           appendChild: function () {}, setAttribute: function () {} };
}
var ELS = {};
function $(sel) {
  if (!ELS[sel]) ELS[sel] = { textContent: '', hidden: false, style: {}, appendChild: function () {}, classList: { toggle: function () {} } };
  return ELS[sel];
}
var LOT = { inv: { bear: 1, witch: 1, moves: 1 } };
var LOT_PANG_SCORE = 1500, LOT_BONUS_MAX = 3;
var S = { me: 'a', room: { score_a: 0, score_b: 0, level_a: 1, level_b: 1 }, code: 'solo-v69test' };
var SND = { bgmOn: true, sfxOn: true, playing: false };
var document = { querySelector: function () { return null; }, querySelectorAll: function () { return []; },
                 addEventListener: function () {} };
var window = { addEventListener: function () {} };
"""

ctx = quickjs.Context()
ctx.eval(STUBS)
ctx.eval(GAME_SRC)


def drain(limit=8000000):
    for _ in range(limit):
        if not ctx.execute_pending_job():
            return
    raise SystemExit('대기 중인 작업이 끝나지 않았어요')


def js(expr):
    return ctx.eval(expr)


def reset_db():
    ctx.eval("DB.calls = []; TIMERS = []; TOASTS = []; WAITS = []; WAIT_TOTAL = 0; LEVELUP_SND = [];")


# ══════════ 1. 고레벨 밸런스 수치 ══════════
print('1. Lv.13+ 목표 · 배율 상한 · 보너스 간격')
tg = [js('gTarget(%d)' % l) for l in range(1, 31)]
ok(tg[0] == 500 and tg[1] == 1200 and tg[2] == 2200, 'Lv.1~3 목표가 그대로다', tg[:3])
ok(tg[12] == 23200 and tg[13] == 27700 and tg[14] == 33700 and tg[15] == 41200,
   'Lv.13~16 목표가 20200+3000d+750d(d-1) 과 다르다', tg[12:16])
ok(all(tg[i] < tg[i + 1] for i in range(len(tg) - 1)), 'Lv.1~30 목표가 단조 증가가 아니다', tg)
gaps = [tg[i + 1] - tg[i] for i in range(12, 29)]
ok(all(gaps[i] <= gaps[i + 1] for i in range(len(gaps) - 1)), 'Lv.13+ 목표 간격이 커지지 않는다(2차 아님)', gaps)
mult = [js('gMult(%d)' % l) for l in (1, 2, 12, 13, 14, 15, 30, 100)]
ok(abs(mult[0] - 1.0) < 1e-9 and abs(mult[1] - 1.2) < 1e-9, 'Lv.1~2 배율이 그대로다', mult)
ok(abs(mult[2] - 4.0) < 1e-9 and abs(mult[3] - 4.3) < 1e-9, 'Lv.12 ×4.0 / Lv.13 ×4.3 이 아니다', mult)
ok(max(mult) <= 4.5 + 1e-9 and abs(mult[-1] - 4.5) < 1e-9, '배율 상한 ×4.5 가 적용되지 않았다', mult)

# gLevelCheck — 보너스 간격 · 대기 350ms · 레벨업 시 중간 저장
js("""
async function runLvCheck(lv, score, mode) {
  G.on = true; G.started = true; G.mode = mode || 'moves';
  G.lv = lv; G.score = score; G.moves = 5; G.left = 20; G.combo = 0; G.timer = null;
  G.busy = false; G.lastSwap = -1;
  gBestBaseline();
  await gLevelCheck();
  return [G.lv, G.moves, G.left];
}
var LVOUT = null;
""")
reset_db()
lv_cases = [(1, 500, 'moves', 2, 12), (1, 1200, 'moves', 3, 18), (5, 4800, 'moves', 6, 10),
            (8, 10200, 'moves', 9, 10), (12, 20200, 'moves', 13, 10),
            (13, 23200, 'moves', 14, 5), (14, 27700, 'moves', 15, 5), (15, 33700, 'moves', 16, 10),
            (16, 41200, 'moves', 17, 5), (18, 60700, 'moves', 19, 10)]
for lv, score, mode, want_lv, want_moves in lv_cases:
    reset_db()
    ctx.eval("(async function(){ LVOUT = await runLvCheck(%d, %d, '%s'); })();" % (lv, score, mode))
    drain()
    got = json.loads(ctx.eval('JSON.stringify(LVOUT)'))
    ok(got[0] == want_lv, 'Lv.%d + %d점에서 레벨이 %d 가 아니다' % (lv, score, want_lv), got)
    ok(got[1] == want_moves, 'Lv.%d 레벨업 보너스 이동이 %d 가 아니다' % (want_lv, want_moves), got)
    waits = json.loads(ctx.eval('JSON.stringify(WAITS)'))
    ok(waits and max(waits) <= 350, 'Lv.%d 레벨업 대기가 350ms 보다 길다' % want_lv, waits)
    calls = json.loads(ctx.eval('JSON.stringify(DB.calls)'))
    ok(len(calls) == 0, 'debounce 전에 DB 호출이 나갔다', calls)
    ctx.eval('runTimers();')
    drain()
    calls = json.loads(ctx.eval('JSON.stringify(DB.calls)'))
    ok(len(calls) == 1, '레벨업 중간 저장이 DB 1회로 나가지 않았다', calls)
    if calls:
        ok(calls[0]['upd'].get('score_a') == score and calls[0]['upd'].get('level_a') == want_lv,
           '레벨업 중간 저장 값이 다르다', calls[0])

# 타임어택은 Lv.13 부터 3레벨마다 시간 +15초
reset_db()
ctx.eval("(async function(){ LVOUT = await runLvCheck(12, 20200, 'time'); })();")
drain()
t = json.loads(ctx.eval('JSON.stringify(LVOUT)'))
ok(t == [13, 5, 35], '타임어택 Lv.13 도달이 시간 +15초가 아니다', t)
reset_db()
ctx.eval("(async function(){ LVOUT = await runLvCheck(13, 23200, 'time'); })();")
drain()
t2 = json.loads(ctx.eval('JSON.stringify(LVOUT)'))
ok(t2 == [14, 5, 20], '타임어택 Lv.14 보너스는 시간 +0초여야 한다', t2)

# ══════════ 2. Lv.18+ 폭주 없음 ══════════
print('2. Lv.18+ 레벨업 폭주 시뮬레이션')
ctx.eval(r"""
function findBest() {
  var best = null, bestV = 0;
  for (var r = 0; r < G.R; r++) for (var c = 0; c < G.C; c++) {
    var i = gIdx(r, c), cand = [];
    if (c + 1 < G.C) cand.push(i + 1);
    if (r + 1 < G.R) cand.push(i + G.C);
    for (var k = 0; k < cand.length; k++) {
      var j = cand[k];
      var t = G.grid[i]; G.grid[i] = G.grid[j]; G.grid[j] = t;
      var m = gFindMatches(); var v = 0;
      if (m.length) { v = m.length * 10; var gs = gMatchGroups();
        for (var q = 0; q < gs.length; q++) v += gs[q].cells.length >= 5 ? 60 : (gs[q].cells.length === 4 ? 35 : 0);
        if (G.spec[i] || G.spec[j]) v += 40; }
      t = G.grid[i]; G.grid[i] = G.grid[j]; G.grid[j] = t;
      if (v > bestV) { bestV = v; best = [i, j]; }
    }
  }
  return best;
}
var SIM = null;
async function longGame(capMoves, startLv, startScore, startMoves) {
  G.on = true; G.started = true; G.mode = 'moves';
  G.score = startScore || 0; G.moves = startMoves || G_START_MOVES; G.combo = 0;
  G.lv = startLv || 1; G.lastSwap = -1; G.busy = false; G.timer = null;
  G.grid = []; G.spec = [];
  gNewGrid();
  gBestBaseline();
  var played = 0, maxLv = G.lv, maxScore = G.score, lvUps = 0;
  while (played < capMoves && G.moves > 0 && G.started) {
    var sw = findBest();
    if (!sw) { gNewGrid(); continue; }
    var beforeLv = G.lv;
    await gDoSwap(sw[0], sw[1]);
    played++;
    if (G.lv > beforeLv) lvUps += (G.lv - beforeLv);
    if (G.lv > maxLv) maxLv = G.lv;
    if (G.score > maxScore) maxScore = G.score;
    if (!isFinite(G.score) || G.score > 1e15) break;
  }
  SIM = { played: played, lv: G.lv, maxLv: maxLv, score: G.score, maxScore: maxScore,
          moves: G.moves, lvUps: lvUps, finished: G.moves <= 0 || !G.started,
          busy: G.busy };
  return SIM;
}
""")
reset_db()
# 은지 실제 기록과 같은 상태: Lv.18 / 37,708점 / 남은 수 30
ctx.eval("(async function(){ await longGame(4000, 18, 37708, 30); })();")
drain()
sim = json.loads(ctx.eval('JSON.stringify(SIM)'))
print('   · Lv.18 / 37,708점 / 30수 →', sim)
ok(sim['finished'], 'Lv.18 / 37,708점 판이 끝나지 않았다(폭주)', sim)
ok(sim['played'] <= 120, 'Lv.18 / 30수 판이 120수 넘게 늘어졌다', sim)
ok(sim['maxLv'] <= 22, 'Lv.18 시작 판의 최고 레벨이 22를 넘었다', sim)
ok(sim['busy'] is False, '판이 끝난 뒤 G.busy 가 풀리지 않았다', sim)
ok(isinstance(sim['score'], (int, float)) and sim['score'] < 2147483647, '점수가 정수 상한을 넘었다', sim)

# Lv.1 부터 최선의 수로 여러 판 — 모두 정상 종료하고 레벨이 폭주하지 않는다
ctx.eval("""
var SIMS = [];
(async function () {
  for (var k = 0; k < 12; k++) { await longGame(4000, 1, 0, 30); SIMS.push(SIM); }
})();
""")
reset_db()
# 위 함수는 이미 실행됐을 수 있으므로(동기 호출 전) 안전하게 다시 실행
drain()
sims = json.loads(ctx.eval('JSON.stringify(SIMS)'))
if len(sims) != 12:
    ctx.eval("""
    var SIMS = [];
    (async function () {
      for (var k = 0; k < 12; k++) { await longGame(4000, 1, 0, 30); SIMS.push(SIM); }
    })();
    """)
    drain()
    sims = json.loads(ctx.eval('JSON.stringify(SIMS)'))
ok(len(sims) == 12, 'Lv.1 시뮬레이션 12판이 돌지 않았다', len(sims))
if sims:
    ok(all(s['finished'] for s in sims), 'Lv.1 시작 판 중 끝나지 않은 판이 있다', sims)
    ok(max(s['maxLv'] for s in sims) <= 22, 'Lv.1 시작 판의 최고 레벨이 22를 넘었다', max(s['maxLv'] for s in sims))
    ok(max(s['maxScore'] for s in sims) < 300000, 'Lv.1 시작 판 점수가 비정상적으로 크다', max(s['maxScore'] for s in sims))
    print('   · Lv.1 12판: 최고 Lv.%d · 최고 %d점 · 평균 %d수' % (
        max(s['maxLv'] for s in sims), max(s['maxScore'] for s in sims),
        sum(s['played'] for s in sims) // len(sims)))

# ══════════ 3. 중간 최고점 자동 저장 ══════════
print('3. gSaveBest — 중간 저장 · 중복 방지 · 정수 상한 · gEnd 신기록')
ctx.eval("""
function setSaveState(score, lv, room) {
  G.on = true; G.started = true; G.mode = 'moves'; G.score = score; G.lv = lv;
  G.moves = 30; G.combo = 0; G.timer = null; G.busy = false; G.lastSwap = -1;
  S.code = 'solo-v69test'; S.me = 'a';
  S.room = room || { score_a: 0, score_b: 0, level_a: 1, level_b: 1 };
  gBestBaseline();
}
var SAVEOUT = null;
""")
# (a) 레벨업 gLevelCheck → debounce 700ms 뒤 1회 저장
reset_db()
ctx.eval("setSaveState(20200, 12, { score_a: 100, score_b: 90000, level_a: 10, level_b: 18 });")
ctx.eval("(async function(){ await gLevelCheck(); })();")
drain()
ok(len(json.loads(ctx.eval('JSON.stringify(DB.calls)'))) == 0, 'debounce 전에 DB 호출이 나갔다')
ctx.eval('runTimers();')
drain()
calls = json.loads(ctx.eval('JSON.stringify(DB.calls)'))
ok(len(calls) == 1 and calls[0]['upd'].get('score_a') == 20200 and calls[0]['upd'].get('level_a') == 13,
   '레벨업 중간 저장이 최고 기록을 넘는 항목만 저장하지 않았다', calls)
ok(js('S.room.score_b') == 90000 and js('S.room.level_b') == 18, '상대(b) 기록을 건드렸다')
# (a-2) 이미 더 높은 점수가 DB 에 있으면 레벨만 올려 저장한다
reset_db()
ctx.eval("setSaveState(20200, 12, { score_a: 30000, score_b: 0, level_a: 10, level_b: 1 });")
ctx.eval("(async function(){ await gLevelCheck(); })();")
drain()
ctx.eval('runTimers();')
drain()
calls = json.loads(ctx.eval('JSON.stringify(DB.calls)'))
ok(len(calls) == 1 and calls[0]['upd'] == {'level_a': 13}, '이미 더 높은 점수일 때 레벨만 저장하지 않았다', calls)
# (a-3) 다음 테스트를 위해 DB 최고 기록을 낮춘 방으로 리셋
reset_db()
ctx.eval("setSaveState(20200, 13, { score_a: 20200, score_b: 0, level_a: 13, level_b: 1 });")
ctx.eval('gBestSent = { code: S.code, score: 20200, lv: 13 };')
# (b) 이미 저장한 값보다 작거나 같으면 다시 쓰지 않는다
reset_db()
js("G.score = 20100; gSaveBest(false);")
ok(len(json.loads(ctx.eval('JSON.stringify(DB.calls)'))) == 0 and js('TIMERS.length') == 0,
   '이전 저장값보다 작은데 새 DB 호출을 예약했다')
# (c) 점수만 더 오르면 즉시(immediate) 저장
reset_db()
js("G.score = 25000; gSaveBest(true);")
drain()
calls = json.loads(ctx.eval('JSON.stringify(DB.calls)'))
ok(len(calls) == 1 and calls[0]['upd'] == {'score_a': 25000}, '즉시 저장 payload 가 다르다', calls)
# (d) integer 상한 가드 — 2,147,483,647 로 자른다
reset_db()
js("G.score = 3000000000; G.lv = 13; gSaveBest(true);")
drain()
calls = json.loads(ctx.eval('JSON.stringify(DB.calls)'))
ok(len(calls) == 1 and calls[0]['upd'].get('score_a') == 2147483647, 'integer 상한으로 자르지 않았다', calls)
ok(js('S.room.score_a') == 2147483647, 'S.room 에 상한 초과 값이 들어갔다', js('S.room.score_a'))
reset_db()
js("gSaveBest(true);")
ok(len(json.loads(ctx.eval('JSON.stringify(DB.calls)'))) == 0, '상한에 이미 닿았는데 반복 저장한다')
# (e) 레벨도 integer 상한
reset_db()
js("G.score = 0; G.lv = 5000000000; gSaveBest(true);")
drain()
calls = json.loads(ctx.eval('JSON.stringify(DB.calls)'))
ok(len(calls) == 1 and calls[0]['upd'].get('level_a') == 2147483647, '레벨 integer 상한 가드가 없다', calls)
# (f) gEnd — 중간 저장으로 S.room 이 이미 올라가 있어도 '신기록!' 판정 유지 + 즉시 저장
reset_db()
ctx.eval("""
setSaveState(500, 3, { score_a: 100, score_b: 900, level_a: 2, level_b: 5 });
G.started = true;
gSaveBest(false);      /* 첫 레벨업 저장이 이미 S.room 을 500 / Lv.3 으로 올려 둔 상태 */
runTimers();
(async function () {
  await gEnd();
  SAVEOUT = { title: ELS['#gameOverTitle'].textContent, score: ELS['#gameOverScore'].textContent,
              lv: ELS['#gameOverLv'].textContent, msg: ELS['#gameOverMsg'].textContent,
              busy: G.busy, started: G.started };
})();
""")
drain()
so = json.loads(ctx.eval('JSON.stringify(SAVEOUT)'))
ok(so['title'] == '🎉 신기록!', 'gEnd 가 중간 저장 뒤에도 신기록 판정을 유지하지 못했다', so)
ok(so['busy'] is False and so['started'] is False, 'gEnd 뒤 상태가 이상하다', so)
ok('최고점을 넘었어요' in so['msg'], 'gEnd 신기록 문구가 다르다', so['msg'])
# (g) 한 판 점수가 최고 기록보다 낮으면 저장하지 않는다
reset_db()
ctx.eval("""
setSaveState(50, 1, { score_a: 100, score_b: 900, level_a: 2, level_b: 5 });
G.started = true;
(async function () { await gEnd(); SAVEOUT = { title: ELS['#gameOverTitle'].textContent, msg: ELS['#gameOverMsg'].textContent }; })();
""")
drain()
so2 = json.loads(ctx.eval('JSON.stringify(SAVEOUT)'))
ok(so2['title'] == '한 판 끝!', '최고 기록보다 낮은 판이 신기록으로 나왔다', so2)
ok(len(json.loads(ctx.eval('JSON.stringify(DB.calls)'))) == 0, '낮은 판인데 DB 호출이 나갔다')
# (h) b 계정은 score_b / level_b 로 저장
reset_db()
js("setSaveState(777, 4); S.me = 'b'; gBestBaseline(); gSaveBest(true);")
drain()
calls = json.loads(ctx.eval('JSON.stringify(DB.calls)'))
ok(len(calls) == 1 and calls[0]['upd'] == {'score_b': 777, 'level_b': 4}, 'b 계정 저장 컬럼이 다르다', calls)

# ══════════ 4. 3×3 · 4×4 같은 블록 — gResolve 무한 루프 차단 ══════════
print('4. 3×3 · 4×4 블록 gResolve 무한 루프 방어')
ctx.eval(r"""
var RM = null, MATCH_CALLS = 0;
var _gFindMatches = gFindMatches;
gFindMatches = function () { MATCH_CALLS++; return _gFindMatches(); };
async function runResolveCase(size, withBombs) {
  G.on = true; G.started = true; G.mode = 'moves';
  G.score = 0; G.lv = 1; G.moves = 10; G.combo = 0; G.busy = false; G.lastSwap = -1;
  G.grid = new Array(G.N); G.spec = new Array(G.N);
  for (var i = 0; i < G.N; i++) { G.grid[i] = (i % 2); G.spec[i] = null; }
  for (var r = 2; r < 2 + size; r++) for (var c = 2; c < 2 + size; c++) G.grid[gIdx(r, c)] = 3;
  if (withBombs) G.spec[gIdx(0, 1)] = 'bear-r';
  MATCH_CALLS = 0;
  await gResolve();
  RM = { size: size, matchCalls: MATCH_CALLS, score: G.score, lv: G.lv,
         resid: _gFindMatches().length, blanks: G.grid.filter(function (x) { return x == null; }).length,
         badSpec: G.spec.length !== G.N, specCount: G.spec.filter(function (x) { return !!x; }).length,
         combos: G.combo };
}
""")
for size in (3, 4):
    reset_db()
    ctx.eval("(async function(){ await runResolveCase(%d, false); })();" % size)
    drain()
    rm = json.loads(ctx.eval('JSON.stringify(RM)'))
    print('   · %d×%d →' % (size, size), rm)
    ok(rm['matchCalls'] <= 42, '%d×%d 에서 gResolve 가 40회 상한을 거의 넘었다' % (size, size), rm)
    ok(rm['resid'] == 0, '%d×%d 정리 뒤에도 매치가 남았다' % (size, size), rm)
    ok(rm['blanks'] == 0, '%d×%d 정리 뒤 빈칸이 생겼다' % (size, size), rm)
    ok(rm['badSpec'] is False, '%d×%d 뒤 G.spec 길이가 깨졌다' % (size, size), rm)
    ok(rm['score'] > 0, '%d×%d 매치인데 점수가 0이다' % (size, size), rm)
    ok(rm['specCount'] <= 49, '%d×%d 뒤 폭탄이 비정상이다' % (size, size), rm)

# 3×3 + 다른 부분에 폭탄
reset_db()
ctx.eval("(async function(){ await runResolveCase(3, true); })();")
drain()
rm = json.loads(ctx.eval('JSON.stringify(RM)'))
ok(rm['matchCalls'] <= 42 and rm['resid'] == 0 and rm['blanks'] == 0, '3×3 + 폭탄 케이스가 이상하다', rm)

# 위 일회성 테스트에서 gResolve 무한 루프가 없었는지: 3×3 판 200회 반복도 상한 안에 끝난다
reset_db()
ctx.eval("""
var LOOP_DONE = 0, LOOP_BAD = 0;
(async function () {
  for (var k = 0; k < 200; k++) {
    G.on = true; G.started = true; G.mode = 'moves';
    G.score = 0; G.lv = 1; G.moves = 10; G.combo = 0; G.busy = false; G.lastSwap = -1;
    G.grid = new Array(G.N); G.spec = new Array(G.N);
    for (var i = 0; i < G.N; i++) { G.grid[i] = (i % 2); G.spec[i] = null; }
    for (var r = 2; r < 5; r++) for (var c = 2; c < 5; c++) G.grid[gIdx(r, c)] = 3;
    MATCH_CALLS = 0;
    await gResolve();
    if (MATCH_CALLS > 42 || _gFindMatches().length) LOOP_BAD++;
    LOOP_DONE++;
  }
})();
""")
drain()
ok(js('LOOP_DONE') == 200, '3×3 gResolve 200회 반복이 끝나지 않았다', js('LOOP_DONE'))
ok(js('LOOP_BAD') == 0, '3×3 gResolve 200회 중 상한 초과·잔여 매치가 있었다', js('LOOP_BAD'))

# ══════════ 5. try/finally — 예외가 나도 G.busy 가 풀린다 ══════════
print('5. gDoSwap · gDetonate · gUseItem 예외 시 G.busy 복구')
ctx.eval(r"""
var BOOM = null;
(async function () {
  var realResolve = gResolve;
  gResolve = async function () { throw new Error('boom'); };
  /* gDoSwap: 터지는 교체에서 gResolve 가 던져도 busy 가 false 여야 한다 */
  G.on = true; G.started = true; G.mode = 'moves'; G.score = 0; G.lv = 1; G.moves = 10; G.combo = 0;
  G.busy = false; G.lastSwap = -1;
  G.grid = []; G.spec = [];
  for (var i = 0; i < G.N; i++) { G.grid[i] = i % 2; G.spec[i] = null; }
  G.grid[gIdx(0, 0)] = 2; G.grid[gIdx(0, 1)] = 4; G.grid[gIdx(0, 2)] = 2; G.grid[gIdx(1, 1)] = 2;
  /* (0,1)<->(1,1) 교체 → 가로 3개 */
  var err1 = '';
  try { await gDoSwap(gIdx(0, 1), gIdx(1, 1)); } catch (e) { err1 = e.message; }
  var busySwap = G.busy;
  /* gDetonate: gResolve 가 던져도 busy 가 false */
  G.busy = true;
  var err2 = '';
  try { await gDetonate([gIdx(0, 0)]); } catch (e) { err2 = e.message; }
  var busyDet = G.busy;
  /* gUseItem: gDetonate 가 던져도 busy 가 false */
  var realDet = gDetonate;
  gDetonate = async function () { throw new Error('boom2'); };
  G.busy = false; G.started = true; G.on = true; G.mode = 'moves'; G.moves = 10; G.combo = 0;
  G.grid = []; G.spec = [];
  for (var j = 0; j < G.N; j++) { G.grid[j] = j % 2; G.spec[j] = null; }
  LOT.inv.bear = 1;
  var err3 = '';
  try { await gUseItem('bear'); } catch (e) { err3 = e.message; }
  var busyUse = G.busy;
  gDetonate = realDet;
  gResolve = realResolve;
  BOOM = { err1: err1, busySwap: busySwap, err2: err2, busyDet: busyDet, err3: err3, busyUse: busyUse };
})();
""")
drain()
boom = json.loads(ctx.eval('JSON.stringify(BOOM)'))
ok(boom['err1'] == 'boom' and boom['busySwap'] is False, 'gDoSwap 예외 뒤 G.busy 가 잠겼다', boom)
ok(boom['err2'] == 'boom' and boom['busyDet'] is False, 'gDetonate 예외 뒤 G.busy 가 잠겼다', boom)
ok(boom['err3'] == 'boom2' and boom['busyUse'] is False, 'gUseItem 예외 뒤 G.busy 가 잠겼다', boom)

# ══════════ 결과 ══════════
print()
print('검사 %d개 · 실패 %d개' % (checks, len(fails)))
for f in fails:
    print('  ✗ ' + f)
if fails:
    sys.exit(1)
print('  ✓ v69 흑곰팡 밸런스 · 중간 저장 · 3×3 루프 방어 모두 통과')
