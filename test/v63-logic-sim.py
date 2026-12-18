# -*- coding: utf-8 -*-
"""v63 자체 점검 — 입장 화면 '나는 누구?' 이름 개선.

  1) 버전 — index.html 의 모든 자원이 ?v=63 · sw.js CACHE 'couple-date-v63' · ?v=62 잔여 0
  2) 입장 화면 기본값 — #roleA = 🐻 흑곰 · #roleB = 🐰 토끼 (유진 / 은지 하드코딩 없음)
  3) 새 방 만들기 — 방 코드·PIN·두 사람 이름 placeholder 가 개인 정보 없는 중립 예시이고
     입력한 두 이름이 nick_a / nick_b 로 저장된다
  4) 방 이름 미리보기 — 방 코드를 넣으면 couple_rooms 에서 nick_a,nick_b 만 읽어
     #roleA/#roleB 를 그 방 이름으로 바꾸고, 없음·오류·RLS 차단이면 흑곰/토끼를 유지.
     PIN 은 읽지 않고 PIN 확인은 enterRoom 에서만 한다. 늦게 온 옛 응답은 무시한다.
  5) 회귀 — renderAll 이 입장 버튼 이름을 방 이름으로 맞춤, app.js 구문 오류 없음

실행: python3 test/v63-logic-sim.py
"""
import json
import os
import re
import sys

import quickjs

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fails = []


def rd(p):
    with open(os.path.join(ROOT, p), encoding='utf-8') as f:
        return f.read()


def ok(cond, label, extra=''):
    if cond:
        print('  ✅', label)
    else:
        fails.append(label)
        print('  ❌', label, extra)


def fn(name, src):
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


html, sw, app = rd('index.html'), rd('sw.js'), rd('app.js')

print('[1] 버전')
vers = re.findall(r'\?v=(\d+)', html)
ok(vers and set(vers) == {'63'}, 'index.html 자원이 전부 ?v=63', sorted(set(vers)))
ok(vers.count('63') >= 14, 'index.html ?v=63 개수', len(vers))
ok('?v=62' not in html, 'index.html 에 ?v=62 잔여 없음')
ok("var CACHE = 'couple-date-v63';" in sw, 'sw.js CACHE = couple-date-v63')
ok("app.js?v=63" in html, 'app.js 가 ?v=63 으로 로드')

print('\n[2] 입장 화면 기본 이름')
m = re.search(r'<div class="role-pick">(.*?)</div>', html, re.S)
role_html = m.group(1) if m else ''
ok('data-role="a" id="roleA"' in role_html and
   '<span class="em">🐻</span><span id="roleAName">흑곰</span>' in role_html,
   '#roleA = 🐻 흑곰', role_html)
ok('data-role="b" id="roleB"' in role_html and
   '<span class="em">🐰</span><span id="roleBName">토끼</span>' in role_html,
   '#roleB = 🐰 토끼', role_html)
ok('유진' not in html and '은지' not in html, 'index.html 에 유진 / 은지 없음')
ok('🙋‍♀️' not in role_html and '💕' not in role_html, '입장 버튼에 개인 이모지 없음')

print('\n[3] 새 방 만들기 — 중립 placeholder · 두 이름 저장')
create_body = fn('openCreateSheet', app)
ok("code.placeholder = '예: our-room';" in create_body, '방 코드 placeholder 중립')
ok("pin.placeholder = '예: 1234';" in create_body, 'PIN placeholder 중립')
ok("na.placeholder = '예: 민수';" in create_body, '내 이름 placeholder 중립')
ok("nb.placeholder = '예: 지영';" in create_body, '상대 이름 placeholder 중립')
ok(not any(x in create_body for x in ['유진', '은지', 'yujin', '0316']),
   '새 방 만들기에 개인 정보 하드코딩 없음')
ok("nick_a: (na.value || '').trim() || '나'" in create_body and
   "nick_b: (nb.value || '').trim() || '자기'" in create_body,
   '입력한 두 이름이 nick_a / nick_b 로 저장')

print('\n[4] 방 이름 미리보기 — 조회 범위·배선')
look = fn('gateLookupRoom', app)
ok("sb.from('couple_rooms').select('nick_a,nick_b')" in look,
   'couple_rooms 에서 nick_a,nick_b 만 select')
ok("select('*')" not in look and 'pin' not in look.lower(),
   'PIN·다른 컬럼은 읽지 않는다')
ok(".eq('room_code', code)" in look and 'maybeSingle()' in look, '방 코드로 한 행만 조회')
ok('setGateRoleLabels(null)' in look, '없음·오류면 기본 이름으로 되돌림')
ok('gateLookupRoom();' in fn('showGate', app), 'showGate 가 저장된 방 코드로 이름 조회')
ok("$('#inRoom').addEventListener('input', function () { scheduleGateLookup(350); });" in app,
   '방 코드 입력에 디바운스 조회 연결')
ok('setGateRoleLabels(S.room);' in fn('renderAll', app) and
   'roleAName' not in fn('renderAll', app),
   'renderAll 이 입장 버튼 이름을 방 이름으로 맞춤')
