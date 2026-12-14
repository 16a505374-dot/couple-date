#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""「토끼와 흑곰」 v52 자체 점검 — 실제 app.js 코드를 quickjs 로 그대로 돌린다.

검사 항목
  1) 복권 카드 — 6칸 중 정확히 2칸이 같은 그림, 나머지 4칸은 서로 다른 그림(두 쌍 X),
     당첨 그림 분포가 가중치(토끼 26 · 흑곰 22 · 하트 18 · 딸기 14 · 별 12 · 리본 8)를 따른다
  2) 당첨 코인 — 6종 코인이 등급 순으로 커지고, 등급 이름·한 줄 멘트가 6개 모두 있다
  3) 복권 장수 — 하루 무료 3장 · 다 쓰면 거절 · 보너스는 3장까지 · 날짜가 바뀌면 무료 리셋
  4) 저장 — localStorage(방·사람별 키) 왕복 · 망가진 JSON 안전 · 사람(a/b)별로 따로 모인다
  5) 긁은 면적 — 65% 규칙 · 칸별 비율 · 당첨 두 칸 최소값 · 브러시 넓이(πr²) 근사
  6) 상점 — 코인 차감·보유 증가 · 코인 부족 거절 · 9개 상한 · 인벤토리 저장
  7) 아이템 배치 — 흑곰 폭탄은 같은 블록이 가장 긴 줄/칸, 마녀는 가장 많은 종류 가운데
  8) 화면 배선 — 전환 바·퀵 바·은박 캔버스 id, touch-action:none, PointerEvent+setPointerCapture,
     index ?v=52 · sw CACHE v52

실행: python3 test/v52-logic-sim.py
"""
import json
import os
import sys

import quickjs

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
app = open(os.path.join(ROOT, 'app.js'), encoding='utf-8').read()
html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
css = open(os.path.join(ROOT, 'style.css'), encoding='utf-8').read()
sw = open(os.path.join(ROOT, 'sw.js'), encoding='utf-8').read()

fails = []
checks = 0


def ok(cond, label, extra=''):
    global checks
    checks += 1
    if not cond:
        fails.append(label + ((' — ' + str(extra)) if extra else ''))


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


# ── app.js 에서 실제 코드를 떼어 낸다 ─────────────────────────────────────────
lot_start = app.index('  var LOT_FREE = 3;')
lot_end = app.index('  /* ══════════════ 🎮 미니게임')
lot_src = app[lot_start:lot_end]

pieces = [fn('pad2'), fn('todayStr'), fn('safeRoomKey'), fn('fmtNum'),
          fn('gRow'), fn('gCol'), fn('gIdx'), fn('gBombPlan')]
helpers = {n: app[app.index('  function ' + n + '('):] for n in ('pad2', 'todayStr', 'safeRoomKey', 'fmtNum')}

for need, label in [('LOT_REVEAL_PCT = 65', '65% 오픈 규칙'),
                    ('LOT_PAIR_PCT = 55', '두 칸 심장 박동 규칙'),
                    ('LOT_PANG_SCORE = 1500', '흑곰팡 1,500점 보너스'),
                    ('LOT_FREE = 3', '하루 무료 3장'),
                    ('LOT_BONUS_MAX = 3', '보너스 3장 상한'),
                    ('setPointerCapture', '포인터 캡처'),
                    ('pointermove', '드래그 긁기'),
                    ('attachment', '')]:
    if label:
        ok(need in (lot_src if need != 'setPointerCapture' and need != 'pointermove' else app),
           'v52 코드 누락: ' + label)

HARNESS = r"""
/* ── 최소 스텁 ───────────────────────────────────────────── */
var LS = {};
var localStorage = {
  getItem: function (k) { return Object.prototype.hasOwnProperty.call(LS, k) ? LS[k] : null; },
  setItem: function (k, v) { LS[k] = String(v); },
  removeItem: function (k) { delete LS[k]; }
};
var __toasts = [];
function toast(m) { __toasts.push(String(m)); }
function el(tag, cls, text) {
  var n = {
    tag: tag, className: cls || '', textContent: text == null ? '' : String(text),
    children: [], attrs: {}, hidden: false, disabled: false,
    appendChild: function (c) { this.children.push(c); return c; },
    setAttribute: function (k, v) { this.attrs[k] = v; },
    addEventListener: function () {},
    classList: { add: function () {}, remove: function () {}, toggle: function () {}, contains: function () { return false; } }
  };
  return n;
}
var document = {
  getElementById: function () { return null; },
  querySelector: function () { return null; },
  querySelectorAll: function () { return []; },
  createElement: function (t) { return el(t); },
  addEventListener: function () {}
};
var window = { addEventListener: function () {}, devicePixelRatio: 2 };
function Image() { this.onload = null; this.src = ''; }
var navigator = {};
var S = { code: 'TESTROOM', me: 'a' };
var G = { R: 7, C: 7, N: 49, grid: [], spec: [], on: false, started: false, mode: 'moves', moves: 0, left: 60 };
function updateSndBtns() {} function sndSavePrefs() {} function sndUnlock() {}
function sndCtx() { return null; } function sndBeep() {}
function sfxCoin() {} function sfxHeart() {} function sfxWin() {} function sfxItem() {}
function closeGame() {} function openGame() {} function renderGameCard() {}
function gUseItem() {} function gQuickBar() {}
"""

BODY = r"""
var out = {};
function approx(a, b, tol) { return Math.abs(a - b) <= tol; }

