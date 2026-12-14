#!/usr/bin/env python3
"""「토끼와 흑곰」 v40 자체 점검 — 실제 app.js 코드를 그대로 떼어 내 quickjs 로 돌린다.

검사 항목
  1) 띠(12간지) · 별자리 경계값
  2) 띠 궁합(삼합·육합·충) / 별자리 원소 궁합 표
  3) 운세 점수 범위(58~99) · 같은 방·같은 날 결정성
  4) 생일 D-day (연말 넘김 · 오늘 · 윤년 2/29)
  5) 팡! 스와이프 방향 판정 (24px 문턱 · 판 밖)
  6) 답장 미리보기 스냅샷(140자 자르기 · 사진/이모티콘)

실행: python3 test/v40-logic-sim.py
"""
import json
import re
import sys
from datetime import date

import quickjs

SRC = open('app.js', encoding='utf-8').read()


def slice_between(start_marker, end_marker):
    i = SRC.index(start_marker)
    j = SRC.index(end_marker, i)
    return SRC[i:j]


def extract_fn(name):
    """`function name(...) { ... }` 본문을 중괄호 짝으로 잘라 낸다."""
    m = re.search(r'  function ' + re.escape(name) + r'\s*\(', SRC)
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
    raise SystemExit('중괄호 짝을 못 찾았어요: ' + name)


def extract_var(name):
    m = re.search(r'  var ' + re.escape(name) + r'\s*=\s*', SRC)
    if not m:
        raise SystemExit('변수를 찾지 못했어요: ' + name)
    start = m.start()
    o = SRC.index('{', m.end())
    depth = 0
    for k in range(o, len(SRC)):
        if SRC[k] == '{':
            depth += 1
        elif SRC[k] == '}':
            depth -= 1
            if depth == 0:
                return SRC[start:k + 2]  # 끝의 ';' 까지
    raise SystemExit('객체 끝을 못 찾았어요: ' + name)


parts = []
parts.append("""
var FAKE_TODAY = '2026-12-14';
function pad2(n){ return String(n).padStart(2,'0'); }
function todayStr(){ return FAKE_TODAY; }
function parseYMD(s){ var m=/^(\\d{4})-(\\d{2})-(\\d{2})$/.exec(s||''); if(!m) return null;
  return new Date(+m[1], +m[2]-1, +m[3]); }
function ymd(d){ return d.getFullYear()+'-'+pad2(d.getMonth()+1)+'-'+pad2(d.getDate()); }
function addDays(s,n){ var d=parseYMD(s); if(!d) return ''; d.setDate(d.getDate()+n); return ymd(d); }
function dayDiff(a,b){ var A=parseYMD(a),B=parseYMD(b); if(!A||!B) return null;
  return Math.round((B-A)/86400000); }
function el(tag, cls, text){ return { tag:tag, cls:cls, text:text, children:[],
  appendChild:function(n){ this.children.push(n); }, setAttribute:function(){} }; }
function nameOf(){ return '유진'; }
function emojiOf(){ return '🐻'; }
var S = { room: { birth_a:'', birth_b:'' }, code:'logic-room', me:'a', msgs:[] };
function $(sel){ return null; }
var document = { createTextNode:function(t){ return { text:t }; }, createElement:function(){ return el('div'); } };
""")

# 해시·시드
parts.append(slice_between('  function hash32(str) {', '  function timeMs(iso) {'))
# 생년월일 · 띠 · 별자리 · 운세
parts.append(slice_between('  /* ══════════════ 🎂 생년월일', '  /* ══════════════ 🎮 미니게임'))
# 팡! 스와이프
parts.append(extract_var('G'))
parts.append(re.search(r'  var G_SWIPE = \d+;', SRC).group(0))
for fn in ['gIdx', 'gRow', 'gCol', 'gAdjacent', 'gSwipeTarget']:
    parts.append(extract_fn(fn))
# 답장 스냅샷
parts.append(extract_fn('snapText'))

