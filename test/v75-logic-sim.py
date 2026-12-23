#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""「토끼와 흑곰」 v75 자체 점검 — 🏝️ 무인도 주사위 이펙트(탈출 성공·실패 연출).

실제 app.js · index.html · sw.js 를 quickjs 로 그대로 확인한다.

검사 항목
  1) 버전 — index.html 의 모든 자원 ?v=75 (v=74 잔여 0) · sw.js CACHE 'couple-date-v75'
  2) 무인도 칸 — 7번 칸(bmInfo(7)) = 🏝️ 무인도(2턴 갇힘 · 주사위 더블이면 탈출) · 기상 악화 문구 잔여 0
       · 착지하면 skip=2 · 안내 팝업에 「더블」 안내
  3) bmRoll 구조 — 무인도 차례에도 일반 턴과 똑같이 bmDiceShow 애니메이션 · bmSfx('roll') · 온라인 roll 브로드캐스트
       · 탈출 성공 라벨 🏝️✨ · 실패 라벨 🏝️ · bmDiceShow 가 결과 문구(customLbl)를 그대로 표시
       · onBmRoll 이 상대 폰에서도 같은 라벨(p.lbl)로 주사위를 굴린다
       · 무인도 차례 단추 이름 「🏝️ 탈출 주사위 굴리기」
  4) 함수 실행(quickjs)
       · 탈출 실패(2,5 · skip 2→1): 주사위 애니메이션 1회 · 라벨 🏝️ 탈출 실패 · 남은 1턴 안내 팝업 · turn 1 · skip 1
       · 마지막 기회 실패(skip 1→0): 「다음 턴부터 출발」 안내 · skip 0 · turn 1
       · 더블 탈출 성공(3,3): skip 0 · 라벨 🏝️✨ 더블! 무인도 탈출 성공! 3 + 3 = 6 · 6칸 이동(7→13) · 착지 · 더블 한 번 더
       · 일반 턴(skip 0): 기존 그대로 🎲 라벨 · 라벨 없이 bmDiceShow · 이동 후 turn 전환
       · 온라인 roll 브로드캐스트에 island · escaped · left · lbl 포함
       · AI 가 무인도에서 실패하면 안내 팝업 없이 자동으로 넘어간다
       · bmRollBtnLabel — 무인도 차례면 「🏝️ 탈출 주사위 굴리기」 · 아니면 「🎲 주사위 굴리기」
  5) 구문 — app.js 파싱 오류 없음 · 기존 함수 유지