/* ── 1) 카드 6칸 ── */
(function () {
  var pairShare = [0, 0, 0, 0, 0, 0], bad = 0, badDistinct = 0, n = 3000;
  for (var t = 0; t < n; t++) {
    var cells = lotRoll();
    if (cells.length !== 6) { bad++; continue; }
    var seen = {}, dup = 0, pairCount = 0;
    for (var i = 0; i < 6; i++) {
      seen[cells[i]] = (seen[cells[i]] || 0) + 1;
      if (cells[i] === LOT.pair) pairCount++;
    }
    if (pairCount !== 2) bad++;
    for (var k in seen) { if (seen[k] > 1) dup++; }
    if (dup !== 1) badDistinct++;          /* 같은 그림은 한 쌍만 */
    pairShare[LOT.pair]++;
  }
  out.rollBad = bad;
  out.rollDup = badDistinct;
  out.pairShare = pairShare.map(function (v) { return Math.round(v / n * 1000) / 10; });
  out.weights = LOT_SYM.map(function (s) { return s.w; });
})();

/* ── 2) 코인·이름 ── */
(function () {
  var asc = true;
  for (var i = 1; i < LOT_SYM.length; i++) if (LOT_SYM[i].coins <= LOT_SYM[i - 1].coins) asc = false;
  out.coinsAsc = asc;
  out.coins = LOT_SYM.map(function (s) { return s.coins; });
  out.tiersOk = LOT_SYM.every(function (s) { return !!s.tier && !!s.name && !!s.art; });
  out.msgLen = LOT_MSG.length;
  out.msgOk = LOT_MSG.every(function (m) { return typeof m === 'string' && m.length > 6; });
  out.items = LOT_ITEM.map(function (it) { return it.id + ':' + it.price; });
})();

/* ── 3) 복권 장수 ── */
(function () {
  LS = {}; LOT.key = ''; LOT.coins = 0; LOT.bonus = 0; LOT.used = 0; LOT.day = '';
  lotEnsure();
  out.free0 = lotFreeLeft();
  out.tickets0 = lotTickets();
  var took = [lotTakeTicket(), lotTakeTicket(), lotTakeTicket()];
  out.took3 = took;
  out.after3 = lotTickets();
  out.took4 = lotTakeTicket();
  out.bonusAdded = lotGrantBonus(1);
  out.ticketsBonus = lotTickets();
  out.tookBonus = lotTakeTicket();
  out.bonusLeft = LOT.bonus;
  lotGrantBonus(1); lotGrantBonus(1); lotGrantBonus(1); lotGrantBonus(1);
  out.bonusCap = LOT.bonus;
  /* 날짜가 바뀌면 무료 3장이 돌아온다 */
  LOT.used = 3; LOT.day = '2000-01-01';
  lotEnsure();
  out.afterNewDay = lotFreeLeft();
  out.dayToday = LOT.day;
})();

