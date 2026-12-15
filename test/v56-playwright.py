# -*- coding: utf-8 -*-
"""v56 배포 전 점검 (390×844 실브라우저) — ✨ 톡 맞춤법 교정.

[v57 부터는 쓰지 않는다] v57 에서 입력창 안 ✨ 버튼과 미리보기 바가 사라지고
입력창 아래 자동 칩으로 바뀌었으니, 지금 화면 검증은 test/v57-playwright.py 로 한다.

로컬 http://localhost:8924 (couple-date-web) 을 열어
  1) 입력창 안 ✨ 버튼이 보이고 입력칸을 가리지 않는지
  2) 문장을 넣고 ✨ → 미리보기 바(원래 → 교정, N곳)가 뜨고 입력창은 그대로인지
  3) [적용] → 입력창이 교정문으로 바뀌고 바가 닫히는지
  4) 전송한 말풍선이 교정된 문장인지
  5) 내 말풍선 → ⋯ → 수정 시트의 ✨ 맞춤법 교정 → 교정 + [되돌리기] → 수정 저장이 반영되는지
  6) 맞춤법이 맞는 문장은 바를 띄우지 않고 토스트만 나오는지
  7) 콘솔 에러 0건
을 확인한다. 테스트 방(v56check)은 끝나면 지운다.
"""
import json
import os
import sys
import urllib.request

os.environ['LD_LIBRARY_PATH'] = ('/workspace/.local/chromelibs-root/usr/lib/x86_64-linux-gnu:'
                                 '/workspace/.local/chromelibs-root/lib/x86_64-linux-gnu')
from playwright.sync_api import sync_playwright

BASE = 'http://localhost:8924/index.html'

import functools
import threading
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class _Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


_handler = functools.partial(_Quiet, directory=_ROOT)
_srv = ThreadingHTTPServer(('127.0.0.1', 8924), _handler)
_srv.daemon_threads = True
threading.Thread(target=_srv.serve_forever, daemon=True).start()

ROOM = 'v56check'
PIN = '1234'
SB = 'https://njydvqnzdfuecffandoj.supabase.co'
KEY = ('eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Im5qeWR2cW56ZGZ1ZWNmZmFuZG9q'
       'Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTcyMjU5MzksImV4cCI6MjExMjgwMTkzOX0.'
       'FPFg3Aa5L7PxBHAjquo_qsVbaenABv91PKgBZBHADwE')
SHOTS = '/workspace/tmp/v56shots'
os.makedirs(SHOTS, exist_ok=True)

fails = []


def ok(cond, label, extra=''):
    if cond:
        print('  ✅', label)
    else:
        fails.append(label + ((' — ' + str(extra)) if extra != '' else ''))
        print('  ❌', label, extra)


def rest(method, path, body=None):
    hdr = {'apikey': KEY, 'Authorization': 'Bearer ' + KEY, 'Content-Type': 'application/json',
           'Prefer': 'return=representation'}
    req = urllib.request.Request(SB + '/rest/v1/' + path, method=method,
                                 data=(json.dumps(body).encode() if body is not None else None), headers=hdr)
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read().decode()
        return r.status, (json.loads(raw) if raw else None)


TABLES = ['couple_messages', 'couple_map', 'couple_comments', 'couple_diaries', 'couple_plans',
          'couple_bucket', 'couple_feed', 'couple_push_subs', 'couple_rooms']


def wipe_room(code):
    for tbl in TABLES:
        try:
            rest('DELETE', tbl + '?room_code=eq.' + code)
        except Exception:
            pass