실제 브라우저(390×844·2폰 실시간) 동작 점검은 test/v75-bluemarble-island-playwright.py 가 한다.
실행: python3 test/v75-logic-sim.py
"""
import json
import os
import re
import sys

import quickjs

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
fails = []
checks = 0


def rd(p):
    with open(os.path.join(ROOT, p), encoding='utf-8') as f:
        return f.read()


def ok(cond, label, extra=''):
    global checks
    checks += 1
    print(('  ✅ ' if cond else '  ❌ ') + label + (('' if cond else ' — ' + str(extra)) if extra != '' else ''))
    if not cond:
        fails.append(label + ((' — ' + str(extra)) if extra != '' else ''))


def fn(name, src, indent='  '):
    try:
        start = src.index(indent + 'function ' + name + '(')
    except ValueError:
        start = src.index(indent + 'async function ' + name + '(')
    i = src.index('{', start)
    depth = 0
    for j in range(i, len(src)):
        if src[j] == '{':
            depth += 1
        elif src[j] == '}':
            depth -= 1
            if depth == 0:
                return src[start:j + 1]
    raise ValueError('unbalanced ' + name)


app = rd('app.js')
html = rd('index.html')
sw = rd('sw.js')

print('[1] 버전 v75')
ok('?v=75' in html and '?v=74' not in html, 'index.html 모든 자원 ?v=75 (v=74 잔여 0)',
   re.findall(r'\?v=7[0-9]', html))
ok(len(re.findall(r'\?v=75', html)) >= 15, 'index.html v=75 꼬리표 15곳 이상', len(re.findall(r'\?v=75', html)))
ok("var CACHE = 'couple-date-v75';" in sw, "sw.js CACHE = 'couple-date-v75'")

print('\n[2] 🏝️ 무인도 칸')
info = fn('bmInfo', app)
m = re.search(r"if \(d\.t === 'cancel'\) return \{([^\n]+)\};", info)
line = m.group(1) if m else ''
ok(m is not None, 'bmInfo 에 cancel(무인도) 칸 정의가 있다')
ok("name: '무인도'" in line and "em: '🏝️'" in line, "7번 칸 이름 = 무인도 · 이모지 🏝️", line)
ok('short: \'무인도\'' in line, '칸 짧은 이름 = 무인도', line)
ok('더블' in line and '탈출' in line, '칸 설명에 「주사위 더블이면 탈출」 안내', line)
ok('기상 악화' not in app and '기상악화' not in app, 'app.js 에 「기상 악화」 문구 잔여 0건')
land = fn('bmLand', app)
c = land[land.index("if (info.kind === 'cancel')"):]
c = c[:c.index('if (info.kind === \'transit\')')]
ok('pl.skip = 2;' in c, '무인도 착지 → pl.skip = 2 (2턴)')
ok("bmAsk('🏝️ 무인도'" in c and '더블' in c, '착지 안내 팝업 — 🏝️ 무인도 · 더블이 나오면 바로 탈출')
ok('무인도에 갇혔' in c, '착지 로그 — 무인도에 갇혔어요')

print('\n[3] bmRoll · bmDiceShow · onBmRoll 구조')
roll = fn('bmRoll', app)
ok('var island = pl.skip > 0;' in roll, '무인도 차례(island)를 일반 턴과 같은 굴림 흐름으로 처리')
ok("🏝️✨ 더블! 무인도 탈출 성공! " in roll, '탈출 성공 결과 문구 — 🏝️✨ 더블! 무인도 탈출 성공!')
ok("🏝️ 탈출 실패 · " in roll, '탈출 실패 결과 문구 — 🏝️ 탈출 실패 · 남은 N턴')
ok('bmDiceShow(d1, d2, 0, islandLbl)' in roll, '무인도 차례에도 bmDiceShow 주사위 애니메이션을 그대로 실행')
ok("bmSfx('roll')" in roll, "주사위 굴림 효과음 bmSfx('roll') 공통 실행")
ok('bmWalk(p, d1 + d2)' in roll and 'bmLand(p)' in roll, '더블 탈출 성공 → 그 눈만큼 이동 + 착지')
ok("bmAsk('🏝️ 무인도 — 탈출 실패'" in roll, '탈출 실패 안내 팝업 — 🏝️ 무인도 — 탈출 실패')
ok('남은 ' in roll and '다음 턴부터 출발' in roll, '실패 팝업 — 남은 턴 안내 / 마지막 턴이면 다음 턴 출발 안내')
ok('island: island ? 1 : 0, escaped: (island && dbl) ? 1 : 0, left: left, lbl: islandLbl' in roll,
   '온라인 roll 브로드캐스트에 island · escaped · left · lbl 포함(상대 폰 동기화)')
ok(roll.index('bmWalk(p, d1 + d2)') > roll.index('bmDiceShow(d1, d2, 0, islandLbl)'), '주사위 애니메이션이 이동보다 먼저')
show = fn('bmDiceShow', app)
ok('function bmDiceShow(d1, d2, bonus, customLbl)' in show, 'bmDiceShow — 결과 문구(customLbl) 선택 인자 추가')
ok('if (customLbl) lbl = customLbl;' in show, 'bmDiceShow — 무인도 결과 문구를 주사위 위 폭발 문구로 표시')
ok('bmSparkBurst(box, lbl, dbl || !!bonus)' in show, 'bmSparkBurst 로 결과 연출(더블이면 큰 폭발)')
onroll = fn('onBmRoll', app)
ok("bmDiceShow(p.d1, p.d2, p.bonus || 0, p.lbl || '')" in onroll, '상대 폰도 같은 라벨(p.lbl)로 주사위 애니메이션 재생')
btn = fn('bmRollBtnLabel', app)
ok("'🏝️ 탈출 주사위 굴리기'" in btn and "'🎲 주사위 굴리기'" in btn, '무인도 차례 단추 이름 — 🏝️ 탈출 주사위 굴리기 / 🎲 주사위 굴리기')
ok('bmRollBtnLabel()' in fn('bmPlayHtml', app) and 'bmRollBtnLabel()' in fn('bmRageCancel', app),
   'bmPlayHtml · bmRageCancel 둘 다 bmRollBtnLabel() 사용')
ok('Array.isArray(patch.skip)' in app, '점검용 __bmSet 에 skip 지정 지원')
ok('무인도(2턴 갇힘 · 차례마다 주사위를 굴려 <b>더블</b>이 나오면 탈출!)' in fn('bmMenuHtml', app),
   '놀이 방법 안내에 무인도 더블 탈출 규칙 표시')

print('\n[4] 함수 실행 (quickjs) — 무인도 굴림 시나리오')
ctx = quickjs.Context()
STUB = r'''
var H = {};
function HReset() {
  H = { logs: [], asks: [], dice: [], walks: [], lands: [], next: 0, sends: [], syncs: 0, renders: 0, maybe: 0, sleeps: 0, sfx: [] };
}
HReset();
function bmLog(t) { H.logs.unshift(String(t)); }
function bmPaintLog() {}
function bmSfx(k) { H.sfx.push(k); }
function bmSend(ev, p) { H.sends.push({ ev: ev, p: p }); }
function bmDiceShow(d1, d2, bonus, lbl) { H.dice.push({ d1: d1, d2: d2, bonus: bonus, lbl: lbl || '' }); return Promise.resolve(); }
function bmWalk(p, steps) { H.walks.push([p, steps]); BM.players[p].pos = (BM.players[p].pos + steps) % 28; return Promise.resolve(); }
function bmLand(p) { H.lands.push(p); return Promise.resolve(); }
function bmNextTurn() { H.next++; BM.busy = false; BM.turn = (BM.turn + 1) % 2; BM.dbl = 0; }
function bmRender() { H.renders++; }
function bmOnlineSync(o) { H.syncs++; }
function bmMaybeAI() { H.maybe++; }
function bmSleep(ms) { H.sleeps++; return Promise.resolve(); }
function bmAsk(title, body, btns) { H.asks.push({ title: title, body: body, btns: (btns || []).length }); return Promise.resolve(0); }
function sndUnlock() {}
function bmEsc(s) { return String(s); }
function bmIsMyTurn() { return true; }
var S = { me: 'a' };
var ON = { active: false };
var BM = { phase: 'play', mode: 'local', turn: 0, dice: [1, 1], dbl: 0, busy: false, over: false, winner: -1,
  players: [], owners: {}, log: [], rageBonus: 0, forceDice: 0, gid: 'g1' };
function fresh(mode) {
  HReset();
  BM = { phase: 'play', mode: mode || 'local', turn: 0, dice: [1, 1], dbl: 0, busy: false, over: false, winner: -1,
    players: [{ name: '유진', em: '🐻', ai: false, cash: 10000000, pos: 7, skip: 2 },
              { name: '은지', em: '🐰', ai: false, cash: 10000000, pos: 12, skip: 0 }],
    owners: {}, log: [], rageBonus: 0, forceDice: 0, gid: 'g1' };
  ON.active = (mode === 'online');
}
var R = {};
function N(n) { var p = Promise.resolve(); for (var i = 0; i < n; i++) p = p.then(function () {}); return p; }
'''

JS = STUB + '\n' + fn('bmRoll', app) + '\n' + fn('bmRollBtnLabel', app) + r'''
R.btnIsland = (function () { fresh('local'); return bmRollBtnLabel(); })();
R.btnNormal = (function () { fresh('local'); BM.players[0].skip = 0; return bmRollBtnLabel(); })();

R.fail1 = function () {
  fresh('local'); BM.forceDice = [2, 5];
  bmRoll();
  var imm = { busy: BM.busy, dice: BM.dice.slice(), skip: BM.players[0].skip };
  return N(18).then(function () {
    R.r_fail1 = { imm: imm, asks: H.asks, dice: H.dice, next: H.next, turn: BM.turn, skip: BM.players[0].skip,
      pos: BM.players[0].pos, logs: H.logs, walks: H.walks, sfx: H.sfx, busy: BM.busy };
  });
};
R.failLast = function () {
  fresh('local'); BM.forceDice = [1, 4]; BM.players[0].skip = 1;
  bmRoll();
  return N(18).then(function () {
    R.r_failLast = { asks: H.asks, dice: H.dice, next: H.next, turn: BM.turn, skip: BM.players[0].skip, logs: H.logs };
  });
};
R.escape = function () {
  fresh('local'); BM.forceDice = [3, 3];
  bmRoll();
  return N(18).then(function () {
    R.r_escape = { asks: H.asks.length, dice: H.dice, next: H.next, turn: BM.turn, skip: BM.players[0].skip, pos: BM.players[0].pos,
      dbl: BM.dbl, walks: H.walks, lands: H.lands, logs: H.logs, sfx: H.sfx, renders: H.renders, syncs: H.syncs, maybe: H.maybe, busy: BM.busy };
  });
};
R.normal = function () {
  fresh('local'); BM.players[0].skip = 0; BM.forceDice = [1, 2];
  bmRoll();
  return N(18).then(function () {
    R.r_normal = { asks: H.asks.length, dice: H.dice, next: H.next, turn: BM.turn, pos: BM.players[0].pos,
      walks: H.walks, logs: H.logs, dbl: BM.dbl };
  });
};
R.online = function () {
  fresh('online'); BM.forceDice = [2, 5];
  bmRoll();
  return N(18).then(function () {
    R.r_online = { sends: H.sends, asks: H.asks, skip: BM.players[0].skip, turn: BM.turn };
  });
};
R.onlineWin = function () {
  fresh('online'); BM.forceDice = [4, 4];
  bmRoll();
  return N(18).then(function () {
    R.r_onlineWin = { sends: H.sends, skip: BM.players[0].skip, pos: BM.players[0].pos, dbl: BM.dbl, turn: BM.turn };
  });
};
R.ai = function () {
  fresh('ai'); BM.players[0].ai = true; BM.forceDice = [1, 6];
  bmRoll();
  return N(18).then(function () {
    R.r_ai = { asks: H.asks.length, sleeps: H.sleeps, next: H.next, skip: BM.players[0].skip, turn: BM.turn };
  });
};
R.fail1().then(R.failLast).then(R.escape).then(R.normal).then(R.online).then(R.onlineWin).then(R.ai);
window.__R = R;
'''
ctx.eval('var window = {};' + JS)
guard = 0
while ctx.execute_pending_job() and guard < 2000:
    guard += 1
R = json.loads(ctx.eval('JSON.stringify(window.__R)'))

ok(R['btnIsland'] == '🏝️ 탈출 주사위 굴리기', 'bmRollBtnLabel — 무인도 차례(내 차례)는 「🏝️ 탈출 주사위 굴리기」', R['btnIsland'])
ok(R['btnNormal'] == '🎲 주사위 굴리기', 'bmRollBtnLabel — 일반 차례는 「🎲 주사위 굴리기」', R['btnNormal'])

f1 = R['r_fail1']
ok(f1['imm']['busy'] is True and f1['imm']['dice'] == [2, 5], '탈출 실패 굴림 즉시 busy · 주사위 눈 2,5', f1['imm'])
ok(len(f1['dice']) == 1 and f1['dice'][0]['d1'] == 2 and f1['dice'][0]['d2'] == 5 and f1['dice'][0]['bonus'] == 0,
   '탈출 실패 — bmDiceShow 주사위 애니메이션 1회(보너스 0)', f1['dice'])
ok('🏝️ 탈출 실패 · 남은 1턴' == f1['dice'][0]['lbl'], '탈출 실패 — 주사위 위 결과 문구 「🏝️ 탈출 실패 · 남은 1턴」', f1['dice'][0]['lbl'])
ok('roll' in f1['sfx'] and any(d['lbl'] for d in f1['dice']), '주사위 굴림 효과음(roll) 재생 · 결과 문구 연출', f1['sfx'])
ok(len(f1['walks']) == 0, '탈출 실패 — 이동 없음(그 자리 무인도)', f1['walks'])
ok(f1['skip'] == 1, '탈출 실패 — 남은 턴 2 → 1', f1['skip'])
ok(f1['turn'] == 1 and f1['next'] == 1, '탈출 실패 — 안내를 닫으면 상대(은지) 차례로', (f1['turn'], f1['next']))
ok(len(f1['asks']) == 1 and f1['asks'][0]['title'] == '🏝️ 무인도 — 탈출 실패', '안내 팝업 제목 「🏝️ 무인도 — 탈출 실패」', f1['asks'])
ok('2 + 5' in f1['asks'][0]['body'] and '남은 1턴' in f1['asks'][0]['body'] and '더블' in f1['asks'][0]['body'],
   '안내 팝업 본문 — 주사위 2 + 5 · 더블 아님 · 남은 1턴', f1['asks'][0]['body'][:160])
ok(any('무인도 탈출 실패' in l and '남은 1턴' in l for l in f1['logs']), '로그 — 🏝️ 무인도 탈출 실패 (남은 1턴)', f1['logs'][:2])
ok(f1['busy'] is False, '탈출 실패 후 busy 해제', f1['busy'])

fl = R['r_failLast']
ok(fl['skip'] == 0 and fl['turn'] == 1, '마지막 기회 실패 — skip 1 → 0 · 상대 차례', fl['skip'])
ok('마지막 한 턴' in fl['asks'][0]['body'] and '다음 턴부터 출발' in fl['asks'][0]['body'],
   '마지막 기회 실패 팝업 — 「다음 턴부터 출발」 안내', fl['asks'][0]['body'][-60:])
ok(fl['dice'][0]['lbl'] == '🏝️ 탈출 실패 · 다음 턴 출발!', '마지막 기회 실패 문구 — 「🏝️ 탈출 실패 · 다음 턴 출발!」', fl['dice'][0]['lbl'])

es = R['r_escape']
ok(es['skip'] == 0, '더블 탈출 성공 — skip 0 (탈출 완료)', es['skip'])
ok(es['dice'][0]['lbl'] == '🏝️✨ 더블! 무인도 탈출 성공! 3 + 3 = 6', '더블 탈출 성공 문구 — 「🏝️✨ 더블! 무인도 탈출 성공! 3 + 3 = 6」', es['dice'][0]['lbl'])
ok(es['walks'] == [[0, 6]], '더블 탈출 성공 — 3 + 3 = 6칸 이동', es['walks'])
ok(es['pos'] == 13, '7번 무인도 → 13번 칸으로 이동', es['pos'])
ok(es['lands'] == [0] and es['asks'] == 0, '이동 후 착지 처리(bmLand)', es['lands'])
ok(es['dbl'] == 1 and es['turn'] == 0 and es['next'] == 0, '더블 규칙대로 한 번 더 굴릴 차례(같은 사람 · dbl 1)', (es['dbl'], es['turn'], es['next']))
ok(any('더블! 한 번 더 굴려요' in l for l in es['logs']) and any('무인도 탈출 성공' in l for l in es['logs']),
   '로그 — 무인도 탈출 성공 + 더블! 한 번 더 굴려요', es['logs'][:3])
ok(es['busy'] is False and es['renders'] >= 1 and es['syncs'] >= 1, '더블 성공 후 busy 해제 · 다시 그리기 · 온라인 동기화', (es['busy'], es['renders'], es['syncs']))

nr = R['r_normal']
ok(nr['dice'][0]['lbl'] == '', '일반 턴 — 주사위 위 문구는 기존 그대로(🎲 1 + 2 = 3)', nr['dice'][0]['lbl'])
ok(nr['walks'] == [[0, 3]] and nr['pos'] == 10 and nr['turn'] == 1 and nr['next'] == 1 and nr['asks'] == 0,
   '일반 턴 — 3칸 이동 · 착지 · 상대 차례로 (기존 동작 유지)', (nr['walks'], nr['pos'], nr['turn']))
ok(any('🎲 유진 1 + 2 = 3' in l for l in nr['logs']), '일반 턴 로그 — 🎲 유진 1 + 2 = 3', nr['logs'][:2])

on = R['r_online']
rolls = [s for s in on['sends'] if s['ev'] == 'roll']
ok(len(rolls) == 1, '온라인 — 무인도 차례에도 roll 브로드캐스트 1회', len(rolls))
rp = rolls[0]['p'] if rolls else {}
ok(rp.get('island') == 1 and rp.get('escaped') == 0 and rp.get('left') == 1 and rp.get('lbl') == '🏝️ 탈출 실패 · 남은 1턴'
   and rp.get('d1') == 2 and rp.get('d2') == 5, '온라인 roll 페이로드 — island · escaped · left · lbl · 주사위 눈', rp)
ok(on['skip'] == 1 and on['turn'] == 1, '온라인 — 탈출 실패 후 skip 1 · 상대 차례', (on['skip'], on['turn']))

ow = R['r_onlineWin']
rolls2 = [s for s in ow['sends'] if s['ev'] == 'roll']
rp2 = rolls2[0]['p'] if rolls2 else {}
ok(rp2.get('island') == 1 and rp2.get('escaped') == 1 and rp2.get('left') == 0 and rp2.get('lbl') == '🏝️✨ 더블! 무인도 탈출 성공! 4 + 4 = 8'
   and rp2.get('dbl') is True, '온라인 roll 페이로드 — 더블 탈출 성공(escaped 1 · label) ', rp2)
ok(ow['skip'] == 0 and ow['pos'] == 15 and ow['dbl'] == 1 and ow['turn'] == 0, '온라인 — 탈출 성공 후 8칸 이동(7→15) · 한 번 더', ow)

ai = R['r_ai']
ok(ai['asks'] == 0 and ai['sleeps'] == 1 and ai['next'] == 1 and ai['turn'] == 1 and ai['skip'] == 1,
   'AI 무인도 실패 — 팝업 없이 잠시 뒤 자동으로 상대 차례로', ai)

print('\n[5] 구문 · 기존 함수')
try:
    quickjs.Context().eval('(function(){' + app + '\n})')
    ok(True, 'app.js 구문 오류 없음')
except Exception as e:
    ok(False, 'app.js 구문 오류 없음', e)
for f in ['function bmOnlineConnect(', 'function bmOnlineOnMsg(', 'function bmRender(', 'function bmPlayHtml(',
          'function bmOpen(', 'function bmClose(', 'function bmBind(', 'function bmStart(', 'function onBmState(',
          'function onBmRoll(', 'function bmDiceShow(', 'function bmLand(', 'function bmWalk(', 'function bmNextTurn(']:
    ok(f in app, '기존 함수 유지 — ' + f)

print('\n검사 %d · 실패 %d' % (checks, len(fails)))
for f in fails:
    print('  ❌', f)
sys.exit(1 if fails else 0)