/* ── 4) 저장 (방·사람별) ── */
(function () {
  LS = {}; LOT.key = ''; S.code = 'TESTROOM'; S.me = 'a';
  LOT.coins = 0; LOT.used = 0; LOT.bonus = 0; LOT.day = ''; LOT.inv = { bear: 0, witch: 0, moves: 0 };
  lotEnsure(); lotAddCoins(120);
  out.keyA = lotKey();
  out.coinsA = LOT.coins;
  out.stored = JSON.parse(LS[lotKey()] || '{}').coins;
  lotTakeItem('bear');
  out.invAfterTake = LOT.inv.bear;
  /* 은지(b)는 따로 */
  S.me = 'b'; LOT.key = '';
  lotEnsure();
  out.coinsB = LOT.coins;
  out.keyB = lotKey();
  /* 다시 유진(a) — 값이 살아 있다 */
  S.me = 'a'; LOT.key = '';
  lotEnsure();
  out.coinsBackA = LOT.coins;
  /* 망가진 JSON */
  LS[lotKey()] = '{oops';
  LOT.key = '';
  lotEnsure();
  out.brokenSafe = LOT.coins === 0 && LOT.inv.bear === 0;
})();

/* ── 5) 긁은 면적 ── */
(function () {
  LS = {}; LOT.key = ''; S.me = 'a';
  lotEnsure();
  LOT.cells = [0, 0, 1, 2, 3, 4]; LOT.pair = 0;
  lotGridReset();
  out.gridW = LOT.w; out.gridH = LOT.h; out.gw = LOT.gw; out.gh = LOT.gh;
  out.pct0 = lotPct();
  /* 한 점 — 넓이는 πr² */
  lotMarkDot(LOT.w / 2, LOT.h / 2, 15);
  var areaPct = Math.PI * 225 / (LOT.w * LOT.h) * 100;
  out.dotPct = lotPct();
  out.dotExpect = Math.round(areaPct * 10) / 10;
  /* 칸별 — 3×2 칸 중 가운데 위 칸 */
  lotGridReset();
  var cw = LOT.w / 3, ch = LOT.h / 2;
  lotMarkDot(cw * 1.5, ch * 0.5, 15);
  out.cellTop = [0, 1, 2, 3, 4, 5].map(function (i) { return lotCellPct(i); });
  /* 당첨 두 칸(0,1)만 긁으면 pairPct 는 최소값 */
  lotGridReset();
  lotMarkDot(cw * 0.5, ch * 0.5, 30);
  lotMarkDot(cw * 1.5, ch * 0.5, 15);
  out.pairPct = lotPairPct();
  out.cell0 = lotCellPct(0);
  out.cell1 = lotCellPct(1);
  /* 줄줄이 긁어 65% 를 넘기는지 */
  lotGridReset();
  var y = 10, hit = -1;
  while (y < LOT.h) {
    lotMarkLine(0, y, LOT.w, y, 15);
    if (hit < 0 && lotPct() >= LOT_REVEAL_PCT) hit = lotPct();
    y += 20;
  }
  out.crossedAt = hit;
  out.fullPct = lotPct();
  /* 한 줄만 긁으면 아직 65% 미만 */
  lotGridReset();
  lotMarkLine(0, LOT.h * 0.5, LOT.w, LOT.h * 0.5, 15);
  out.oneLine = lotPct();
})();

/* ── 6) 상점 ── */
(function () {
  LS = {}; LOT.key = ''; S.me = 'a';
  LOT.coins = 0; LOT.inv = { bear: 0, witch: 0, moves: 0 }; LOT.used = 0; LOT.bonus = 0; LOT.day = '';
  lotEnsure(); lotAddCoins(100);
  lotBuy('bear');
  out.afterBuy = { coins: LOT.coins, bear: LOT.inv.bear };
  lotBuy('witch');                       /* 90코인 — 모자란다(60) */
  out.shortBuy = { coins: LOT.coins, witch: LOT.inv.witch, toast: __toasts[__toasts.length - 1] };
  lotAddCoins(1000);
  for (var i = 0; i < 12; i++) lotBuy('bear');
  out.holdCap = LOT.inv.bear;
  out.buyDisabledAt = LOT.inv.bear >= LOT_HOLD_MAX;
  lotBuy('moves');
  out.movesItem = LOT.inv.moves;
  out.savedInv = JSON.parse(LS[lotKey()] || '{}').inv;
  out.priceOk = LOT_ITEM.every(function (it) { return it.price > 0; });
})();