ok('splitNick' in fn('setGateRoleLabels', app), '이름 끝 동물 이모지도 함께 반영')
ok("p.name !== '나' && p.name !== '자기'" in fn('setGateRoleLabels', app),
   "이름 없는 방의 기본값('나'/'자기')은 캐릭터 이름 유지")

print('\n[5] 방 이름 미리보기 — quickjs 로 실제 동작 점검')
pieces = [
    fn('splitNick', app),
    fn('setGateRoleLabels', app),
    fn('gateLookupRoom', app),
    fn('scheduleGateLookup', app),
    app[app.index('  var GATE_ROLES = {'):app.index('  function setGateRoleLabels')],
    app[app.index('  var gateLookupSeq = '):app.index('  function gateLookupRoom')],
]

HARNESS = r"""
function FakeEl(id) { this.id = id; this.textContent = ''; this.value = ''; this.hidden = false; this._kids = {}; }
FakeEl.prototype.querySelector = function (s) { return this._kids[s] || null; };
var __els = {};
['#gate', '#inRoom', '#roleA', '#roleB', '#roleAName', '#roleBName'].forEach(function (s) { __els[s] = new FakeEl(s); });
__els['#roleA']._kids['.em'] = new FakeEl('emA');
__els['#roleB']._kids['.em'] = new FakeEl('emB');
function $(s) { return __els[s] || null; }
var __calls = [];
var sb = {
  from: function (tbl) {
    var q = { table: tbl, selectArg: '', code: '', eqKey: '' };
    return {
      select: function (cols) {
        q.selectArg = cols;
        return {
          eq: function (k, v) {
            q.eqKey = k; q.code = v;
            return {
              maybeSingle: function () {
                return { then: function (okFn, failFn) { __calls.push({ q: q, ok: okFn, fail: failFn }); } };
              }
            };
          }
        };
      }
    };
  }
};
var __timeouts = [];
function setTimeout(fn, ms) { var t = { fn: fn, ms: ms, cleared: false }; __timeouts.push(t); return t; }
function clearTimeout(t) { if (t) t.cleared = true; }
var S = { me: 'a' };
"""

TESTS = r"""
var out = {};
function labels() {
  return [__els['#roleA']._kids['.em'].textContent, __els['#roleAName'].textContent,
          __els['#roleB']._kids['.em'].textContent, __els['#roleBName'].textContent];
}
function resetGate(code, hidden) {
  __els['#gate'].hidden = !!hidden;
  __els['#inRoom'].value = code || '';
  __calls.length = 0;
  __timeouts.length = 0;
  gateLookupSeq = 0; gateLookupTimer = null;
  setGateRoleLabels(null);
}

/* 기본 · 방 이름 반영 */
resetGate('');
out['default'] = labels();
setGateRoleLabels({ nick_a: '민수 🐻', nick_b: '지연 🐰' });
out['named'] = labels();
setGateRoleLabels({ nick_a: '유진', nick_b: '은지' });
out['noEmoji'] = labels();
setGateRoleLabels({ nick_a: '민수 🦊', nick_b: '지연 🐱' });
out['customEmoji'] = labels();
setGateRoleLabels({ nick_a: '나', nick_b: '자기' });
out['generic'] = labels();
setGateRoleLabels({ nick_a: '', nick_b: null });
out['empty'] = labels();

/* 조회 성공 — 소문자로 정규화 · nick_a,nick_b 만 */
resetGate('Our-Room');
gateLookupRoom();
out['callCount1'] = __calls.length;
out['selectArg'] = __calls.length ? __calls[0].q.selectArg : '';
out['table'] = __calls.length ? __calls[0].q.table : '';
out['eqKey'] = __calls.length ? __calls[0].q.eqKey : '';
out['code'] = __calls.length ? __calls[0].q.code : '';
if (__calls.length) __calls[0].ok({ data: { nick_a: '민수 🐻', nick_b: '지연 🐰' }, error: null });
out['lookupOk'] = labels();

/* 방 없음 · RLS 오류 · 네트워크 거절 → 흑곰/토끼 유지 */
resetGate('no-room');
gateLookupRoom();
__calls[0].ok({ data: null, error: null });
out['notFound'] = labels();

resetGate('blocked');
gateLookupRoom();
__calls[0].ok({ data: null, error: { message: 'permission denied' } });
out['rlsError'] = labels();

resetGate('neterr');
gateLookupRoom();
__calls[0].fail(new Error('offline'));
out['netError'] = labels();

/* 늦게 온 옛 응답은 무시 */
resetGate('room-a');
gateLookupRoom();
__els['#inRoom'].value = 'room-b';
gateLookupRoom();
out['twoCalls'] = __calls.length;
__calls[0].ok({ data: { nick_a: '옛방 🐻', nick_b: '옛사람 🐰' }, error: null });
out['staleIgnored'] = labels();
__calls[1].ok({ data: { nick_a: '새방 🐻', nick_b: '새사람 🐰' }, error: null });
out['latestApplied'] = labels();

/* 이미 입장해 문이 닫힌 화면에서는 조회도, 이름 변경도 하지 않는다 */
resetGate('our-room');
setGateRoleLabels({ nick_a: '민수 🐻', nick_b: '지연 🐰' });
__els['#gate'].hidden = true;
gateLookupRoom();
out['hiddenCalls'] = __calls.length;
out['hiddenLabels'] = labels();

/* 빈 코드 · 잘못된 코드 → 기본 이름, 조회 없음 */
resetGate('');
setGateRoleLabels({ nick_a: '민수 🐻', nick_b: '지연 🐰' });
gateLookupRoom();
out['emptyCalls'] = __calls.length;
out['emptyReset'] = labels();

resetGate('한글코드');
gateLookupRoom();
out['badCalls'] = __calls.length;
out['badReset'] = labels();

/* 입력 디바운스 — 이전 예약은 취소되고 마지막 한 번만 350ms 뒤 실행 */
resetGate('');
scheduleGateLookup(350);
var firstT = __timeouts[__timeouts.length - 1];
scheduleGateLookup(350);
out['debounceCleared'] = firstT.cleared;
out['debounceMs'] = __timeouts[__timeouts.length - 1].ms;
__els['#inRoom'].value = 'our-room';
__timeouts[__timeouts.length - 1].fn();
out['debouncedCalls'] = __calls.length;
"""

