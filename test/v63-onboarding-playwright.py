# -*- coding: utf-8 -*-
"""v63 입장 화면 개선 점검 — 처음 켠 사용자도 내 이름으로 새 방을 만들고, 기존 방은 두 사람 이름을 불러와 고른다.

  A. 첫 화면 (새 사용자)
     1) 기본 이름 유진·은지가 없다 · 「새 커플 방 만들기」 탭이 먼저 열린다
     2) 빈칸·형식 오류를 친절하게 알려 준다 (이름 → 방 코드 → PIN 4자리)
     3) 내 이름·상대 이름·방 코드·PIN·처음 만난 날로 방을 만들면 couple_rooms 에 저장되고 바로 입장
     4) 입장 뒤 톡 보내기 · 사진 피드 올리기가 동작한다 (JS 오류 0)
  B. 기존 방 들어가기
     5) 틀린 PIN 이면 두 사람 이름을 보여 주지 않고 「PIN이 맞지 않아요」
     6) 맞는 PIN 이면 「나는 누구?」 버튼에 그 방의 실제 두 사람 이름이 뜬다
     7) 이름을 고르지 않고 들어가기를 누르면 「본인 이름을 눌러 주세요」
     8) 상대(지영)를 고르면 me=b 로 들어간다 — 톡·피드가 보이고 답장도 보낸다
  C. 기존 자동로그인 링크(?room=&pin=&me=b)는 예전처럼 곧바로 들어간다
  D. 유진님·은지님 기존 방(토끼와흑곰 / 0316)은 그대로 있다 (읽기만)
  E. 320px 폭에서 입장 화면(새 방·기존 방)이 가로로 넘치지 않는다

테스트 방(v63checkXXXX)은 끝나면 지운다.
"""
import atexit
import functools
import json
import os
import random
import threading
import urllib.parse
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

os.environ['LD_LIBRARY_PATH'] = ('/workspace/.local/chromelibs-root/usr/lib/x86_64-linux-gnu:'
                                 '/workspace/.local/chromelibs-root/lib/x86_64-linux-gnu')
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8933
BASE = 'http://127.0.0.1:%d/index.html' % PORT
SHOTS = '/workspace/tmp/v63shots'
os.makedirs(SHOTS, exist_ok=True)
PHOTO = '/workspace/test-assets/test-photo.jpg'

ROOM = 'v63check%d' % random.randint(1000, 9999)
PIN = '4821'
MY, PT = '민수', '지영'
DATE = '2025-05-20'
CHAT1 = 'v63 첫 톡 — 우리 방이야'
CHAT2 = 'v63 지영 답장'
CAPTION = 'v63 첫 사진'

SB = 'https://njydvqnzdfuecffandoj.supabase.co'
KEY = ('eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Im5qeWR2cW56ZGZ1ZWNmZmFuZG9q'
       'Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTcyMjU5MzksImV4cCI6MjExMjgwMTkzOX0.'
       'FPFg3Aa5L7PxBHAjquo_qsVbaenABv91PKgBZBHADwE')
HDR = {'apikey': KEY, 'Authorization': 'Bearer ' + KEY, 'Content-Type': 'application/json'}
TABLES = ['couple_messages', 'couple_map', 'couple_comments', 'couple_diaries', 'couple_plans',
          'couple_bucket', 'couple_feed', 'couple_push_subs', 'couple_rooms']
fails = []


class _Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


_srv = ThreadingHTTPServer(('127.0.0.1', PORT), functools.partial(_Quiet, directory=ROOT))
_srv.daemon_threads = True
threading.Thread(target=_srv.serve_forever, daemon=True).start()


def ok(cond, label, extra=''):
    if cond:
        print('  ✅', label)
    else:
        fails.append(label + ((' — ' + str(extra)) if extra != '' else ''))
        print('  ❌', label, extra)


def rest(path, method='GET', body=None, prefer=None):
    h = dict(HDR)
    if prefer:
        h['Prefer'] = prefer
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(SB + '/rest/v1' + path, data=data, method=method, headers=h)
    with urllib.request.urlopen(req, timeout=25) as r:
        raw = r.read()
    return json.loads(raw) if raw else None


def wipe_room(code):
    for tbl in TABLES:
        try:
            rest('/' + tbl + '?room_code=eq.' + urllib.parse.quote(code), method='DELETE')
        except Exception as e:
            print('  (정리 실패 %s: %s)' % (tbl, e))


def wait_gate(pg):
    pg.wait_for_selector('#gate:not([hidden])', timeout=25000)
    pg.wait_for_timeout(500)


def wait_enter(pg):
    pg.wait_for_selector('#views:not([hidden])', timeout=30000)
    pg.wait_for_timeout(2600)


