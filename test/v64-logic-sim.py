# -*- coding: utf-8 -*-
"""v64 정적 점검 — 「혼자 테스트하기 (1인 체험)」 입장.

  1) 버전 — index.html 모든 자원 ?v=64 · sw.js CACHE 'couple-date-v64' · ?v=63 잔여 0
  2) 입장 화면 — 「혼자 테스트하기」 버튼(#btnSoloTest) · 1인 체험 · 일반 사용자 권한 안내
  3) 혼자 테스트 방 — 'solo-' + 무작위 12자 · 무작위 PIN 4자리 · 일반 사용자(me=a)로 입장 ·
     couple_rooms 에 임시 방 하나만 insert (기존 방·다른 방을 읽거나 쓰지 않는다)
  4) 격리 — 혼자 테스트 방에서는 통화·푸시 구독·알림 권한 안내를 끄고,
     정식 방 만들기에서는 'solo-' 로 시작하는 코드를 막는다
  5) 정식 커플 방 전환 — 설정 시트의 안내 상자 · 「정식 커플 방 만들기 (전환)」 · 상단 띠 「정식 방 →」
  6) 운영자 권한 없음 — 관리자 역할·서비스 롤 키를 쓰지 않는다
  7) 구문 — app.js · sw.js 파싱 오류 없음

실제 브라우저 동작 점검은 test/v64-solo-playwright.py 가 한다.
실행: python3 test/v64-logic-sim.py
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


html, sw, app, css = rd('index.html'), rd('sw.js'), rd('app.js'), rd('style.css')

print('[1] 버전')
vers = re.findall(r'\?v=(\d+)', html)
ok(vers and set(vers) == {'64'}, 'index.html 자원이 전부 ?v=64', sorted(set(vers)))
ok(vers.count('64') >= 14, 'index.html ?v=64 개수', len(vers))
ok('?v=63' not in html, 'index.html 에 ?v=63 잔여 없음')
ok("var CACHE = 'couple-date-v64';" in sw, 'sw.js CACHE = couple-date-v64')
ok('app.js?v=64' in html, 'app.js 가 ?v=64 으로 로드')

print('\n[2] 입장 화면 — 혼자 테스트하기 버튼')
m = re.search(r'<section id="gate".*?</section>', html, re.S)
gate_html = m.group(0) if m else ''
ok('id="btnSoloTest"' in gate_html, '혼자 테스트하기 버튼 #btnSoloTest')
ok('혼자 테스트하기' in gate_html and '1인 체험' in gate_html, '버튼 이름 「혼자 테스트하기 · 1인 체험」')
ok('일반 사용자 권한' in gate_html, '일반 사용자 권한이라고 안내')
ok('id="gateSolo"' in gate_html, '혼자 테스트 안내 묶음 #gateSolo')
ok('유진' not in gate_html and '은지' not in gate_html, '입장 화면에 유진 / 은지 없음')
ok('id="soloBar"' in html and 'id="soloBarBtn"' in html, '혼자 테스트 중 상단 띠 #soloBar · 「정식 방 →」')
mbar = re.search(r'<div class="solo-bar" id="soloBar"[^>]*>.*?</div>', html, re.S)
bar_html = mbar.group(0) if mbar else ''
ok('혼자 테스트 중' in bar_html and '일반 사용자 권한' in bar_html, '상단 띠에 혼자 테스트 중 · 일반 사용자 권한')

print('\n[3] 혼자 테스트 방 만들기')
ok("var SOLO_PREFIX = 'solo-';" in app, "방 코드 접두사 'solo-'")
ok('function isSoloCode(' in app and 'function isSolo()' in app and 'function applySoloUi()' in app,
   '혼자 테스트 판별·표시 함수')
m = re.search(r'function soloRandomCode\(\).*?\n  \}', app, re.S)
rc = m.group(0) if m else ''
ok('getRandomValues' in rc and 'i < 12' in rc, '무작위 12자 (crypto.getRandomValues)')
ok('function soloRandomPin()' in app and '1000 + Math.floor(Math.random() * 9000)' in app,
   '무작위 PIN 4자리(1000~9999)')
m = re.search(r'async function gateStartSolo\(\).*?\n  \}\n', app, re.S)
gs = m.group(0) if m else ''
ok(bool(gs), 'gateStartSolo 함수가 있다')
ok("nick_a: '테스터', nick_b: '테스트 짝꿍'" in gs, '일반 이름(테스터 · 테스트 짝꿍)으로 임시 방')
ok('room_code: code, pin: pin' in gs and "sb.from('couple_rooms').insert({" in gs,
   'couple_rooms 에 임시 방 하나만 insert')
ok("enterRoom(code, pin, 'a'" in gs, '일반 사용자(a)로 바로 입장')
ok("eq('room_code', code).maybeSingle()" in gs, '만든 방 코드가 겹치지 않는지 확인')
ok("addEventListener('click', gateStartSolo)" in app, '버튼에 gateStartSolo 연결')

print('\n[4] 격리 · 권한')
ok("if (isSoloCode(c)) { $('#gateErr').textContent = 'solo- 로 시작하는 코드는 혼자 테스트 전용" in app,
   '정식 방 만들기에서 solo- 코드를 막는다')
for fn, frag in (
    ('savePushSub', "if (isSolo()) return;                    /* v64 — 혼자 테스트 방은 알림 구독을 저장하지 않는다 */"),
    ('subscribePush', "if (isSolo()) return false;              /* v64 — 혼자 테스트 방에는 알릴 상대가 없다 */"),
    ('refreshPushSubscription', "function refreshPushSubscription() {\n    if (isSolo()) return;"),
    ('sendPushToPartner', "function sendPushToPartner(kind, text) {\n    if (!sb || !S.code || isSolo()) return;"),
    ('subscribeCall', "function subscribeCall() {\n    if (!sb || !S.code) return;\n    if (isSolo()) return;"),
    ('startCall', "async function startCall() {\n    if (!sb || !S.code) { toast('방에 들어간 뒤에 통화할 수 있어요'); return; }\n    if (isSolo())"),
):
    ok(frag in app, '%s — 혼자 테스트 방이면 쉰다' % fn)
ok("var need = !isSolo() && on && pushSupported()" in app, '혼자 테스트 방은 알림 권한 빨간 점을 띄우지 않는다')
ok("if (isSolo()) { toast('🧪 혼자 테스트 방에는 알림을 보낼 상대가 없어요" in app, '🔔 을 누르면 안내만')
ok("if (isSolo()) { toast('🧪 혼자 테스트 방에는 통화할 상대가 없어요" in app, '📞 을 누르면 안내만')
ok('if (!isSolo()) refreshPushSubscription();' in app, '입장 시 혼자 테스트 방은 푸시를 구독하지 않는다')
ok('if (!isSolo() && isAlertOn() && pushSupported() && Notification.permission === \'default\')' in app,
   '입장 시 혼자 테스트 방은 🔔 안내 토스트를 띄우지 않는다')

print('\n[5] 정식 커플 방 전환')
ok('function soloToOfficial()' in app, 'soloToOfficial 함수')
ok("'💕 정식 커플 방 만들기 (전환)'" in app, '설정 시트에 「정식 커플 방 만들기 (전환)」')
ok("el('b', null, '🧪 지금은 혼자 테스트 중이에요')" in app, '설정 시트에 혼자 테스트 안내 상자')
ok("localStorage.setItem('cd_prefill_name', nameOf(S.me))" in app, '전환할 때 내 이름을 다음 입장 화면에 채운다')
ok("var pf = localStorage.getItem('cd_prefill_name');" in app, '입장 화면에서 이름 미리 채우기')
ok("addEventListener('click', soloToOfficial)" in app, '상단 띠 「정식 방 →」 연결')
ok("if (!isSolo()) {\n      var share = el('button', 'btn-ghost', '🔗 우리 방 링크 복사');" in app,
   '혼자 테스트 방은 초대 링크를 만들지 않는다')
ok("isSolo() ? '⚙️ 혼자 테스트 방 설정' : '⚙️ 우리 방 설정'" in app, '설정 시트 제목이 혼자 테스트 방으로 바뀐다')

print('\n[6] 운영자 권한 없음')
ok('service_role' not in app and 'serviceRole' not in app and 'SERVICE_ROLE' not in app,
   '서비스 롤 키(운영자 권한)를 쓰지 않는다')
ok('isAdmin' not in app and 'S.admin' not in app and 'role: \'admin\'' not in app,
   '관리자 역할 플래그가 없다')
ok("var SB_KEY = 'eyJ" in app and app.count('SB_KEY') >= 2, '클라이언트는 anon(publishable) 키만 사용')

print('\n[7] CSS')
for cls in ('.g-solo', '.g-solo-btn', '.g-solo-note', '.solo-bar', '.solo-note', '.solo-go'):
    ok(cls in css, '%s 스타일 있음' % cls)

print('\n[8] 구문 점검')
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
