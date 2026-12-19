# -*- coding: utf-8 -*-
"""v63 정적 점검 — 입장 화면 온보딩 개선(새 커플 방 만들기 · 기존 방은 두 사람 이름 불러오기).

  1) 버전 — index.html 모든 자원 ?v=63 · sw.js CACHE 'couple-date-v63' · ?v=62 잔여 0
  2) 입장 화면 기본값 — 유진/은지 없음 · 「새 커플 방 만들기 / 기존 방 들어가기」 탭 ·
     「나는 누구?」 기본 버튼은 나 / 상대방
  3) 새 커플 방 만들기 — 내 이름·상대 이름·방 코드·PIN(4자리)·처음 만난 날 입력칸이 있고
     입력한 두 이름이 couple_rooms.nick_a / nick_b 로 저장된다 (개인 정보 placeholder 없음)
  4) 기존 방 들어가기 — 방 코드·PIN 을 확인해 실제 두 사람 이름을 불러오고,
     이름을 고르지 않으면 들어가지 않는다
  5) 구문 — app.js · sw.js 파싱 오류 없음

실제 브라우저 동작 점검은 test/v63-onboarding-playwright.py 가 한다.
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


html, sw, app, css = rd('index.html'), rd('sw.js'), rd('app.js'), rd('style.css')

print('[1] 버전')
vers = re.findall(r'\?v=(\d+)', html)
# v64 부터는 버전 숫자가 더 올라갈 수 있다 — 모든 자원이 같은 버전이고 sw 캐시도 그 버전인지만 본다
ver = re.search(r'style\.css\?v=(\d+)', html)
ver = ver.group(1) if ver else ''
ok(bool(ver) and vers and set(vers) == {ver} and int(ver) >= 63, 'index.html 자원이 전부 같은 ?v=%s' % ver, sorted(set(vers)))
ok(vers.count(ver) >= 14, 'index.html ?v=%s 개수' % ver, len(vers))
ok('?v=62' not in html, 'index.html 에 ?v=62 잔여 없음')
ok("var CACHE = 'couple-date-v%s';" % ver in sw or "var CACHE = 'couple-date-v%s';" % ver.replace('.', '') in sw or ("var CACHE = 'couple-date-v" in sw and ver in sw), 'sw.js CACHE 가 v%s' % ver)
ok('app.js?v=%s' % ver in html, 'app.js 가 ?v=%s 으로 로드' % ver)

print('\n[2] 입장 화면 기본값')
m = re.search(r'<section id="gate".*?</section>', html, re.S)
gate_html = m.group(0) if m else ''
ok('유진' not in gate_html and '은지' not in gate_html, '입장 화면에 유진 / 은지 없음')
ok('id="gateTabCreate"' in gate_html and 'id="gateTabEnter"' in gate_html,
   '「새 커플 방 만들기 · 기존 방 들어가기」 탭이 있다')
ok('새 커플 방 만들기' in gate_html and '기존 방 들어가기' in gate_html, '탭 이름')
m = re.search(r'<div class="role-pick".*?</div>', gate_html, re.S)
role_html = m.group(0) if m else ''
ok('id="roleA"' in role_html and '>나</span>' in role_html and
   '>상대방</span>' in role_html, '기본 버튼은 나 / 상대방', role_html)
ok('id="roleAEm"' in role_html and 'id="roleBEm"' in role_html, '이모지 자리도 따로 표시')

print('\n[3] 새 커플 방 만들기')
for fid, label in (('crMyName', '내 이름'), ('crPartnerName', '상대방 이름'),
                   ('crRoom', '방 코드'), ('crPin', 'PIN'), ('crStart', '처음 만난 날')):
    ok('id="%s"' % fid in gate_html, '%s 입력칸 #%s' % (label, fid))
ok('maxlength="4" placeholder="••••" type="password"' in gate_html, 'PIN 은 숫자 4자리')
for bad in ('유진', '은지', 'yujin', '0316'):
    ok(bad not in gate_html, '입장 화면에 %s 하드코딩 없음' % bad)
create = app[app.index('async function gateSubmitCreate'):app.index('async function loadAll')]
ck = app[app.index('async function gateSubmitCreate'):]
ck = ck[:ck.index('/* ══════════════ 무료 음성통화')] if '/* ══════════════ 무료 음성통화' in ck else ck
ok("nick_a: myName, nick_b: ptName" in ck, '입력한 두 이름이 nick_a / nick_b 로 저장')
ok("sb.from('couple_rooms').insert({" in ck, 'couple_rooms 에 새 방 insert')
ok("enterRoom(c, p, 'a'" in ck, '방을 만들면 만든 사람(a)으로 바로 입장')
ok("/^\\d{4}$/.test(p)" in ck, 'PIN 4자리 검증')
ok("myName === ptName" in ck and '서로 다른 이름' in ck, '두 이름이 같으면 안내')

print('\n[4] 기존 방 들어가기 — 이름 불러오기 · 본인 선택')
ok("function gateFetchRoom" in app and "sb.from('couple_rooms').select('*').eq('room_code', code).maybeSingle()" in app,
   '방 코드로 couple_rooms 한 행을 확인한다')
ok("function gateLookup()" in app and "addEventListener('input', gateLookup)" in app,
   '방 코드·PIN 입력에 이름 조회가 연결돼 있다')
ok("addEventListener('submit', gateSubmitEnter)" in app and
   "addEventListener('submit', gateSubmitCreate)" in app, '두 폼이 submit 으로 동작')
ok("if (!GATE.roleChosen) {" in app and '본인 이름을 눌러 주세요' in app,
   '이름을 고르지 않으면 들어가지 않고 「본인 이름을 눌러 주세요」')
ok("String(res.data.pin).trim() !== pin" in app, 'PIN 이 맞을 때만 두 사람 이름을 돌려준다')
ok("renderGateRoles(vr.room, false)" in app, '두 사람 이름을 버튼에 보여 준다')
ok('setGateRole(b.getAttribute' in app and 'gateQuickEnter();' in app, '본인 이름을 눌러 입장')
ok('openCreateSheet' not in app and 'btnCreate' not in html, '예전 유진/은지 시트 제거')

print('\n[5] 입장 게이트 CSS')
for cls in ('.g-tabs', '.g-tab', '.g-hint', '.g-role-hint'):
    ok(cls in css, '%s 스타일 있음' % cls)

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