/* ── 7) 아이템 배치 ── */
(function () {
  /* 가로 3줄을 2번 타입으로 채운 판 */
  G.grid = []; G.spec = [];
  for (var i = 0; i < 49; i++) { G.grid.push(i % 6); G.spec.push(null); }
  for (var c = 0; c < 7; c++) G.grid[gIdx(3, c)] = 2;
  var p1 = gBombPlan('bear');
  out.bearRow = { dir: p1.dir, row: gRow(p1.i), type: G.grid[p1.i] };
  /* 세로줄을 4번 타입으로 */
  for (i = 0; i < 49; i++) G.grid[i] = i % 6;
  for (var r = 0; r < 7; r++) G.grid[gIdx(r, 4)] = 4;
  var p2 = gBombPlan('bear');
  out.bearCol = { dir: p2.dir, col: gCol(p2.i), type: G.grid[p2.i] };
  /* 마녀 — 가장 많은 종류 */
  for (i = 0; i < 49; i++) G.grid[i] = i % 6;
  for (i = 0; i < 10; i++) G.grid[i] = 5;
  var p3 = gBombPlan('witch');
  out.witch = { dir: p3.dir, type: G.grid[p3.i], r: gRow(p3.i), c: gCol(p3.i) };
  /* 빈 판 */
  for (i = 0; i < 49; i++) G.grid[i] = null;
  out.emptyPlan = gBombPlan('bear') === null && gBombPlan('witch') === null;
})();