harness = '\n\n'.join(parts)
harness += """
var T = { pass: 0, fail: [] };
function ok(cond, msg) { if (cond) { T.pass++; } else { T.fail.push(msg); } }
function eq(a, b, msg) { ok(JSON.stringify(a) === JSON.stringify(b), msg + ' (실제 ' + JSON.stringify(a) + ')'); }

/* 1) 띠 */
eq(ZODIAC_NAMES.length, 12, '12간지 12종');
eq(zodiacOf('1994-03-16').n, '개', '1994년 = 개띠');
eq(zodiacOf('1996-08-05').n, '쥐', '1996년 = 쥐띠');
eq(zodiacOf('1988-01-01').n, '용', '1988년 = 용띠');
eq(zodiacOf('2000-12-31').n, '용', '2000년 = 용띠');
eq(zodiacOf('2026-12-14').n, '말', '2026년 = 말띠');
eq(zodiacOf(''), null, '생년월일 없으면 null');
eq([zodiacOf('1994-03-16').em, zodiacOf('1994-03-16').year], ['🐶', 1994], '띠 이모지·연도');

/* 2) 별자리 경계 */
eq(signOfDate('1994-01-01').n, '염소자리', '1/1 염소자리');
eq(signOfDate('1994-01-19').n, '염소자리', '1/19 염소자리');
eq(signOfDate('1994-01-20').n, '물병자리', '1/20 물병자리');
eq(signOfDate('1994-02-18').n, '물병자리', '2/18 물병자리');
eq(signOfDate('1994-02-19').n, '물고기자리', '2/19 물고기자리');
eq(signOfDate('1994-03-16').n, '물고기자리', '3/16 물고기자리');
eq(signOfDate('1994-03-20').n, '물고기자리', '3/20 물고기자리');
eq(signOfDate('1994-03-21').n, '양자리', '3/21 양자리');
eq(signOfDate('1994-07-23').n, '사자자리', '7/23 사자자리');
eq(signOfDate('1994-08-22').n, '사자자리', '8/22 사자자리');
eq(signOfDate('1994-08-23').n, '처녀자리', '8/23 처녀자리');
eq(signOfDate('1994-12-21').n, '사수자리', '12/21 사수자리');
eq(signOfDate('1994-12-22').n, '염소자리', '12/22 염소자리');
eq(signOfDate('1994-03-16').el, '물', '물고기자리 원소 = 물');

/* 3) 띠 궁합 */
eq(zodiacBond(10, 3).k, 'yukhap', '개×토끼 = 육합');
eq(zodiacBond(10, 2).k, 'triad', '개×호랑이 = 삼합');
eq(zodiacBond(10, 10).k, 'same', '개×개 = 같은 띠');
eq(zodiacBond(0, 6).k, 'chung', '쥐×말 = 충');
eq(zodiacBond(10, 4).k, 'chung', '개×용 = 충');
eq(zodiacBond(0, 2).k, 'ok', '쥐×호랑이 = 무난');
eq(zodiacBond(10, 3).pts, 12, '육합 12점');
eq(zodiacBond(10, 2).pts, 14, '삼합 14점');
eq(zodiacBond(0, 6).pts, 0, '충 0점');

/* 4) 별자리 원소 궁합 */
eq(elementBond('불', '공기').pts, 10, '불×공기 10점');
eq(elementBond('공기', '불').pts, 10, '공기×불 10점 (순서 무관)');
eq(elementBond('물', '흙').pts, 10, '물×흙 10점');
eq(elementBond('물', '물').pts, 8, '물×물 8점');
eq(elementBond('불', '물').pts, 2, '불×물 2점 (부딪힘)');
eq(elementBond('공기', '흙').pts, 4, '공기×흙 4점');
eq(elementBond('불', '불').pts, 8, '불×불 8점');

/* 5) 생일 D-day */
var nb = nextBirthday('1994-03-16');
eq(nb.date, '2027-03-16', '12월엔 내년 생일');
eq(nb.days, Math.round((Date.UTC(2027,2,16)-Date.UTC(2026,11,14))/86400000), 'D-day 일수');
eq(nextBirthday('1996-12-14').days, 0, '오늘이 생일 = 0');
eq(nextBirthday('1996-12-13').days, 364, '어제 생일이면 364일 뒤');
eq(nextBirthday('1996-12-15').days, 1, '내일 생일 = 1');
eq(nextBirthday(''), null, '빈 생일 = null');
eq(bdayShort('1994-03-16'), '생일 D-' + nb.days, '칩 문구 D-day');
eq(bdayShort('1996-12-14'), '생일 오늘!', '칩 문구 오늘');
eq(bdayShort('1996-12-15'), '생일 내일!', '칩 문구 내일');

/* 6) 운세 — 생년월일 없을 때 / 있을 때 */
var f0 = dailyFortune();
ok(f0.cb === null, '생년월일 없으면 cb null');
ok(f0.score >= 68 && f0.score <= 98, '기존 점수 범위 68~98 (' + f0.score + ')');
ok(f0.advice === '', '생년월일 없으면 한마디 없음');

S.room.birth_a = '1994-03-16';
S.room.birth_b = '1996-08-05';
var cb = coupleBirth();
ok(!!cb, '두 사람 생년월일이 있으면 coupleBirth');
eq(cb.za.n + '/' + cb.zb.n, '개/쥐', '띠 조합');
eq(cb.sa.n + '/' + cb.sb.n, '물고기자리/사자자리', '별자리 조합');
ok(cb.z.pts >= 0 && cb.z.pts <= 14, '띠 점수 0~14');
ok(cb.e.pts >= 0 && cb.e.pts <= 10, '별자리 점수 0~10');
var seen = {};
var lo = 100, hi = 0;
for (var i = 0; i < 300; i++) {
  S.code = 'room-' + i;
  var f = dailyFortune();
  if (!(f.score >= 58 && f.score <= 99)) T.fail.push('점수 범위 밖: ' + f.score);
  if (f.score !== Math.round(f.score)) T.fail.push('정수 아님: ' + f.score);
  if (!f.advice) T.fail.push('한마디 없음');
  seen[f.score] = true;
  lo = Math.min(lo, f.score); hi = Math.max(hi, f.score);
}
ok(lo >= 58 && hi <= 99, '300개 방 점수 58~99 (' + lo + '~' + hi + ')');
ok(Object.keys(seen).length > 20, '점수가 한 값에 몰리지 않음 (' + Object.keys(seen).length + '종)');
S.code = 'same-room';
var d1 = dailyFortune(), d2 = dailyFortune();
eq([d1.score, d1.color.n, d1.item, d1.date, d1.lineA, d1.advice],
   [d2.score, d2.color.n, d2.item, d2.date, d2.lineA, d2.advice], '같은 방·같은 날 = 같은 운세');
S.code = 'same-room-2';
var d3 = dailyFortune();
ok(d3.color.n !== d1.color.n || d3.item !== d1.item || d3.date !== d1.date || d3.score !== d1.score,
   '다른 방은 다른 운세');
var txt = fortuneText(d1);
ok(txt.indexOf('개띠') >= 0 && txt.indexOf('물고기자리') >= 0, '복사 문구에 띠·별자리');
ok(txt.indexOf('오늘의 한마디') >= 0, '복사 문구에 한마디');
S.room.birth_b = '';
eq(coupleBirth(), null, '한 명만 생년월일 있으면 null');
var txt2 = fortuneText(dailyFortune());
ok(txt2.indexOf('개띠') < 0, '생년월일 없으면 띠 문구 없음');

/* 7) 팡! 스와이프 */
eq(gSwipeTarget(24, 0, 0), -1, '안 움직이면 -1');
eq(gSwipeTarget(24, 10, 10), -1, '23px 이하면 -1');
eq(gSwipeTarget(24, 23, -23), -1, '문턱 미만(23) -1');
eq(gSwipeTarget(24, 25, 0), 25, '오른쪽으로 밀면 오른 칸');
eq(gSwipeTarget(24, -25, 0), 23, '왼쪽으로 밀면 왼 칸');
eq(gSwipeTarget(24, 0, 25), 31, '아래로 밀면 아래 칸');
eq(gSwipeTarget(24, 0, -25), 17, '위로 밀면 위 칸');
eq(gSwipeTarget(24, 40, 12), 25, '가로가 더 크면 가로');
eq(gSwipeTarget(24, 12, -40), 17, '세로가 더 크면 세로');
eq(gSwipeTarget(24, 30, 30), 25, '정대각(가로=세로)은 가로');
eq(gSwipeTarget(0, -25, 0), -1, '왼쪽 끝에서 왼쪽 = 판 밖');
eq(gSwipeTarget(6, 25, 0), -1, '오른쪽 끝에서 오른쪽 = 판 밖');
eq(gSwipeTarget(0, 0, -25), -1, '위 끝에서 위 = 판 밖');
eq(gSwipeTarget(48, 0, 25), -1, '아래 끝에서 아래 = 판 밖');
eq(gSwipeTarget(-1, 30, 0), -1, '시작 칸 없음 = -1');
var bad = 0;
for (var cell = 0; cell < 49; cell++) {
  [[30,0],[-30,0],[0,30],[0,-30]].forEach(function (v) {
    var to = gSwipeTarget(cell, v[0], v[1]);
    if (to >= 0 && !gAdjacent(cell, to)) bad++;
    if (to >= 49) bad++;
  });
}
eq(bad, 0, '모든 칸·네 방향에서 이웃 칸만 나옴');

/* 8) 답장 스냅샷 */
eq(snapText({ kind:'text', text:'자기야 보고싶어' }), '자기야 보고싶어', '텍스트 그대로');
eq(snapText({ kind:'photo', text:'https://x/y.jpg' }), '📷 사진', '사진은 📷 사진');
eq(snapText({ kind:'sticker', text:null }), '😊 이모티콘', '이모티콘 문구');
eq(snapText({ kind:'text', text:new Array(200).join('가') }).length, 140, '긴 톡은 140자로 자름');

"""

ctx = quickjs.Context()
try:
    ctx.eval(harness)
    out = ctx.eval("JSON.stringify({ pass: T.pass, fail: T.fail })")
except Exception as e:  # noqa: BLE001
    print('실행 중 오류:', str(e)[:2000])
    sys.exit(1)

res = json.loads(out)
print('통과 %d개' % res['pass'])
if res['fail']:
    print('실패 %d개:' % len(res['fail']))
    for f in res['fail']:
        print('  -', f)
    sys.exit(1)
print('✅ v40 로직 자체 점검 모두 통과')
