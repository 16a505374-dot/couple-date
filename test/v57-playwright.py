# -*- coding: utf-8 -*-
"""v57 배포 전 점검 (390×844 실브라우저).

  A. ✨ 톡 맞춤법 — 입력창 아래 자동 미리보기 칩 (유진님 요청 #14058)
     1) 입력창 안에 ✨ 버튼이 없고 입력칸이 넓은지
     2) 빈 입력창에서는 칩이 화면 높이를 전혀 차지하지 않는지
     3) 타이핑하면(140ms) 입력창 아래에 작은 칩이 저절로 뜨고, 입력창 글자는 그대로인지
     4) 칩을 톡 치면 입력창이 교정문으로 바뀌고 칩이 닫히며 키보드(포커스)가 유지되는지
     5) 계속 타이핑하면 칩이 새 문장으로 따라오는지 / 교정할 게 없으면 사라지는지
     6) 보낸 말풍선이 교정된 문장인지
     7) 보낸 톡 수정 시트의 ✨ 맞춤법 교정은 그대로인지
  B. ⚖️ 사랑의 판결 → 💬 톡방에 판결 결과 공유 (#14070)
     8) 리포트 아래 공유 버튼 → 톡방에 6줄 요약이 새 톡으로 올라가고 리포트가 닫히는지
  C. 콘솔 에러 0건
테스트 방(v57checkXXXX)은 끝나면 지운다.
"""
import functools
import json
import os
import random
import sys
import threading
import urllib.request
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

os.environ['LD_LIBRARY_PATH'] = ('/workspace/.local/chromelibs-root/usr/lib/x86_64-linux-gnu:'
                                 '/workspace/.local/chromelibs-root/lib/x86_64-linux-gnu')
from playwright.sync_api import sync_playwright

# 기본은 로컬, `CD_BASE=https://16a505374-dot.github.io/couple-date/index.html` 로 배포본도 같은 점검
BASE = os.environ.get('CD_BASE', 'http://localhost:8927/index.html')
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = '/workspace/tmp/v57shots'
os.makedirs(SHOTS, exist_ok=True)

ROOM = 'v57check%d' % random.randint(1000, 9999)
PIN = '1234'
SB = 'https://njydvqnzdfuecffandoj.supabase.co'
KEY = ('eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Im5qeWR2cW56ZGZ1ZWNmZmFuZG9q'
       'Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTcyMjU5MzksImV4cCI6MjExMjgwMTkzOX0.'
       'FPFg3Aa5L7PxBHAjquo_qsVbaenABv91PKgBZBHADwE')
TABLES = ['couple_messages', 'couple_map', 'couple_comments', 'couple_diaries', 'couple_plans',
          'couple_bucket', 'couple_feed', 'couple_push_subs', 'couple_rooms']
fails = []


class _Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


_srv = ThreadingHTTPServer(('127.0.0.1', 8927), functools.partial(_Quiet, directory=_ROOT))
_srv.daemon_threads = True
threading.Thread(target=_srv.serve_forever, daemon=True).start()


def ok(cond, label, extra=''):
    if cond:
        print('  ✅', label)
    else:
        fails.append(label + ((' — ' + str(extra)) if extra != '' else ''))
        print('  ❌', label, extra)


def wipe_room(code):
    for tbl in TABLES:
        try:
            req = urllib.request.Request(SB + '/rest/v1/' + tbl + '?room_code=eq.' + code, method='DELETE',
                                         headers={'apikey': KEY, 'Authorization': 'Bearer ' + KEY})
            urllib.request.urlopen(req, timeout=20).read()
        except Exception:
            pass