wipe_room(ROOM)
errors = []
print('v56 ✨ 맞춤법 — 390×844 실브라우저 점검')

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                        is_mobile=True, has_touch=True, service_workers='block',
                        user_agent=('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
                                    '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'))
    pg = ctx.new_page()
    pg.on('console', lambda m: errors.append('console: ' + m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    pg.goto(BASE)
    pg.wait_for_selector('#gate:not([hidden])', timeout=20000)

    # ── 테스트 방 ──────────────────────────────────────────────────
    pg.click('#btnCreate')
    pg.wait_for_selector('#sheet.on')
    f = pg.locator('#sheetBody .f input')
    f.nth(0).fill(ROOM)
    f.nth(1).fill(PIN)
    f.nth(2).fill('유진')
    f.nth(3).fill('은지')
    pg.click('#sheetBody .acts .ok')
    pg.wait_for_selector('#views:not([hidden])', timeout=25000)
    pg.wait_for_timeout(1200)

    # ── 1. 버튼 자리 ───────────────────────────────────────────────
    print('\n[1] 입력창 안 ✨ 버튼')
    pg.click('.nav button[data-tab="chat"]')
    pg.wait_for_timeout(500)
    geo = pg.evaluate("""() => {
      const row = document.querySelector('#v-chat .chat-input').getBoundingClientRect();
      const btn = document.getElementById('spellBtn').getBoundingClientRect();
      const inp = document.getElementById('chatInput').getBoundingClientRect();
      const send = document.getElementById('chatSend').getBoundingClientRect();
      const cs = getComputedStyle(document.getElementById('spellBtn'));
      return {row: {w: row.width, h: row.height}, btn: {x: btn.x, y: btn.y, w: btn.width, h: btn.height},
              inp: {x: inp.x, w: inp.width, h: inp.height},
              send: {x: send.x, w: send.width},
              visible: cs.display !== 'none' && cs.visibility !== 'hidden' && btn.width > 0,
              label: document.getElementById('spellBtn').getAttribute('aria-label'),
              insideInputRow: btn.y >= row.y - 1 && btn.y + btn.height <= row.y + row.height + 1};
    }""")
    ok(geo['visible'], '✨ 버튼이 보인다', geo)
    ok(geo['label'] == '맞춤법 교정', 'aria-label = 맞춤법 교정', geo['label'])
    ok(geo['insideInputRow'], '입력줄 안에 있다', geo)
    ok(geo['inp']['w'] >= 150, '입력칸 폭이 충분하다 (%.0fpx)' % geo['inp']['w'], geo['inp']['w'])
    ok(geo['btn']['x'] + geo['btn']['w'] <= geo['send']['x'], '전송 버튼을 가리지 않는다', geo)

    # ── 2. ✨ 미리보기 ────────────────────────────────────────────
    print('\n[2] 입력창 ✨ → 미리보기 (입력창은 그대로)')
    SRC = '안되요 ㅠㅠ 내일 몇시에 볼꺼야'
    WANT = '안 돼요 ㅠㅠ 내일 몇 시에 볼 거야'
    pg.click('#chatInput')
    pg.type('#chatInput', SRC, delay=8)
    pg.click('#spellBtn')
    pg.wait_for_timeout(300)
    st = pg.evaluate('() => window.__spellState()')
    ok(st['bar'], '미리보기 바가 떴다', st)
    ok(st['out'] == WANT, '교정문 = %r' % WANT, st['out'])
    ok(st['input'] == SRC, '입력창은 아직 원래 문장', st['input'])
    ok(st['count'] >= 3, '바뀐 곳 %d곳' % st['count'], st['count'])
    ok(st['rules'] >= 60, '규칙 %d개 로드' % st['rules'], st['rules'])
    bar_txt = pg.inner_text('#spellBar')
    ok('맞춤법' in bar_txt and '적용' in bar_txt, '바에 ✨ 맞춤법 · [적용] 이 보인다', bar_txt.replace('\n', ' | '))
    marks = pg.eval_on_selector_all('#spellNew mark', 'els => els.map(e => e.textContent)')
    ok(len(marks) >= 3 and any('돼' in m for m in marks), '바뀐 곳이 굵게 표시된다: %s' % marks, marks)
    pg.screenshot(path=SHOTS + '/v56-spell-bar.png')

    # ── 3. 적용 ───────────────────────────────────────────────────
    print('\n[3] [적용] → 입력창이 교정문으로')
    pg.click('#spellApply')
    pg.wait_for_timeout(250)
    st = pg.evaluate('() => window.__spellState()')
    ok(st['input'] == WANT, '입력창 = 교정문', st['input'])
    ok(not st['bar'], '미리보기 바가 닫혔다', st)

    # ── 4. 전송 ───────────────────────────────────────────────────
    print('\n[4] 전송한 말풍선')
    pg.click('#chatSend')
    pg.wait_for_timeout(1800)
    bubbles = pg.eval_on_selector_all('.msg.me .bubble', 'els => els.map(e => e.innerText.trim())')
    ok(any(WANT in (t or '') for t in bubbles), '교정된 문장으로 보내졌다: %s' % bubbles[-1:], bubbles[-3:])
    st = pg.evaluate('() => window.__spellState()')
    ok(st['input'] == '' and not st['bar'], '전송 뒤 입력창·바가 비었다', st)

    # ── 5. 수정 시트의 ✨ ─────────────────────────────────────────
    print('\n[5] 내 말풍선 수정 창의 ✨ 맞춤법 교정')
    MIS = '이거 진짜 맛잇어 어디서 사써'
    MIS_FIX = '이거 진짜 맛있어 어디서 사써'
    pg.click('#chatInput')
    pg.type('#chatInput', MIS, delay=8)
    pg.click('#chatSend')
    pg.wait_for_timeout(1800)
    pg.locator('.msg.me .bubble').last.click()
    pg.wait_for_timeout(500)
    pg.click('.react-bar .rb-more')
    pg.wait_for_selector('#sheet.on', timeout=5000)
    pg.wait_for_timeout(400)
    ok(pg.locator('#sheetBody .sp-edit-btn').count() == 1, '수정 시트에 ✨ 맞춤법 교정 버튼', '')
    pg.screenshot(path=SHOTS + '/v56-edit-sheet.png')
    pg.click('#sheetBody .sp-edit-btn')
    pg.wait_for_timeout(300)
    val = pg.input_value('#sheetBody input')
    ok(val == MIS_FIX, '시트 입력칸이 교정문으로: %r' % val, val)
    note = pg.inner_text('#sheetBody .sp-note')
    ok('다듬었어요' in note, '몇 곳을 다듬었는지 알려 준다: %r' % note, note)
    pg.click('#sheetBody .sp-undo')
    pg.wait_for_timeout(200)
    ok(pg.input_value('#sheetBody input') == MIS, '[되돌리기] 로 원래 문장', pg.input_value('#sheetBody input'))
    pg.click('#sheetBody .sp-edit-btn')
    pg.wait_for_timeout(200)
    pg.click('#sheetBody .acts .btn-primary')
    pg.wait_for_timeout(1800)
    bubbles = pg.eval_on_selector_all('.msg.me .bubble', 'els => els.map(e => e.innerText.trim())')
    ok(any(MIS_FIX in (t or '') for t in bubbles), '수정 저장이 교정문으로 반영', bubbles[-2:])

    # ── 6. 맞는 문장은 그대로 ─────────────────────────────────────
    print('\n[6] 이미 맞는 문장')
    pg.click('#chatInput')
    pg.type('#chatInput', 'ㅋㅋㅋㅋ 오늘 너무 좋다', delay=8)
    pg.click('#spellBtn')
    pg.wait_for_timeout(300)
    st = pg.evaluate('() => window.__spellState()')
    ok(not st['bar'], '바를 띄우지 않는다', st)
    ok('맞아요' in pg.inner_text('#toast'), '토스트: %s' % pg.inner_text('#toast'), pg.inner_text('#toast'))
    ok(pg.input_value('#chatInput') == 'ㅋㅋㅋㅋ 오늘 너무 좋다', 'ㅋㅋ·문장 그대로', pg.input_value('#chatInput'))
    pg.fill('#chatInput', '')

    # ── 7. 빈 입력 ────────────────────────────────────────────────
    print('\n[7] 빈 입력창에서 ✨')
    pg.click('#spellBtn')
    pg.wait_for_timeout(250)
    st = pg.evaluate('() => window.__spellState()')
    ok(not st['bar'], '바 없음', st)
    ok('입력' in pg.inner_text('#toast'), '토스트: %s' % pg.inner_text('#toast'), '')

    # ── 8. 다른 탭 갔다 와도 그대로 ───────────────────────────────
    print('\n[8] 탭 이동 회귀')
    pg.evaluate("() => document.getElementById('chatInput').blur()")
    pg.wait_for_timeout(700)
    pg.click('.nav button[data-tab="map"]')
    pg.wait_for_timeout(600)
    pg.click('.nav button[data-tab="chat"]')
    pg.wait_for_timeout(500)
    ok(pg.locator('#spellBtn').is_visible(), '톡 탭으로 돌아와도 ✨ 버튼이 있다', '')
    pg.screenshot(path=SHOTS + '/v56-chat.png')
    b.close()

wipe_room(ROOM)

print('\n콘솔 에러:', errors if errors else '0건')
if errors:
    fails.append('콘솔 에러 %d건' % len(errors))
print('\n결과: %s (%d건 실패)' % ('통과' if not fails else '실패', len(fails)))
for x in fails:
    print('  -', x)
sys.exit(1 if fails else 0)