wipe_room(ROOM)
atexit.register(wipe_room, ROOM)   # 중간에 실패해도 테스트 방은 남기지 않는다
errors = []
with sync_playwright() as p:
    br = p.chromium.launch()

    # ── A. 첫 화면 · 새 커플 방 만들기 ───────────────────────────────────────
    print('A. 첫 화면 · 새 커플 방 만들기')
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                         is_mobile=True, has_touch=True, service_workers='block')
    pg = ctx.new_page()
    pg.on('console', lambda m: errors.append('A console: ' + m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errors.append('A pageerror: ' + str(e)))
    pg.goto(BASE)
    wait_gate(pg)
    gtxt = pg.inner_text('#gate')
    ok('유진' not in gtxt and '은지' not in gtxt, '첫 화면에 유진·은지 이름이 기본으로 박혀 있지 않다')
    ok(pg.is_visible('#gateCreateForm') and not pg.is_visible('#gateEnterForm'),
       '처음에는 「새 커플 방 만들기」 탭이 열려 있다')
    ok(pg.get_attribute('#gateTabCreate', 'aria-selected') == 'true', '새 방 탭이 선택 표시')
    ok(pg.input_value('#crMyName') == '' and pg.input_value('#crPartnerName') == ''
       and pg.input_value('#crRoom') == '', '새 방 입력칸이 비어 있다')
    pg.screenshot(path=SHOTS + '/390-gate-create.png')

    pg.click('#btnGateCreate')
    ok('내 이름' in pg.inner_text('#gateErr'), '빈 내 이름을 알려 준다', pg.inner_text('#gateErr'))
    pg.fill('#crMyName', MY)
    pg.click('#btnGateCreate')
    ok('상대방 이름' in pg.inner_text('#gateErr'), '빈 상대 이름을 알려 준다', pg.inner_text('#gateErr'))
    pg.fill('#crPartnerName', PT)
    pg.fill('#crRoom', 'ab')
    pg.fill('#crPin', PIN)
    pg.click('#btnGateCreate')
    ok('방 코드' in pg.inner_text('#gateErr'), '짧은 방 코드를 알려 준다', pg.inner_text('#gateErr'))
    pg.fill('#crRoom', ROOM)
    pg.fill('#crPin', '12')
    pg.click('#btnGateCreate')
    ok('4자리' in pg.inner_text('#gateErr'), 'PIN 4자리를 알려 준다', pg.inner_text('#gateErr'))
    pg.fill('#crPin', PIN)
    pg.fill('#crStart', DATE)
    pg.click('#btnGateCreate')
    wait_enter(pg)
    ok(pg.is_hidden('#gate'), '방을 만들면 바로 입장한다')
    ok(pg.is_visible('#ddayCard .dday-card'), '「우리」 홈 카드가 그려졌다')
    row = rest('/couple_rooms?select=room_code,pin,nick_a,nick_b,start_date&room_code=eq.' + ROOM)
    ok(len(row) == 1 and row[0]['pin'] == PIN and row[0]['nick_a'] == MY and row[0]['nick_b'] == PT
       and row[0]['start_date'] == DATE, 'couple_rooms 에 내 이름·상대 이름·PIN·만난 날이 저장됐다', row)
    ok(pg.evaluate("() => localStorage.getItem('cd_me')") == 'a', '만든 사람은 me=a 로 들어간다')
    pg.screenshot(path=SHOTS + '/390-after-create-home.png')

    pg.click('.nav button[data-tab="chat"]')
    pg.wait_for_timeout(900)
    pg.fill('#chatInput', CHAT1)
    pg.click('#chatSend')
    pg.wait_for_timeout(2200)
    ok(pg.evaluate("(s) => [...document.querySelectorAll('#chatList .msg .bubble')].some(b => b.textContent.includes(s))", CHAT1),
       '톡 보내기가 동작한다')
    m1 = rest('/couple_messages?select=sender,text&room_code=eq.' + ROOM + '&order=id.desc&limit=1')
    ok(len(m1) == 1 and m1[0]['sender'] == 'a' and m1[0]['text'] == CHAT1, '보낸 톡이 상대(a)로 저장됐다', m1)

    pg.click('.nav button[data-tab="feed"]')
    pg.wait_for_timeout(900)
    pg.set_input_files('#photoFile', PHOTO)
    pg.wait_for_selector('#sheet.on', timeout=8000)
    pg.wait_for_timeout(500)
    pg.fill('#sheetBody textarea', CAPTION)
    pg.evaluate("() => { const b = [...document.querySelectorAll('#sheetBody .acts button')].find(x => x.textContent.includes('올리기')); if (b) b.click(); }")
    pg.wait_for_timeout(4200)
    f1 = rest('/couple_feed?select=sender,caption&room_code=eq.' + ROOM)
    ok(len(f1) >= 1 and f1[0]['caption'] == CAPTION and f1[0]['sender'] == 'a', '사진 피드 올리기가 동작한다', f1)
    ok(pg.evaluate("() => document.querySelectorAll('#feedList .post').length") >= 1, '피드에 사진 카드가 보인다')
    for tab, sel in (('home', '#ddayCard'), ('diary', '#dyCalGrid .cal-cell'), ('cycle', '#calGrid .cal-cell'), ('map', '#koreaSvg path')):
        pg.click('.nav button[data-tab="%s"]' % tab)
        pg.wait_for_timeout(700)
        ok(pg.evaluate("(s) => document.querySelectorAll(s).length", sel) > 0, '%s 탭이 그려진다' % tab)
    ok(len(errors) == 0, 'A 화면 JS 오류 0건', '; '.join(errors[:4]))
    ctx.close()

    # ── B. 기존 방 들어가기 ────────────────────────────────────────────────
    print('B. 기존 방 들어가기 — 두 사람 이름 불러오기 · 고르기')
    ctx2 = br.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                          is_mobile=True, has_touch=True, service_workers='block')
    pg2 = ctx2.new_page()
    e2 = []
    pg2.on('console', lambda m: e2.append('B console: ' + m.text) if m.type == 'error' else None)
    pg2.on('pageerror', lambda e: e2.append('B pageerror: ' + str(e)))
    pg2.goto(BASE)
    wait_gate(pg2)
    pg2.click('#gateTabEnter')
    pg2.wait_for_timeout(400)
    ok(pg2.is_visible('#gateEnterForm') and not pg2.is_visible('#gateCreateForm'), '「기존 방 들어가기」 탭으로 바뀐다')
    ok(pg2.inner_text('#roleAName') == '나' and pg2.inner_text('#roleBName') == '상대방',
       '방을 확인하기 전에는 버튼이 「나 / 상대방」')
    pg2.fill('#inRoom', ROOM)
    pg2.fill('#inPin', '0000')
    pg2.wait_for_timeout(1400)
    ok(pg2.inner_text('#roleAName') == '나' and pg2.inner_text('#roleBName') == '상대방',
       '틀린 PIN 이면 두 사람 이름을 보여 주지 않는다')
    pg2.click('#btnEnter')
    pg2.wait_for_timeout(1600)
    ok('PIN이 맞지 않아요' in pg2.inner_text('#gateErr'), '틀린 PIN 안내가 뜬다', pg2.inner_text('#gateErr'))
    pg2.fill('#inPin', PIN)
    try:
        pg2.wait_for_function("(n) => document.getElementById('roleAName').textContent === n", arg=MY, timeout=10000)
        pg2.wait_for_function("(n) => document.getElementById('roleBName').textContent === n", arg=PT, timeout=10000)
        names_ok = True
    except Exception as ex:
        names_ok = False
    ok(names_ok, '맞는 PIN 이면 실제 두 사람 이름(%s·%s)이 버튼에 뜬다' % (MY, PT),
       pg2.inner_text('#rolePick'))
    ok(pg2.evaluate("() => document.getElementById('roleA').classList.contains('on') || document.getElementById('roleB').classList.contains('on')") is False,
       '처음에는 어느 이름도 골라져 있지 않다')
    ok('이름을 불러왔어요' in pg2.inner_text('#roleHint'), '이름을 불러왔다고 안내한다', pg2.inner_text('#roleHint'))
    pg2.screenshot(path=SHOTS + '/390-gate-enter-names.png')
    pg2.click('#btnEnter')
    pg2.wait_for_timeout(1500)
    ok('본인 이름을 눌러 주세요' in pg2.inner_text('#gateErr'), '이름을 고르지 않으면 들어가지 않고 안내한다', pg2.inner_text('#gateErr'))
    pg2.click('#roleB')
    wait_enter(pg2)
    ok(pg2.is_hidden('#gate'), '상대 이름을 누르면 들어간다')
    ok(pg2.evaluate("() => localStorage.getItem('cd_me')") == 'b', '고른 사람이 me=b 로 저장된다')
    ok('me=b' in pg2.url, '주소에도 me=b 가 남는다', pg2.url)
    ok(pg2.evaluate("(s) => [...document.querySelectorAll('#chatList .msg .bubble')].some(b => b.textContent.includes(s))", CHAT1),
       '앞서 보낸 톡이 그대로 보인다')
    pg2.click('.nav button[data-tab="chat"]')
    pg2.wait_for_timeout(900)
    pg2.fill('#chatInput', CHAT2)
    pg2.click('#chatSend')
    pg2.wait_for_timeout(2200)
    m2 = rest('/couple_messages?select=sender,text&room_code=eq.' + ROOM + '&order=id.desc&limit=1')
    ok(len(m2) == 1 and m2[0]['sender'] == 'b' and m2[0]['text'] == CHAT2, '지영(b) 답장이 b 로 저장됐다', m2)
    ok(pg2.evaluate("() => document.querySelectorAll('#chatList .msg .bubble').length") >= 2, '톡 두 개가 보인다')
    pg2.click('.nav button[data-tab="feed"]')
    pg2.wait_for_timeout(900)
    ok(pg2.evaluate("() => document.querySelectorAll('#feedList .post').length") >= 1, '피드 사진이 보인다')
    ok(len(e2) == 0, 'B 화면 JS 오류 0건', '; '.join(e2[:4]))
    ctx2.close()

    # ── C. 기존 자동로그인 링크 ─────────────────────────────────────────────
    print('C. 기존 자동로그인 링크(?room=&pin=&me=b)')
    ctx3 = br.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                          is_mobile=True, has_touch=True, service_workers='block')
    pg3 = ctx3.new_page()
    e3 = []
    pg3.on('pageerror', lambda e: e3.append('C pageerror: ' + str(e)))
    pg3.goto(BASE + '?room=%s&pin=%s&me=b' % (ROOM, PIN))
    pg3.wait_for_selector('#views:not([hidden])', timeout=30000)
    pg3.wait_for_timeout(2600)
    ok(pg3.is_hidden('#gate'), '링크로 열면 입장 화면 없이 곧바로 들어간다')
    ok(pg3.evaluate("() => localStorage.getItem('cd_me')") == 'b', 'me=b 세션이 유지된다')
    ok(len(e3) == 0, 'C 화면 JS 오류 0건', '; '.join(e3[:3]))
    ctx3.close()

    # ── D. 유진님·은지님 기존 방 그대로 (읽기만) ─────────────────────────────
    print('D. 기존 방 보존 확인 (읽기만)')
    yroom = rest('/couple_rooms?select=room_code,pin&room_code=eq.' + urllib.parse.quote('토끼와흑곰'))
    ok(len(yroom) == 1 and str(yroom[0]['pin']) == '0316', '기존 방(토끼와흑곰 / PIN 0316)이 그대로 있다')

    # ── E. 320px 입장 화면 ─────────────────────────────────────────────────
    print('E. 320px 폭 입장 화면')
    ctx4 = br.new_context(viewport={'width': 320, 'height': 700}, device_scale_factor=2,
                          is_mobile=True, has_touch=True, service_workers='block')
    pg4 = ctx4.new_page()
    e4 = []
    pg4.on('pageerror', lambda e: e4.append('E pageerror: ' + str(e)))
    pg4.goto(BASE)
    wait_gate(pg4)
    ov1 = pg4.evaluate("""() => {
      const out = [];
      for (const el of document.querySelectorAll('#gate, .g-card, .g-tabs, #gateCreateForm, #gateCreateForm .g-row')) {
        if (el.scrollWidth > el.clientWidth + 1) out.push((el.id || el.className) + ' ' + el.scrollWidth + '/' + el.clientWidth);
      }
      if (document.documentElement.scrollWidth > 321) out.push('doc ' + document.documentElement.scrollWidth);
      return out;
    }""")
    ok(not ov1, '320px 새 방 화면 가로 넘침 0', ov1)
    pg4.screenshot(path=SHOTS + '/320-gate-create.png')
    pg4.click('#gateTabEnter')
    pg4.wait_for_timeout(500)
    ov2 = pg4.evaluate("""() => {
      const out = [];
      for (const el of document.querySelectorAll('#gate, .g-card, .g-tabs, #gateEnterForm')) {
        if (el.scrollWidth > el.clientWidth + 1) out.push((el.id || el.className) + ' ' + el.scrollWidth + '/' + el.clientWidth);
      }
      if (document.documentElement.scrollWidth > 321) out.push('doc ' + document.documentElement.scrollWidth);
      return out;
    }""")
    ok(not ov2, '320px 기존 방 화면 가로 넘침 0', ov2)
    pg4.screenshot(path=SHOTS + '/320-gate-enter.png')
    ok(len(e4) == 0, 'E 화면 JS 오류 0건', '; '.join(e4[:3]))
    ctx4.close()

    br.close()

# 테스트 방 정리
wipe_room(ROOM)

print()
if fails:
    print('실패 %d건: %s' % (len(fails), ', '.join(fails)))
    raise SystemExit(1)
print('OK  v63 입장·온보딩 점검 통과')