wipe_room(ROOM)
errors = []
print('v57 — 390×844 실브라우저 점검')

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

    pg.click('#btnCreate')
    pg.wait_for_selector('#sheet.on')
    f = pg.locator('#sheetBody .f input')
    f.nth(0).fill(ROOM)
    f.nth(1).fill(PIN)
    f.nth(2).fill('유진')
    f.nth(3).fill('은지')
    pg.click('#sheetBody .acts .ok')
    try:
        pg.wait_for_selector('#views:not([hidden])', timeout=25000)
    except Exception as e:
        print('ROOM CREATE FAILED', ROOM, 'toast=', pg.inner_text('#toast') if pg.locator('#toast').count() else '-')
        print('errors so far', errors)
        print('sheet hidden?', pg.locator('#sheet.on').count())
        raise
    pg.wait_for_timeout(1200)
    pg.click('.nav button[data-tab="chat"]')
    pg.wait_for_timeout(600)

    # ── 1. 입력창 안에 버튼이 없다 ─────────────────────────────────
    print('\n[1] 입력창 (✨ 버튼 없음 · 넓은 칸)')
    g = pg.evaluate("""() => {
      const inp = document.getElementById('chatInput').getBoundingClientRect();
      const row = document.querySelector('#v-chat .chat-input').getBoundingClientRect();
      const send = document.getElementById('chatSend').getBoundingClientRect();
      const btns = document.querySelectorAll('#v-chat .chat-input button').length;
      return {btnOld: document.querySelectorAll('#spellBtn').length, btns,
              w: Math.round(inp.width), x: Math.round(inp.x),
              sendX: Math.round(send.x), rowW: Math.round(row.width),
              padRight: getComputedStyle(document.getElementById('chatInput')).paddingRight};
    }""")
    ok(g['btnOld'] == 0, '입력창 안 ✨ 버튼(#spellBtn)이 없다', g)
    ok(g['btns'] == 3, '입력줄 버튼은 😊 📷 ↑ 3개뿐', g['btns'])
    ok(g['w'] >= 220, '입력칸이 넓다 (%dpx)' % g['w'], g['w'])
    ok('46px' not in g['padRight'], '버튼 자리용 오른쪽 여백이 사라졌다 (%s)' % g['padRight'], g['padRight'])

    # ── 2. 빈 입력창 — 칩이 자리를 차지하지 않는다 ────────────────
    print('\n[2] 빈 입력창')
    st = pg.evaluate('() => window.__spellState()')
    chip = pg.evaluate("""() => { const c = document.getElementById('spellChip');
      const cs = getComputedStyle(c); const r = c.getBoundingClientRect();
      return {hidden: c.hidden, display: cs.display, h: r.height, w: r.width,
              bodyClass: document.body.classList.contains('spell-on')}; }""")
    ok(not st['chip'], '칩이 떠 있지 않다', st)
    ok(chip['hidden'] and chip['display'] == 'none' and chip['h'] == 0,
       'display:none 이라 높이를 0px 도 차지하지 않는다', chip)
    ok(not chip['bodyClass'], 'spell-on 클래스도 없다', chip)
    pg.screenshot(path=SHOTS + '/v57-1-empty.png')

    # ── 3. 타이핑 → 입력창 아래 자동 칩 ───────────────────────────
    print('\n[3] 타이핑 → 입력창 아래 자동 칩')
    SRC = '어케하시나 내일 몇시에 볼꺼야'
    WANT = '어떻게 하시나 내일 몇 시에 볼 거야'
    pg.click('#chatInput')
    pg.type('#chatInput', SRC, delay=12)
    pg.wait_for_timeout(120)
    early = pg.evaluate('() => window.__spellState()')
    pg.wait_for_timeout(350)                      # 140ms 디바운스가 끝난 뒤
    st = pg.evaluate('() => window.__spellState()')
    geo = pg.evaluate("""() => {
      const chip = document.getElementById('spellChip').getBoundingClientRect();
      const inp = document.getElementById('chatInput').getBoundingClientRect();
      const nav = document.querySelector('#app > .nav');
      const navR = nav ? nav.getBoundingClientRect() : {top: 844};
      const vh = window.innerHeight;
      return {chipTop: Math.round(chip.top), chipBottom: Math.round(chip.bottom),
              chipH: Math.round(chip.height), chipW: Math.round(chip.width),
              inpBottom: Math.round(inp.bottom), vh, navTop: Math.round(navR.top),
              rowBottom: Math.round(document.querySelector('#v-chat .chat-input').getBoundingClientRect().bottom)};
    }""")
    ok(st['chip'], '칩이 저절로 떴다 (클릭 없이)', st)
    ok(st['out'] == WANT, '교정문 = %r' % WANT, st['out'])
    ok(st['input'] == SRC, '입력창 글자는 아직 원래 문장', st['input'])
    ok(geo['chipTop'] >= geo['rowBottom'] - 1, '칩이 입력줄 바로 아래에 있다', geo)
    ok(geo['chipBottom'] <= geo['vh'] + 1, '칩이 화면(키보드 위) 안에 들어온다', geo)
    ok(geo['chipH'] <= 34, '칩이 아주 작다 (높이 %dpx)' % geo['chipH'], geo)
    ok('적용' in st['chipText'], '칩에 [적용] 이 보인다: %s' % st['chipText'], st['chipText'])
    marks = pg.eval_on_selector_all('#spellChipTx mark', 'els => els.map(e => e.textContent)')
    joined = ''.join(marks)
    # 글자 단위 diff 라 '어케→어떻게' 는 '떻게' 만 굵게 잡힌다 — 바뀐 자리가 굵게 표시되면 통과
    ok(len(marks) >= 3 and '떻게' in joined and ' ' in joined, '바뀐 곳이 굵게 표시된다: %s' % marks, marks)
    print('     (디바운스 120ms 시점 칩 상태: %s)' % ('떠 있음' if early['chip'] else '아직 없음'))
    pg.screenshot(path=SHOTS + '/v57-2-chip.png')

    # ── 4. 칩을 톡 치면 바로 적용 ─────────────────────────────────
    print('\n[4] 칩 탭 → 바로 적용')
    pg.click('#spellChip')
    pg.wait_for_timeout(300)
    st = pg.evaluate('() => window.__spellState()')
    ok(st['input'] == WANT, '입력창이 교정문으로 바뀌었다', st['input'])
    ok(not st['chip'], '칩이 닫혔다', st)
    ok(pg.evaluate("() => document.activeElement && document.activeElement.id === 'chatInput'"),
       '입력창 포커스가 살아 있다 (키보드 안 내려감)')
    pg.wait_for_timeout(350)
    st = pg.evaluate('() => window.__spellState()')
    ok(not st['chip'], '적용 직후 같은 문장으로 칩이 다시 뜨지 않는다', st)
    pg.screenshot(path=SHOTS + '/v57-3-applied.png')

    # ── 5. 계속 타이핑 / 교정할 게 없을 때 ────────────────────────
    print('\n[5] 이어서 타이핑 · 교정할 게 없을 때')
    pg.type('#chatInput', ' ㅠㅠ', delay=10)       # '볼 거야 ㅠㅠ' — 더 고칠 게 없다
    pg.wait_for_timeout(300)
    st2 = pg.evaluate('() => window.__spellState()')
    ok(not st2['chip'], '교정할 게 없어지면 칩이 사라진다', st2)
    pg.type('#chatInput', ' 몇일', delay=10)       # 다시 틀리면 또 떠야 한다
    pg.wait_for_timeout(300)
    st3 = pg.evaluate('() => window.__spellState()')
    ok(st3['chip'] and '며칠' in (st3['out'] or ''), '새로 틀리면 칩이 다시 따라온다: %r' % st3['out'], st3)
    pg.click('#spellChip')
    pg.wait_for_timeout(250)
    ok(pg.input_value('#chatInput') == WANT + ' ㅠㅠ 며칠', '연속 적용도 그대로',
       pg.input_value('#chatInput'))

    # ── 6. 전송 ───────────────────────────────────────────────────
    print('\n[6] 전송한 말풍선')
    FINAL = WANT + ' ㅠㅠ 며칠'
    pg.click('#chatSend')
    pg.wait_for_timeout(1800)
    bubbles = pg.eval_on_selector_all('.msg.me .bubble', 'els => els.map(e => e.innerText.trim())')
    ok(any(FINAL in (t or '') for t in bubbles), '교정된 문장으로 보내졌다: %r' % bubbles[-1:], bubbles[-3:])
    st = pg.evaluate('() => window.__spellState()')
    ok(st['input'] == '' and not st['chip'], '전송 뒤 입력창·칩이 비었다', st)

    # ── 7. 수정 시트의 ✨ 는 그대로 ────────────────────────────────
    print('\n[7] 보낸 톡 수정 시트의 ✨ 맞춤법 교정 (유지)')
    MIS = '이거 진짜 맛잇어 어디서 사써'
    MIS_FIX = '이거 진짜 맛있어 어디서 사써'
    pg.fill('#chatInput', MIS)
    pg.click('#chatSend')
    pg.wait_for_timeout(1800)
    pg.locator('.msg.me .bubble').last.click()
    pg.wait_for_timeout(500)
    pg.click('.react-bar .rb-more')
    pg.wait_for_selector('#sheet.on', timeout=5000)
    pg.wait_for_timeout(400)
    ok(pg.locator('#sheetBody .sp-edit-btn').count() == 1, '수정 시트에 ✨ 맞춤법 교정 버튼이 있다', '')
    pg.click('#sheetBody .sp-edit-btn')
    pg.wait_for_timeout(300)
    val = pg.input_value('#sheetBody input')
    ok(val == MIS_FIX, '시트 입력칸이 교정문으로: %r' % val, val)
    ok('다듬었어요' in pg.inner_text('#sheetBody .sp-note'), '몇 곳을 다듬었는지 알려 준다',
       pg.inner_text('#sheetBody .sp-note'))
    pg.click('#sheetBody .sp-undo')
    pg.wait_for_timeout(200)
    ok(pg.input_value('#sheetBody input') == MIS, '[되돌리기] 로 원래 문장',
       pg.input_value('#sheetBody input'))
    pg.click('#sheetBody .acts .btn-primary')
    pg.wait_for_timeout(1500)

    # ── 8. 사랑의 판결 → 톡방에 공유 ───────────────────────────────
    print('\n[8] ⚖️ 사랑의 판결 → 💬 톡방에 판결 결과 공유')
    for t in ['오늘 뭐 해써', '나 보고싶엇어 ㅠㅠ', '고마워 히히']:
        pg.fill('#chatInput', t)
        pg.click('#chatSend')
        pg.wait_for_timeout(1000)
    before = len(pg.eval_on_selector_all('.msg.me .bubble', 'els => els.map(e => e.innerText)'))
    pg.click('#chatAnalyze')
    pg.wait_for_selector('#sheet.on', timeout=6000)
    pg.wait_for_timeout(600)
    ok(pg.locator('.tr-share-btn').count() == 1, '리포트 아래에 공유 버튼이 있다',
       pg.inner_text('#sheetBody')[:120])
    ok('톡방에 판결 결과 공유하기' in pg.inner_text('.tr-share-btn'), '버튼 이름 확인',
       pg.inner_text('.tr-share-btn'))
    pg.evaluate("() => { const b = document.querySelector('.tr-share-btn'); b.scrollIntoView({block:'center'}); }")
    pg.wait_for_timeout(300)
    pg.screenshot(path=SHOTS + '/v57-4-report.png')
    pg.click('.tr-share-btn')
    pg.wait_for_timeout(2500)
    pg.wait_for_timeout(200)
    ok(pg.locator('#sheet.on').count() == 0, '공유하면 리포트(시트)가 닫힌다',
       pg.locator('#sheet.on').count())
    after_msgs = pg.eval_on_selector_all('.msg.me .bubble', 'els => els.map(e => e.innerText.trim())')
    ok(len(after_msgs) >= before + 1, '톡방에 새 톡이 하나 올라갔다 (%d → %d)' % (before, len(after_msgs)),
       len(after_msgs))
    shared = after_msgs[-1] if after_msgs else ''
    lines = [x for x in shared.split('\n') if x.strip()]
    ok(shared.startswith('⚖️ 사랑의 판결'), '판결 요약 톡이다: %r' % shared[:40], shared[:80])
    ok(len(lines) == 6, '여섯 줄로 정리돼 있다 (%d줄)' % len(lines), lines)
    ok(any('사랑 온도' in x for x in lines), '사랑 온도 줄', lines)
    ok(any('다정왕' in x for x in lines), '누가 더 다정했는지(다정왕) 줄', lines)
    ok(any('과실' in x for x in lines), '과실 비율 줄', lines)
    ok(any('지분' in x for x in lines), '대화 지분 줄', lines)
    ok(any('처방전' in x for x in lines), '핵심 한 줄 판결(처방전) 줄', lines)
    ok(pg.evaluate("() => document.querySelector('.view.on') && document.querySelector('.view.on').id === 'v-chat'"),
       '공유 뒤 톡방 화면에 있다', '')
    pg.screenshot(path=SHOTS + '/v57-5-shared.png')

    # ── 9. 다른 탭 회귀 ───────────────────────────────────────────
    print('\n[9] 탭 이동 회귀')
    pg.click('.nav button[data-tab="map"]')
    pg.wait_for_timeout(600)
    pg.click('.nav button[data-tab="chat"]')
    pg.wait_for_timeout(600)
    ok(pg.locator('#chatInput').is_visible() and pg.locator('#spellBtn').count() == 0,
       '톡 탭으로 돌아와도 입력창은 그대로 (✨ 버튼 없음)', '')
    pg.fill('#chatInput', '')
    pg.wait_for_timeout(300)
    ok(not pg.evaluate('() => window.__spellState()')['chip'], '입력창을 비우면 칩이 사라진다', '')
    b.close()

wipe_room(ROOM)

print('\n콘솔 에러:', errors if errors else '0건')
if errors:
    fails.append('콘솔 에러 %d건' % len(errors))
print('\n결과: %s (%d건 실패)' % ('통과' if not fails else '실패', len(fails)))
for x in fails:
    print('  -', x)
sys.exit(1 if fails else 0)