boot = HARNESS + '\n'.join(pieces) + TESTS + '\n'
ctx = quickjs.Context()
ctx.eval('var __RESULT__ = (function(){' + boot + '\nreturn out;})();')
r = json.loads(ctx.eval('JSON.stringify(__RESULT__)'))


def check(label, got, want):
    good = got == want
    print(('  ✓ ' if good else '  ✗ ') + label + ' → ' + repr(got) + ('' if good else ' (기대 ' + repr(want) + ')'))
    if not good:
        fails.append(label)


check('기본 이름', r['default'], ['🐻', '흑곰', '🐰', '토끼'])
check('방 이름 + 이모지', r['named'], ['🐻', '민수', '🐰', '지연'])
check('이모지 없는 이름은 캐릭터 이모지', r['noEmoji'], ['🐻', '유진', '🐰', '은지'])
check('방에서 고른 동물 이모지', r['customEmoji'], ['🦊', '민수', '🐱', '지연'])
check("이름 없는 방('나'/'자기')은 캐릭터 이름", r['generic'], ['🐻', '흑곰', '🐰', '토끼'])
check('빈 이름도 캐릭터 이름', r['empty'], ['🐻', '흑곰', '🐰', '토끼'])

check('방 코드 조회 1회', r['callCount1'], 1)
check('조회 테이블', r['table'], 'couple_rooms')
check('조회 컬럼은 nick_a,nick_b 뿐', r['selectArg'], 'nick_a,nick_b')
check('조회 키', r['eqKey'], 'room_code')
check('방 코드 소문자 정규화', r['code'], 'our-room')
check('조회 성공 → 방 이름', r['lookupOk'], ['🐻', '민수', '🐰', '지연'])

check('방 없음 → 기본 이름', r['notFound'], ['🐻', '흑곰', '🐰', '토끼'])
check('RLS 오류 → 기본 이름', r['rlsError'], ['🐻', '흑곰', '🐰', '토끼'])
check('네트워크 오류 → 기본 이름', r['netError'], ['🐻', '흑곰', '🐰', '토끼'])

check('코드 두 번 조회', r['twoCalls'], 2)
check('늦게 온 옛 응답 무시', r['staleIgnored'], ['🐻', '흑곰', '🐰', '토끼'])
check('최신 코드 응답 반영', r['latestApplied'], ['🐻', '새방', '🐰', '새사람'])

check('입장 후 숨은 화면은 조회 안 함', r['hiddenCalls'], 0)
check('입장 후 숨은 화면 이름 유지', r['hiddenLabels'], ['🐻', '민수', '🐰', '지연'])

check('빈 코드는 조회 안 함', r['emptyCalls'], 0)
check('빈 코드 → 기본 이름', r['emptyReset'], ['🐻', '흑곰', '🐰', '토끼'])
check('잘못된 코드는 조회 안 함', r['badCalls'], 0)
check('잘못된 코드 → 기본 이름', r['badReset'], ['🐻', '흑곰', '🐰', '토끼'])
check('디바운스 — 앞 예약 취소', r['debounceCleared'], True)
check('디바운스 — 350ms', r['debounceMs'], 350)
check('디바운스 뒤 한 번 조회', r['debouncedCalls'], 1)

print('\n[6] 구문 점검')
try:
    quickjs.Context().eval('new Function(' + json.dumps(app) + ')')
    ok(True, 'app.js 구문 오류 없음 (quickjs Function 파싱)')
except Exception as e:  # noqa
    ok(False, 'app.js 구문 오류 없음', str(e))
try:
    quickjs.Context().eval("var self = { addEventListener: function () {}, location: { origin: '' } };\n" + sw)
    ok(True, 'sw.js 구문 오류 없음')
except Exception as e:  # noqa
    ok(False, 'sw.js 구문 오류 없음', str(e))

print('\n결과: ' + ('모두 통과' if not fails else str(len(fails)) + '건 실패'))
sys.exit(1 if fails else 0)
