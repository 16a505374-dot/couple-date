# -*- coding: utf-8 -*-
"""v58 배포 전 점검 (390×844 · 320×700 실브라우저).

  A. 🎄 시즌·기념일 D-day 칩
     1) 「우리」 카드 안에 가장 가까운 시즌 칩이 뜨고, 크리스마스가 D-10 으로 계산되는지
     2) 칩을 톡 치면 시즌 시트 — 가까운 순서(크리스마스 → 새해 → 200일 …)와 날짜·요일
     3) 다이어리 탭 상단 칩도 같은 값을 보여 주고, 눌러도 같은 시트가 열리는지
     4) 헤더는 그대로 1줄(높이·가로 넘침 없음) — 칩은 헤더가 아니라 카드 안에 있어야 한다
  B. ❄️ 겨울 눈 내리기
     5) 12월에는 처음부터 조용히 켜져 있고(캔버스 1장·눈송이 16~44개·pointer-events:none)
     6) 눈이 실제로 흐르는지(좌표가 바뀌는지)
     7) 눈이 터치를 가로채지 않는지 — 캔버스 위로 탭바를 눌러 탭이 바뀌는지
     8) 카드의 ❄️ 칩으로 끄면 캔버스가 숨고 선택이 기기에 남는지(새로고침해도 꺼짐)
     9) 설정 시트의 스위치로 다시 켜고, 새로고침해도 켜져 있는지
    10) 320px 폭에서도 헤더 1줄·칩 줄 넘침 없음
  C. 회귀 없음 — 톡 전송 · 팡! 게임 · 피드 · 주기 · 다이어리 약속 · 지도 한 화면/핀
  D. 콘솔 에러 0건
테스트 방(v58checkXXXX)은 끝나면 지운다. `CD_BASE=` 로 배포본도 같은 점검.
"""
import datetime
import functools
import os
import random
import sys
import threading
import urllib.request
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

os.environ['LD_LIBRARY_PATH'] = ('/workspace/.local/chromelibs-root/usr/lib/x86_64-linux-gnu:'
                                 '/workspace/.local/chromelibs-root/lib/x86_64-linux-gnu')
from playwright.sync_api import sync_playwright

BASE = os.environ.get('CD_BASE', 'http://localhost:8930/index.html')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = '/workspace/tmp/v58shots'
os.makedirs(SHOTS, exist_ok=True)

ROOM = 'v58check%d' % random.randint(1000, 9999)
PIN = '1234'
SB = 'https://njydvqnzdfuecffandoj.supabase.co'
KEY = ('eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Im5qeWR2cW56ZGZ1ZWNmZmFuZG9q'
       'Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTcyMjU5MzksImV4cCI6MjExMjgwMTkzOX0.'
       'FPFg3Aa5L7PxBHAjquo_qsVbaenABv91PKgBZBHADwE')
TABLES = ['couple_messages', 'couple_map', 'couple_comments', 'couple_diaries', 'couple_plans',
          'couple_bucket', 'couple_feed', 'couple_push_subs', 'couple_rooms']
fails = []
TODAY = datetime.date.today()


class _Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


if not BASE.startswith('http://localhost') or ':8930' in BASE:
    _srv = ThreadingHTTPServer(('127.0.0.1', 8930), functools.partial(_Quiet, directory=ROOT))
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


def xmas_days():
    d = datetime.date(TODAY.year, 12, 25)
    if d < TODAY:
        d = datetime.date(TODAY.year + 1, 12, 25)
    return (d - TODAY).days


def dow(datestr):
    y, m, d = [int(x) for x in datestr.split('-')]
    return '일월화수목금토'[datetime.date(y, m, d).weekday() + 1 if datetime.date(y, m, d).weekday() < 6 else 0]


wipe_room(ROOM)
errors = []
print('v58 — 390×844 실브라우저 점검 (오늘 %s)' % TODAY.isoformat())