out.LOT_FREE = LOT_FREE;
out.LOT_PANG_SCORE = LOT_PANG_SCORE;
out.LOT_REVEAL_PCT = LOT_REVEAL_PCT;
out.HOLD_MAX = LOT_HOLD_MAX;
JSON.stringify(out);
"""

ctx = quickjs.Context()
src = (HARNESS + "\n" + "\n".join(pieces) + "\n" + lot_src + "\n" + BODY)
try:
    raw = ctx.eval(src)
except Exception as e:                     # noqa: BLE001
    print('quickjs 실행 실패:', e)
    sys.exit(1)
res = json.loads(raw)

# ── 1) 카드 6칸 ──
ok(res['rollBad'] == 0, 'lotRoll: 6칸 · 같은 그림 정확히 2칸', res['rollBad'])
ok(res['rollDup'] == 0, 'lotRoll: 같은 그림은 한 쌍만(나머지 4칸 서로 다름)', res['rollDup'])
weights = res['weights']
for i, share in enumerate(res['pairShare']):
    ok(abs(share - weights[i]) <= 4.0,
       '당첨 그림 분포 %d (%s%%)' % (i, weights[i]), share)

# ── 2) 코인·이름 ──
ok(res['coinsAsc'], '당첨 코인이 등급 순으로 커진다', res['coins'])
ok(res['tiersOk'], '6종 당첨 그림에 일러스트·이름·등급이 모두 있다')
ok(res['msgLen'] == 6 and res['msgOk'], '당첨 멘트 6줄', res['msgLen'])
ok(res['items'] == ['bear:40', 'witch:90', 'moves:60'], '상점 3종 가격', res['items'])

# ── 3) 복권 장수 ──
ok(res['free0'] == 3, '하루 무료 3장', res['free0'])
ok(res['tickets0'] == 3, '처음 복권 3장', res['tickets0'])
ok(res['took3'] == ['free', 'free', 'free'], '무료 3장 소모', res['took3'])
ok(res['after3'] == 0, '무료를 다 쓰면 0장', res['after3'])
ok(res['took4'] == '', '복권이 없으면 거절', res['took4'])
ok(res['bonusAdded'] is True and res['ticketsBonus'] == 1, '보너스 복권 +1', res)
ok(res['tookBonus'] == 'bonus' and res['bonusLeft'] == 0, '보너스 먼저? 아니 무료 다음 보너스', res)
ok(res['bonusCap'] == 3, '보너스는 3장까지', res['bonusCap'])
ok(res['afterNewDay'] == 3, '날짜가 바뀌면 무료 3장 리셋', res['afterNewDay'])

# ── 4) 저장 ──
ok(res['stored'] == 120, '코인 localStorage 저장', res['stored'])
ok(res['keyA'].startswith('cd_lot52_') and res['keyA'].endswith('_a'), '키 모양(방 해시 + 사람)', res['keyA'])
ok(res['keyB'].endswith('_b') and res['keyA'] != res['keyB'], '사람별로 다른 키', (res['keyA'], res['keyB']))
ok(res['coinsB'] == 0, '은지(b)는 따로 모은다', res['coinsB'])
ok(res['coinsBackA'] == 120, '유진(a) 값이 살아 있다', res['coinsBackA'])
ok(res['brokenSafe'], '망가진 저장값이어도 안전', res)

# ── 5) 면적 ──
ok(res['pct0'] == 0, '아직 안 긁으면 0%', res['pct0'])
ok(abs(res['dotPct'] - res['dotExpect']) <= res['dotExpect'] * 0.35,
   '한 점 넓이 ≈ πr²', (res['dotPct'], res['dotExpect']))
ok(res['cellTop'][1] > 0 and res['cellTop'][0] == 0 and res['cellTop'][4] == 0,
   '칸별 긁힌 비율(가운데 위 칸만)', res['cellTop'])
ok(abs(res['pairPct'] - res['cell1']) <= 0.2, '당첨 두 칸의 최소값', (res['pairPct'], res['cell1']))
ok(res['crossedAt'] and 65 <= res['crossedAt'] < 80, '줄줄이 긁으면 65%를 넘긴다', res['crossedAt'])
ok(res['fullPct'] == 100, '다 긁으면 100%', res['fullPct'])
ok(res['oneLine'] < 65, '한 줄만으로는 65% 미만(오픈 안 됨)', res['oneLine'])

# ── 6) 상점 ──
ok(res['afterBuy'] == {'coins': 60, 'bear': 1}, '흑곰 폭탄 40코인 구매', res['afterBuy'])
ok(res['shortBuy']['witch'] == 0 and res['shortBuy']['coins'] == 60, '코인 부족이면 안 사진다', res['shortBuy'])
ok('모자라요' in res['shortBuy']['toast'], '코인 부족 안내', res['shortBuy']['toast'])
ok(res['holdCap'] == 9, '아이템 9개 상한', res['holdCap'])
ok(res['savedInv']['bear'] == 9, '인벤토리 저장', res['savedInv'])
ok(res['movesItem'] == 1, '+3수 아이템 보유', res['movesItem'])

# ── 7) 배치 ──
ok(res['bearRow']['dir'] == 'bear-r' and res['bearRow']['row'] == 3 and res['bearRow']['type'] == 2,
   '흑곰 폭탄은 긴 가로줄에', res['bearRow'])
ok(res['bearCol']['dir'] == 'bear-c' and res['bearCol']['col'] == 4 and res['bearCol']['type'] == 4,
   '흑곰 폭탄은 긴 세로줄에', res['bearCol'])
ok(res['witch']['dir'] == 'witch' and res['witch']['type'] == 5, '마녀 폭탄은 가장 많은 종류에', res['witch'])
ok(res['emptyPlan'], '빈 판에서는 놓을 곳 없음', res['emptyPlan'])

# ── 8) 화면 배선 ──
ok(res['LOT_FREE'] == 3 and res['LOT_PANG_SCORE'] == 1500 and res['LOT_REVEAL_PCT'] == 65
   and res['HOLD_MAX'] == 9, '상수 값', res)
for need in ['id="gameSwitch"', 'id="gameQuick"', 'id="lotOv"', 'id="lotBody"',
             'data-gm="pang"', 'data-gm="lot"', 'id="gameCoins"', 'id="lotCoins"']:
    ok(need in html, 'index.html 배선: ' + need)
# 복권 카드 안쪽(은박 캔버스·버튼·상점 목록)은 app.js 가 그린다
for need in ["cv.id = 'lotFoil'", "sweep.id = 'lotSweep'", "next.id = 'lotNext'",
             "list.id = 'lotShopList'", "emp.id = 'lotEmpty'", "card.id = 'lotCard'"]:
    ok(need in app, 'lotBuild 배선: ' + need)
ok('?v=51' not in html, 'index.html 에 v51 이 남아 있지 않다')
ok('?v=52' in html and 'app.js?v=52' in html, 'index.html ?v=52')
ok("CACHE = 'couple-date-v52'" in sw, 'sw.js CACHE v52')
ok('touch-action:none' in css and '.lot-foil' in css and 'aspect-ratio:1/.94' in css,
   'style.css 복권 스타일')
ok('setPointerCapture' in app and 'pointermove' in app and 'destination-out' in app,
   'PointerEvent 긁기 구현')
ok('lotPairPct' in app and 'sfxHeart' in app, '리치 연출(심장 박동) 코드')
ok('gUseItem' in app and 'gBombPlan' in app and 'renderQuickBar' in app, '퀵 바 아이템 사용 코드')

print('검사 %d개 · 실패 %d개' % (checks, len(fails)))
if fails:
    for f in fails:
        print('  ✗', f)
    sys.exit(1)
print('✓ v52 로직·화면 점검 통과')