with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                         is_mobile=True, has_touch=True, service_workers='block',
                         user_agent=('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
                                     '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'))
    pg = ctx.new_page()
    pg.on('console', lambda m: errors.append('console: ' + m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))

    start = (TODAY - datetime.timedelta(days=150)).isoformat()   # 151일째
    pg.goto(BASE)
    pg.wait_for_selector('#gate:not([hidden])', timeout=20000)
    pg.click('#btnCreate')
    pg.wait_for_selector('#sheet.on')
    f = pg.locator('#sheetBody .f input')
    f.nth(0).fill(ROOM)
    f.nth(1).fill(PIN)
    f.nth(2).fill('유진')
    f.nth(3).fill('은지')
    f.nth(4).fill(start)
    pg.click('#sheetBody .acts .ok')
    pg.wait_for_selector('#views:not([hidden])', timeout=25000)
    pg.wait_for_timeout(1600)

    # ── 1. 시즌 D-day 칩 ────────────────────────────────────────
    print('\n[1] 🎄 시즌·기념일 D-day 칩 (「우리」 카드)')
    st = pg.evaluate('() => window.__seasonState()')
    want = '🎄 크리스마스 D-%d' % xmas_days()
    ok(st['badge'], '시즌 칩이 카드 안에 있다', st)
    ok(st['text'] == want, '가장 가까운 시즌 = %r' % want, st['text'])
    where = pg.evaluate("""() => {
      const chip = document.getElementById('seasonChip');
      const card = document.querySelector('#ddayCard .dday-card');
      const hdr = document.querySelector('.hdr').getBoundingClientRect();
      const b = chip.getBoundingClientRect();
      return {inCard: card ? card.contains(chip) : false, inHdr: b.top < hdr.bottom,
              x: Math.round(b.x), right: Math.round(b.right), w: Math.round(b.width),
              cardRight: card ? Math.round(card.getBoundingClientRect().right) : 0,
              tag: chip.tagName, dday: document.querySelector('#ddayCard .big b').textContent};
    }""")
    ok(where['inCard'], '칩은 헤더가 아니라 「우리」 카드 안에 있다', where)
    ok(not where['inHdr'], '칩이 1줄 헤더를 밀어내지 않는다', where)
    ok(where['right'] <= where['cardRight'], '칩이 카드 오른쪽 안에 들어온다', where)
    ok(where['dday'] == '151일', '함께한 날 표시는 그대로 (%s)' % where['dday'], where)

    # ── 2. 시즌 시트 ───────────────────────────────────────────
    print('\n[2] 시즌 시트 — 가까운 순서')
    pg.click('#seasonChip')
    pg.wait_for_selector('#sheet.on')
    pg.wait_for_timeout(500)
    rows = pg.eval_on_selector_all('#sheetBody .season-list .bucket-item',
                                   'els => els.map(e => e.innerText.replace(/\\s+/g, " ").trim())')
    ok(len(rows) == 6, '가까운 6개를 보여 준다 (%d개)' % len(rows), rows)
    ok(rows and rows[0].startswith('🎄 크리스마스 · 12.25'), '첫 줄이 크리스마스 12.25', rows[:1])
    ok(rows and rows[0].endswith('D-%d' % xmas_days()), '크리스마스 남은 날 D-%d' % xmas_days(), rows[:1])
    ok(any('새해 첫날' in r for r in rows), '새해 첫날이 들어 있다', rows)
    ok(any('200일' in r for r in rows), '200일 기념일이 들어 있다', rows)
    ok(any('(금)' in r or '(토)' in r or '(일)' in r for r in rows), '날짜에 요일이 붙는다', rows)
    pg.screenshot(path=SHOTS + '/v58-1-season-sheet.png')
    pg.click('#sheetClose')
    pg.wait_for_timeout(400)

    # ── 3. 다이어리 칩 ─────────────────────────────────────────
    print('\n[3] 📅 다이어리 상단 칩')
    pg.click('.nav button[data-tab="diary"]')
    pg.wait_for_timeout(700)
    st = pg.evaluate('() => window.__seasonState()')
    dy = st['diary']
    ok(dy and st['text'] in dy, '다이어리 칩이 같은 시즌을 보여 준다: %r' % dy, dy)
    ok('12.25' in dy, '다이어리 칩에 날짜(12.25)가 있다', dy)
    geo = pg.evaluate("""() => { const c = document.querySelector('#dySeason .dy-season-chip');
      const v = document.getElementById('v-diary'); const b = c.getBoundingClientRect();
      return {w: Math.round(b.width), vw: Math.round(v.clientWidth),
              scrollW: v.scrollWidth, clientW: v.clientWidth};
    }""")
    ok(geo['w'] <= geo['vw'] and geo['scrollW'] <= geo['clientW'] + 1,
       '다이어리 칩이 화면 폭을 넘지 않는다', geo)
    pg.click('#dySeason .dy-season-chip')
    pg.wait_for_selector('#sheet.on', timeout=5000)
    pg.wait_for_timeout(400)
    ok('다가오는 시즌' in pg.inner_text('#sheetBody h3'), '다이어리 칩을 눌러도 같은 시트가 열린다', '')
    pg.click('#sheetClose')
    pg.wait_for_timeout(300)

    # ── 4. 헤더 1줄 ────────────────────────────────────────────
    print('\n[4] 헤더 1줄 유지')
    hdr = pg.evaluate("""() => { const h = document.querySelector('.hdr');
      const t = document.querySelector('.h-title'); const r = h.getBoundingClientRect();
      return {h: Math.round(r.height), sw: h.scrollWidth, cw: h.clientWidth,
              titleH: Math.round(t.getBoundingClientRect().height),
              kids: [...h.querySelectorAll('.h-title, .h-right > *')].map(e => e.id || e.className)}; }""")
    ok(hdr['sw'] <= hdr['cw'] + 1, '헤더가 가로로 넘치지 않는다 (%d/%d)' % (hdr['sw'], hdr['cw']), hdr)
    ok(hdr['h'] <= 60, '헤더 높이가 1줄 그대로 (%dpx)' % hdr['h'], hdr)
    ok('hSnow' not in ' '.join(hdr['kids']) and 'seasonChip' not in ' '.join(hdr['kids']),
       '헤더에 새 버튼이 늘지 않았다', hdr['kids'])
    ok(hdr['titleH'] <= 30, '제목이 한 줄', hdr['titleH'])

    # ── 5~6. 눈 기본 켜짐 · 흐름 ───────────────────────────────
    print('\n[5] ❄️ 눈 — 12월엔 처음부터 은은하게')
    pg.click('.nav button[data-tab="home"]')
    pg.wait_for_timeout(700)
    s1 = pg.evaluate('() => window.__snowState()')
    wantOn = TODAY.month in (12, 1, 2)
    ok(s1['on'] is wantOn, '12·1·2월 기본값과 같다 (on=%s)' % s1['on'], s1)
    ok(s1['canvas'] and not s1['hidden'], '캔버스가 한 장 떠 있다', s1)
    ok(16 <= s1['count'] <= 44, '눈송이 수가 은은한 범위(16~44): %d개' % s1['count'], s1)
    ok(s1['pointerEvents'] == 'none', 'pointer-events:none (터치 방해 없음)', s1['pointerEvents'])
    ok(s1['zIndex'] == '63', 'z-index 63 — 내용 위·시트 아래', s1['zIndex'])
    ok(s1['w'] == 390 and s1['h'] == 844, '캔버스가 화면(390×844)을 덮는다', (s1['w'], s1['h']))
    ok(s1['raf'] != 0, '애니메이션 프레임이 돌고 있다', s1['raf'])
    y0 = s1['y0']
    pg.wait_for_timeout(700)
    s2 = pg.evaluate('() => window.__snowState()')
    ok(s2['y0'] != y0, '눈송이가 실제로 흐른다 (y %s → %s)' % (y0, s2['y0']))
    pg.screenshot(path=SHOTS + '/v58-2-home-snow.png')

    print('\n[6] 눈이 터치를 가로채지 않는다')
    pg.click('.nav button[data-tab="map"]')
    pg.wait_for_timeout(800)
    ok(pg.evaluate("() => document.querySelector('.view.on').id") == 'v-map',
       '캔버스가 덮인 상태에서도 탭바가 눌린다 (지도 탭)', '')
    fit = pg.evaluate("""() => { const v = document.getElementById('v-map');
      return {sh: v.scrollHeight, ch: v.clientHeight, on: v.classList.contains('on')}; }""")
    ok(fit['sh'] <= fit['ch'] + 2, '지도는 여전히 스크롤 없이 한 화면 (%d/%d)' % (fit['sh'], fit['ch']), fit)
    pins_before = pg.eval_on_selector_all('#koreaSvg .city.visited', 'e => e.length')
    hit = pg.eval_on_selector('#koreaSvg .city .hit',
                              'e => { const b = e.getBoundingClientRect(); return {x: b.x + b.width / 2, y: b.y + b.height / 2}; }')
    pg.mouse.click(hit['x'], hit['y'])
    pg.wait_for_timeout(1400)
    pins_after = pg.eval_on_selector_all('#koreaSvg .city.visited', 'e => e.length')
    ok(pins_after == pins_before + 1, '캔버스가 덮여 있어도 지도 도시가 눌린다 (%d → %d 자석)' % (pins_before, pins_after),
       (pins_before, pins_after))
    pg.mouse.click(hit['x'], hit['y'])
    pg.wait_for_timeout(900)
    ok(pg.locator('#sheet.on').count() == 1, '꽂힌 도시를 다시 누르면 상세 시트가 열린다', '')
    pg.click('#sheetClose')
    pg.wait_for_timeout(400)

    # ── 8. 눈 끄기 ─────────────────────────────────────────────
    print('\n[7] 카드 ❄️ 칩으로 끄기 · 기기에 남기기')
    pg.click('.nav button[data-tab="home"]')
    pg.wait_for_timeout(600)
    pg.click('#snowChip')
    pg.wait_for_timeout(500)
    s = pg.evaluate('() => window.__snowState()')
    ok(not s['on'], '눈이 꺼졌다', s)
    ok(s['hidden'] and s['raf'] == 0, '캔버스가 숨고 프레임도 멈췄다', s)
    ok(s['pref'] == '0', '끈 선택이 기기에 남았다 (cd_snow_v58=0)', s['pref'])
    ok(not s['chipOn'], '카드의 ❄️ 칩이 꺼진 모양', s['chipOn'])
    pg.screenshot(path=SHOTS + '/v58-3-home-nosnow.png')
    pg.reload()
    pg.wait_for_selector('#views:not([hidden])', timeout=25000)
    pg.wait_for_timeout(1200)
    s = pg.evaluate('() => window.__snowState()')
    ok(not s['on'] and s['hidden'], '새로고침해도 꺼진 채로 남는다', s)

    # ── 9. 설정 스위치로 다시 켜기 ─────────────────────────────
    print('\n[8] 설정 시트 스위치로 다시 켜기')
    pg.click('#hSettings')
    pg.wait_for_selector('#sheet.on')
    pg.wait_for_timeout(500)
    sw = pg.evaluate("""() => { const b = document.querySelector('#sheetBody .snow-sw');
      b.scrollIntoView({block: 'center'});
      const lb = document.querySelector('#sheetBody .snow-state');
      return {on: b.classList.contains('on'), pressed: b.getAttribute('aria-pressed'),
              lb: lb ? lb.textContent : '', w: Math.round(b.getBoundingClientRect().width)}; }""")
    ok(sw['on'] is False and sw['pressed'] == 'false' and sw['lb'] == '꺼짐', '스위치가 꺼진 상태로 보인다', sw)
    pg.wait_for_timeout(300)
    pg.screenshot(path=SHOTS + '/v58-4-settings-off.png')
    pg.click('#sheetBody .snow-sw')
    pg.wait_for_timeout(600)
    sw2 = pg.evaluate("""() => { const b = document.querySelector('#sheetBody .snow-sw');
      const lb = document.querySelector('#sheetBody .snow-state');
      return {on: b.classList.contains('on'), pressed: b.getAttribute('aria-pressed'), lb: lb.textContent}; }""")
    ok(sw2['on'] and sw2['pressed'] == 'true' and sw2['lb'] == '켜짐', '스위치를 켜면 켜짐으로 바뀐다', sw2)
    s = pg.evaluate('() => window.__snowState()')
    ok(s['on'] and not s['hidden'] and s['pref'] == '1', '눈이 다시 내리고 선택도 저장됐다', s)
    pg.click('#sheetClose')
    pg.wait_for_timeout(400)
    pg.reload()
    pg.wait_for_selector('#views:not([hidden])', timeout=25000)
    pg.wait_for_timeout(1200)
    s = pg.evaluate('() => window.__snowState()')
    ok(s['on'] and not s['hidden'], '새로고침해도 켜져 있다', s)

    # ── 10. 320px ─────────────────────────────────────────────
    print('\n[9] 320px 폭')
    pg.set_viewport_size({'width': 320, 'height': 700})
    pg.wait_for_timeout(900)
    g320 = pg.evaluate("""() => { const h = document.querySelector('.hdr');
      const card = document.querySelector('#ddayCard .dday-card');
      const chips = [...document.querySelectorAll('#ddayCard .bday-chip')].map(e => {
        const b = e.getBoundingClientRect(); return {t: e.textContent.trim(), right: Math.round(b.right)}; });
      return {sw: h.scrollWidth, cw: h.clientWidth, hdrH: Math.round(h.getBoundingClientRect().height),
              cardRight: Math.round(card.getBoundingClientRect().right), chips,
              docW: document.documentElement.scrollWidth, vw: window.innerWidth}; }""")
    ok(g320['sw'] <= g320['cw'] + 1, '320px에서도 헤더가 넘치지 않는다', g320)
    ok(g320['hdrH'] <= 58, '320px 헤더 높이 그대로 (%dpx)' % g320['hdrH'], g320)
    ok(all(c['right'] <= g320['cardRight'] for c in g320['chips']), '320px에서도 칩이 카드 안에 있다', g320['chips'])
    ok(g320['docW'] <= g320['vw'] + 1, '문서 가로 스크롤 없음', g320)
    pg.screenshot(path=SHOTS + '/v58-5-320.png')
    pg.set_viewport_size({'width': 390, 'height': 844})
    pg.wait_for_timeout(700)

    # ── 11. 회귀 ──────────────────────────────────────────────
    print('\n[10] 회귀 — 톡 · 팡! · 피드 · 주기 · 약속 · 지도')
    pg.click('.nav button[data-tab="chat"]')
    pg.wait_for_timeout(700)
    pg.fill('#chatInput', '오늘 눈 온다더라 눈사람 만들자')
    pg.click('#chatSend')
    pg.wait_for_timeout(1800)
    bubbles = pg.eval_on_selector_all('.msg.me .bubble', 'els => els.map(e => e.innerText.trim())')
    ok(any('눈사람' in t for t in bubbles), '톡이 그대로 보내진다', bubbles[-2:])
    ok(pg.evaluate('() => window.__snowState().on'), '톡 화면에서도 눈은 그대로', '')

    pg.click('.nav button[data-tab="feed"]')
    pg.wait_for_timeout(700)
    ok(pg.locator('#feedList').count() == 1 and pg.evaluate("() => document.querySelector('.view.on').id") == 'v-feed',
       '피드 탭이 열린다', '')

    pg.click('.nav button[data-tab="cycle"]')
    pg.wait_for_timeout(700)
    ok(pg.eval_on_selector_all('#calGrid .cal-cell, #calGrid > div', 'e => e.length') > 20,
       '주기 달력이 그려진다', '')

    pg.click('.nav button[data-tab="diary"]')
    pg.wait_for_timeout(700)
    pg.click('#dyPlanAdd')
    pg.wait_for_selector('#sheet.on', timeout=6000)
    pg.wait_for_timeout(500)
    pg.fill('#sheetBody input[placeholder^="예: 경주"]', '눈 오는 날 데이트')
    pg.click('#sheetBody .acts .ok')
    pg.wait_for_timeout(2200)
    plan_txt = pg.inner_text('#dyPlanList')
    ok('눈 오는 날 데이트' in plan_txt, '다이어리 약속이 저장·표시된다', plan_txt[:80])

    pg.click('.nav button[data-tab="home"]')
    pg.wait_for_timeout(700)
    pg.click('#gameCard .mini-card.game')
    pg.wait_for_timeout(1200)
    ok(pg.locator('#gameOv:not([hidden])').count() == 1, '팡! 게임이 열린다', '')
    ok(pg.eval_on_selector_all('#gameBoard .gb', 'e => e.length') >= 49, '게임판 49칸이 그려진다', '')
    pg.click('#gameClose')
    pg.wait_for_timeout(700)
    ok(pg.locator('#gameOv[hidden]').count() == 1, '게임이 닫힌다', '')
    ok(pg.evaluate("() => !!window.__snowState().on"), '게임을 닫아도 눈은 그대로', '')

    ctx.close()
    br.close()

wipe_room(ROOM)

print('\n콘솔 에러:', errors if errors else '0건')
if errors:
    fails.append('콘솔 에러 %d건' % len(errors))
print('\n결과: %s (%d건 실패)' % ('통과' if not fails else '실패', len(fails)))
for x in fails:
    print('  -', x)
sys.exit(1 if fails else 0)
