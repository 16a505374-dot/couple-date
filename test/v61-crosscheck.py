# -*- coding: utf-8 -*-
"""v61 전수 크로스체크 — 320×568 · 360×800 · 390×844 실브라우저.

   A. 세 화면 폭 × 모든 탭(우리·톡·피드·다이어리·주기·지도) + 설정 시트 + 팡 게임 + 복권
      — 탭이 실제로 열리고, 가로 넘침(scrollWidth > clientWidth)이 0건인지
   B. 터치/확대 — touch-action 값, 핀치·더블탭 확대 차단, 지도 연타
   C. visualViewport 키보드 — 입력창이 키보드 위에 딱 붙고 탭바가 숨는지, 닫으면 원복
   D. 주요 기능 — 톡 보내기·수정·삭제, 맞춤법 칩, 사진 업로드/보기, 90개 도시 지도,
      사랑의 판결, 팡 게임 한 판, 복권, v60 알림 워터마크
   E. 콘솔 에러·pageerror 0건

테스트 방(v61checkXXXX)은 끝나면 지운다. `CD_BASE=` 로 배포본도 같은 점검.
"""
import functools
import json
import os
import random
import sys
import threading
import urllib.request
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler, HTTPServer

os.environ['LD_LIBRARY_PATH'] = ('/workspace/.local/chromelibs-root/usr/lib/x86_64-linux-gnu:'
                                 '/workspace/.local/chromelibs-root/lib/x86_64-linux-gnu')
from playwright.sync_api import sync_playwright

BASE = os.environ.get('CD_BASE', 'http://localhost:8932/index.html')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = '/workspace/tmp/v61shots'
os.makedirs(SHOTS, exist_ok=True)
PHOTO = '/workspace/test-assets/test-photo.jpg'

ROOM = 'v61check%d' % random.randint(1000, 9999)
PIN = '1234'
SB = 'https://njydvqnzdfuecffandoj.supabase.co'
KEY = ('eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Im5qeWR2cW56ZGZ1ZWNmZmFuZG9q'
       'Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTcyMjU5MzksImV4cCI6MjExMjgwMTkzOX0.'
       'FPFg3Aa5L7PxBHAjquo_qsVbaenABv91PKgBZBHADwE')
HDR = {'apikey': KEY, 'Authorization': 'Bearer ' + KEY, 'Content-Type': 'application/json'}
TABLES = ['couple_messages', 'couple_map', 'couple_comments', 'couple_diaries', 'couple_plans',
          'couple_bucket', 'couple_feed', 'couple_push_subs', 'couple_rooms']
VIEWPORTS = [(320, 568), (360, 800), (390, 844)]
TABS = [('home', '우리'), ('chat', '톡'), ('feed', '피드'), ('diary', '다이어리'),
        ('cycle', '주기'), ('map', '지도')]
# 가로로 밀어 보는 목록(디자인상 스크롤) — 넘침 검사에서 뺀다
HSCROLL_OK = ('.feed-tabs', '.visit-chips', '.tray')
fails = []


class _Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


if ':8932' in BASE or not BASE.startswith('http://localhost'):
    # 이 환경은 스레드를 많이 못 만들어(ThreadingHTTPServer 가 'can't start new thread' 로 죽음)
    # 파일이 모두 같은 디스크에 있어 한 줄로 처리해도 충분하다. HTTP/1.0 이라 요청마다 연결을 닫는다.
    _srv = HTTPServer(('127.0.0.1', 8932), functools.partial(_Quiet, directory=ROOT))
    _srv.request_queue_size = 256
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
            rest('/' + tbl + '?room_code=eq.' + code, method='DELETE')
        except Exception:
            pass


# 가짜 visualViewport — 아이폰 키보드가 올라온 상황을 실브라우저에서 재현한다
FAKE_VV = r"""
(function () {
  var L = {};
  var h = null;
  var vv = {
    width: window.innerWidth,
    offsetTop: 0, offsetLeft: 0, pageTop: 0, pageLeft: 0, scale: 1,
    addEventListener: function (t, f) { (L[t] = L[t] || []).push(f); },
    removeEventListener: function (t, f) { var a = L[t] || []; var i = a.indexOf(f); if (i >= 0) a.splice(i, 1); },
    dispatchEvent: function () {}
  };
  /* 높이는 페이지가 자리를 잡은 뒤 처음 읽힐 때 잰다 */
  Object.defineProperty(vv, 'height', {
    configurable: true,
    get: function () { if (h === null) h = window.innerHeight || 844; return h; },
    set: function (v) { h = v; }
  });
  try { Object.defineProperty(window, 'visualViewport', { configurable: true, get: function () { return vv; } }); } catch (e) {}
  window.__kbSet = function (h) {
    vv.height = h;
    (L.resize || []).forEach(function (f) { try { f({ target: vv }); } catch (e) {} });
  };
  window.__vvNow = function () { return { height: vv.height, offsetTop: vv.offsetTop }; };
})();
"""


def overflow_report(pg, selectors):
    return pg.evaluate("""(sels) => {
      const out = [];
      sels.forEach(function (s) {
        document.querySelectorAll(s).forEach(function (e) {
          if (!e || e.hidden) return;
          if (e.offsetParent === null && getComputedStyle(e).position !== 'fixed') return;
          const sw = e.scrollWidth, cw = e.clientWidth;
          if (cw > 0 && sw > cw + 1) out.push({ sel: s, sw: sw, cw: cw, cls: (e.className || '').toString().slice(0, 40) });
        });
      });
      return out;
    }""", list(selectors))


def doc_overflow(pg):
    return pg.evaluate("""() => ({
      docW: document.documentElement.scrollWidth, docH: document.documentElement.scrollHeight,
      vw: window.innerWidth, vh: window.innerHeight,
      bodyW: document.body.scrollWidth,
      appW: document.getElementById('app').scrollWidth,
      appCW: document.getElementById('app').clientWidth
    })""")


def open_game(pg):
    pg.evaluate("() => document.querySelector('#gameCard .mini-card.game') ? document.querySelector('#gameCard .mini-card.game').click() : null")
    pg.wait_for_timeout(900)


def close_game(pg):
    if pg.locator('#gameOv:not([hidden])').count():
        pg.click('#gameClose')
        pg.wait_for_timeout(600)


def open_settings(pg):
    pg.click('#hSettings')
    pg.wait_for_timeout(700)


def close_sheet(pg):
    if pg.locator('#sheet.on').count():
        pg.click('#sheetClose')
        pg.wait_for_timeout(400)


wipe_room(ROOM)
rest('/couple_rooms', method='POST',
     body=[{'room_code': ROOM, 'pin': PIN, 'nick_a': '유진', 'nick_b': '은지', 'start_date': '2026-07-18'}],
     prefer='return=representation')
rest('/couple_messages', method='POST', prefer='return=representation', body=[
    {'room_code': ROOM, 'sender': 'b', 'kind': 'text', 'text': '오늘 안동 많이 추워 🥶'},
    {'room_code': ROOM, 'sender': 'a', 'kind': 'text', 'text': '그래도 보고싶어'},
    {'room_code': ROOM, 'sender': 'b', 'kind': 'text', 'text': '나도 ❤️'},
])
URL = BASE + '?room=' + ROOM + '&pin=' + PIN + '&me=a'
errors = []
print('v61 — 전수 크로스체크 (방 %s)' % ROOM)

with sync_playwright() as p:
    br = p.chromium.launch(args=['--disable-dev-shm-usage', '--mute-audio',
                                  '--autoplay-policy=no-user-gesture-required',
                                  # 통화 화면 레이아웃 점검용 — 가짜 마이크(실제 장치 없음)
                                  '--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream'])

    # ══════════════ A. 세 화면 폭 × 모든 탭 ══════════════
    for (W, H) in VIEWPORTS:
        tag = '%dx%d' % (W, H)
        print('\n══════ %s ══════' % tag)
        errors_v = []
        ctx = br.new_context(viewport={'width': W, 'height': H}, device_scale_factor=2,
                             is_mobile=True, has_touch=True, service_workers='block',
                             user_agent=('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
                                         '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'))
        pg = ctx.new_page()
        pg.on('console', lambda m, b=errors_v: b.append('console: ' + m.text + ' @ ' + str(m.location)) if m.type == 'error' else None)
        pg.on('pageerror', lambda e, b=errors_v: b.append('pageerror: ' + str(e)))
        pg.goto(URL)
        pg.wait_for_selector('#views:not([hidden])', timeout=30000)
        pg.wait_for_timeout(1500)

        d = doc_overflow(pg)
        ok(d['docW'] <= d['vw'] + 1 and d['bodyW'] <= d['vw'] + 1,
           '[%s] 첫 화면 문서 가로 넘침 0' % tag, d)

        for key, name in TABS:
            pg.click('.nav button[data-tab="%s"]' % key)
            pg.wait_for_timeout(850)
            live = pg.evaluate("() => { const v = document.querySelector('.view.on'); return v ? v.id : '' }")
            sel = ['#hdr', '.nav', '#v-' + key, '#views']
            extra = {
                'home': ['#ddayCard', '#weatherCard', '.stat-row', '#fortuneCard', '#gameCard', '#analyzeCard', '#bucketList', '#milestoneList'],
                'chat': ['.chat-top', '#chatList', '.chat-input', '#spellChip', '#replyBar'],
                'feed': ['.feed-head', '#feedList'],
                'diary': ['.dy-hero', '.mini-cal', '#dyHoliday', '.dy-plans', '#tabDiaryList'],
                'cycle': ['#cycHero', '.cyc-love', '.cal-card', '.cyc-settings'],
                'map': ['.map-bar', '.map-stage', '.map-wrap', '.map-list', '#slotGuide'],
            }[key]
            ov = overflow_report(pg, sel + extra)
            ok(live == 'v-' + key, '[%s] %s 탭이 열린다' % (tag, name), live)
            ok(len(ov) == 0, '[%s] %s 탭 가로 넘침 0' % (tag, name), ov)
            if key == 'chat':
                # 이모티콘 판(24종 × 12종 스티커) — 좁은 화면에서 넘치지 않는지
                pg.evaluate("() => document.getElementById('stickerBtn').click()")
                pg.wait_for_timeout(600)
                tray = pg.evaluate("""() => { const t = document.getElementById('stickerTray');
                  return {on: !t.hidden, n: t.querySelectorAll('button').length,
                          sw: t.scrollWidth, cw: t.clientWidth}; }""")
                ok(tray['on'] and tray['n'] >= 12, '[%s] 이모티콘 판이 열린다 (%d개)' % (tag, tray['n']), tray)
                ovt = overflow_report(pg, ['#stickerTray', '.chat-input'])
                ok(len(ovt) == 0, '[%s] 이모티콘 판 가로 넘침 0' % (tag,), ovt)
                pg.evaluate("() => document.getElementById('stickerBtn').click()")
                pg.wait_for_timeout(400)
            if not ov:
                pass
            d = doc_overflow(pg)
            ok(d['docW'] <= d['vw'] + 1, '[%s] %s 탭 문서 가로 넘침 0' % (tag, name), d)
            pg.screenshot(path=SHOTS + '/%s-%s.png' % (tag, key))

        # 설정 시트
        open_settings(pg)
        ovs = overflow_report(pg, ['#sheet', '#sheetBody', '#sheetBody .card', '#sheetBody .f', '#sheetBody .acts'])
        ok(pg.locator('#sheet.on').count() == 1, '[%s] 설정 시트가 열린다' % tag, '')
        ok(len(ovs) == 0, '[%s] 설정 시트 가로 넘침 0' % tag, ovs)
        pg.screenshot(path=SHOTS + '/%s-settings.png' % tag)
        close_sheet(pg)

        # 팡 게임 + 복권 오버레이
        pg.click('.nav button[data-tab="home"]')
        pg.wait_for_timeout(500)
        open_game(pg)
        ok(pg.locator('#gameOv:not([hidden])').count() == 1, '[%s] 팡 게임이 열린다' % tag, '')
        cells = pg.eval_on_selector_all('#gameBoard .gb', 'e => e.length')
        ok(cells >= 49, '[%s] 게임판 49칸 (%d)' % (tag, cells), cells)
        ovg = overflow_report(pg, ['.game-shell', '.game-top', '.game-switch', '.game-hud', '.game-lv',
                                   '.game-stage', '#gameStart', '#gameQuick'])
        ok(len(ovg) == 0, '[%s] 팡 게임 가로 넘침 0' % tag, ovg)
        if pg.locator('#gameSwitch button[data-gm="lot"]').count():
            pg.click('#gameSwitch button[data-gm="lot"]')
            pg.wait_for_timeout(900)
            ok(pg.locator('#lotOv:not([hidden])').count() == 1, '[%s] 복권·상점이 열린다' % tag, '')
            ovl = overflow_report(pg, ['.lot-shell', '.lot-body', '#lotBody .lot-card'])
            ok(len(ovl) == 0, '[%s] 복권 가로 넘침 0' % tag, ovl)
            pg.screenshot(path=SHOTS + '/%s-lot.png' % tag)
            pg.click('#lotClose')
            pg.wait_for_timeout(600)
        close_game(pg)

        # 지도 — 90개 도시 · 핀 · 상세 시트 (앞 화면폭에서 꽂은 핀은 피해서 새 도시를 고른다)
        pg.click('.nav button[data-tab="map"]')
        pg.wait_for_timeout(900)
        cities = pg.eval_on_selector_all('#koreaSvg .city', 'e => e.length')
        ok(cities >= 90, '[%s] 지도에 90개 도시 (%d)' % (tag, cities), cities)
        pins_before = pg.eval_on_selector_all('#koreaSvg .city.visited', 'e => e.length')
        hit = pg.evaluate("""() => {
          const g = [...document.querySelectorAll('#koreaSvg .city')].find(x => !x.classList.contains('visited'));
          const h = g && g.querySelector('.hit');
          if (!h) return null;
          const b = h.getBoundingClientRect();
          return { x: b.x + b.width / 2, y: b.y + b.height / 2, id: g.getAttribute('data-id') };
        }""")
        ok(hit is not None, '[%s] 아직 안 가본 도시를 찾았다' % tag, '')
        pg.mouse.click(hit['x'], hit['y'])
        pg.wait_for_timeout(1500)
        pins_after = pg.eval_on_selector_all('#koreaSvg .city.visited', 'e => e.length')
        ok(pins_after == pins_before + 1, '[%s] 도시를 톡 치면 자석 핀 (%d → %d)' % (tag, pins_before, pins_after),
           (pins_before, pins_after))
        pg.mouse.click(hit['x'], hit['y'])
        pg.wait_for_timeout(1200)
        ok(pg.locator('#sheet.on').count() == 1, '[%s] 꽂힌 도시를 다시 치면 상세 시트' % tag, '')
        ovd = overflow_report(pg, ['#sheetBody', '#sheetBody .city-detail', '#sheetBody .acts'])
        ok(len(ovd) == 0, '[%s] 도시 상세 시트 가로 넘침 0' % tag, ovd)
        close_sheet(pg)

        ok(len(errors_v) == 0, '[%s] 콘솔·페이지 에러 0건' % tag, errors_v[:4])
        errors.extend(['%s %s' % (tag, e) for e in errors_v])
        ctx.close()

    # ══════════════ A2. 입장 게이트 (처음 온 사람) ══════════════
    print('\n══════ A2. 입장 게이트 ══════')
    for (W, H) in [(320, 568), (390, 844)]:
        tag = '%dx%d' % (W, H)
        ctxg = br.new_context(viewport={'width': W, 'height': H}, device_scale_factor=2,
                              is_mobile=True, has_touch=True, service_workers='block',
                              user_agent=('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
                                          '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'))
        pgg = ctxg.new_page()
        pgg.on('pageerror', lambda e: errors.append('gate pageerror: ' + str(e)))
        pgg.goto(BASE)
        pgg.wait_for_selector('#gate:not([hidden])', timeout=20000)
        pgg.wait_for_timeout(800)
        ov = overflow_report(pgg, ['#gate', '.g-card', '.g-logo', '.role-pick', '.g-links'])
        ok(len(ov) == 0, '[%s] 입장 화면 가로 넘침 0' % tag, ov)
        d = doc_overflow(pgg)
        ok(d['docW'] <= d['vw'] + 1, '[%s] 입장 화면 문서 가로 넘침 0' % tag, d)
        pgg.screenshot(path=SHOTS + '/%s-gate.png' % tag)
        ctxg.close()

    # ══════════════ B. 터치·확대 ══════════════
    print('\n══════ B. 터치·확대 (390×844) ══════')
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                         is_mobile=True, has_touch=True, service_workers='block',
                         user_agent=('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
                                     '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'))
    pg = ctx.new_page()
    pg.on('console', lambda m: errors.append('console: ' + m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    pg.goto(URL)
    pg.wait_for_selector('#views:not([hidden])', timeout=30000)
    pg.wait_for_timeout(1500)

    ta = pg.evaluate("""() => {
      const g = (s) => { const e = document.querySelector(s); return e ? getComputedStyle(e).touchAction : null; };
      return { body: g('body'), html: g('html'), input: g('#chatInput'), send: g('#chatSend'),
               board: g('#gameBoard'), map: g('#koreaSvg'), nav: g('.nav'), bubble: g('#chatList .msg .bubble') };
    }""")
    ok(ta['body'] == 'manipulation' and ta['html'] == 'manipulation', 'body·html touch-action:manipulation', ta)
    ok(ta['input'] == 'manipulation' and ta['send'] == 'manipulation', '톡 입력·전송 manipulation', ta)
    ok(ta['board'] == 'none', '게임판은 touch-action:none (두 번 탭 확대 없음)', ta)
    ok(ta['map'] == 'none', '지도 SVG 는 touch-action:none (핀치 줌을 앱이 직접)', ta)
    mv = pg.evaluate("() => { const m = document.querySelector('meta[name=viewport]'); return m ? m.content : ''; }")
    ok('user-scalable=no' in mv and 'maximum-scale=1' in mv, '메타 viewport 가 확대를 막는다', mv)

    # 더블탭을 실제로 두 번 톡 쳐도 확대(scale)가 1 그대로인지
    def dblclick_at(x, y):
        pg.mouse.click(x, y)
        pg.wait_for_timeout(60)
        pg.mouse.click(x, y)
        pg.wait_for_timeout(360)
        return pg.evaluate("() => (window.visualViewport ? window.visualViewport.scale : 1)")

    pg.click('.nav button[data-tab="chat"]')
    pg.wait_for_timeout(700)
    box = pg.eval_on_selector('#chatScroll', 'e => { const b = e.getBoundingClientRect(); return {x: b.x + b.width/2, y: b.y + b.height/2}; }')
    s1 = dblclick_at(box['x'], box['y'])
    ok(abs(s1 - 1) < 0.01, '톡 화면을 두 번 톡 쳐도 확대되지 않는다 (scale=%s)' % s1, s1)

    # 지도 연타 — 핀치/더블탭으로 화면이 흔들리지 않고, 앱 줌(+)만 반응
    pg.click('.nav button[data-tab="map"]')
    pg.wait_for_timeout(900)
    mb = pg.eval_on_selector('.map-wrap', 'e => { const b = e.getBoundingClientRect(); return {x: b.x + b.width/2, y: b.y + b.height/2}; }')
    s2 = dblclick_at(mb['x'], mb['y'])
    ok(abs(s2 - 1) < 0.01, '지도를 두 번 톡 쳐도 브라우저 확대 없음 (scale=%s)' % s2, s2)
    zoom_before = pg.evaluate("() => document.querySelector('.map-wrap svg').getBoundingClientRect().width")
    pg.click('#mapZoomIn')
    pg.wait_for_timeout(700)
    zoom_after = pg.evaluate("() => document.querySelector('.map-wrap svg').getBoundingClientRect().width")
    ok(zoom_after > zoom_before + 2, '앱의 + 버튼으로는 지도가 확대된다 (%.0f → %.0f)' % (zoom_before, zoom_after),
       (zoom_before, zoom_after))
    pg.click('#mapZoomReset')
    pg.wait_for_timeout(500)
    d = doc_overflow(pg)
    ok(d['docW'] <= d['vw'] + 1, '지도 확대·복귀 뒤에도 문서 가로 넘침 0', d)

    # 게임판 연타 — 보드 크기가 그대로이고 확대되지 않는지
    open_game(pg)
    gb = pg.eval_on_selector('#gameBoard', 'e => { const b = e.getBoundingClientRect(); return {x: b.x + 20, y: b.y + 20, w: b.width}; }')
    pg.evaluate("() => { const s = document.querySelector('#gameStart .gs-btn'); if (s) s.click(); }")
    pg.wait_for_timeout(900)
    for _ in range(3):
        pg.mouse.click(gb['x'], gb['y'])
        pg.wait_for_timeout(80)
    pg.wait_for_timeout(500)
    gb2 = pg.eval_on_selector('#gameBoard', 'e => e.getBoundingClientRect().width')
    ok(abs(gb2 - gb['w']) < 1, '게임판을 연타해도 크기가 그대로 (%.0f → %.0f)' % (gb['w'], gb2), (gb['w'], gb2))
    s3 = pg.evaluate("() => (window.visualViewport ? window.visualViewport.scale : 1)")
    ok(abs(s3 - 1) < 0.01, '게임 중 확대 없음 (scale=%s)' % s3, s3)
    close_game(pg)
    ctx.close()

    # ══════════════ C. visualViewport 키보드 ══════════════
    print('\n══════ C. visualViewport 키보드 (390×844) ══════')
    ctx2 = br.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                          is_mobile=True, has_touch=True, service_workers='block',
                          user_agent=('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
                                      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'))
    ctx2.add_init_script(FAKE_VV)
    pg3 = ctx2.new_page()
    pg3.on('pageerror', lambda e: errors.append('kb pageerror: ' + str(e)))
    pg3.goto(URL)
    pg3.wait_for_selector('#views:not([hidden])', timeout=30000)
    pg3.wait_for_timeout(1600)
    pg3.click('.nav button[data-tab="chat"]')
    pg3.wait_for_timeout(700)
    base_h = pg3.evaluate('() => window.__vvNow().height')
    ok(base_h == 844, '가짜 visualViewport 가 화면 높이(844)로 시작', base_h)
    pg3.click('#chatInput')
    pg3.wait_for_timeout(300)
    pg3.evaluate('() => window.__kbSet(508)')          # 키보드 336px 올라옴
    pg3.wait_for_timeout(1200)
    kb = pg3.evaluate("""() => {
      const bar = document.querySelector('.chat-input').getBoundingClientRect();
      const inp = document.getElementById('chatInput').getBoundingClientRect();
      const nav = document.getElementById('nav');
      const root = document.documentElement;
      return { barBottom: Math.round(bar.bottom), inpBottom: Math.round(inp.bottom),
               appH: root.style.getPropertyValue('--app-h'), kbClass: document.body.classList.contains('kb-open'),
               navHidden: nav.hidden || getComputedStyle(nav).display === 'none' || getComputedStyle(nav).opacity === '0',
               navTop: Math.round(nav.getBoundingClientRect().top) };
    }""")
    ok(kb['kbClass'], '키보드가 올라오면 body.kb-open', kb)
    ok(kb['barBottom'] <= 508 + 2, '입력줄 아랫끝이 키보드 위(508)에 붙는다 (%d)' % kb['barBottom'], kb)
    ok(kb['inpBottom'] <= 508 + 2, '입력창 아랫끝도 508 이하 (%d)' % kb['inpBottom'], kb)
    ok(kb['appH'] != '', '앱 높이가 보이는 화면 높이로 잡힌다 (%s)' % kb['appH'], kb)
    pg3.evaluate('() => window.__kbSet(844)')          # 키보드 내려감
    pg3.evaluate('() => document.activeElement.blur()')
    pg3.wait_for_timeout(1000)
    kb2 = pg3.evaluate("""() => { const root = document.documentElement;
      const nav = document.getElementById('nav');
      const nb = nav.getBoundingClientRect();
      const bar = document.querySelector('.chat-input').getBoundingClientRect();
      return { appHVar: root.style.getPropertyValue('--app-h'), kbClass: document.body.classList.contains('kb-open'),
               navTop: Math.round(nb.top), navH: Math.round(nb.height),
               navShown: !nav.hidden && nb.height > 0 && nb.bottom <= 845,
               barBottom: Math.round(bar.bottom),
               appH2: Math.round(document.getElementById('app').getBoundingClientRect().height) }; }""")
    ok(not kb2['kbClass'], '키보드가 내려가면 kb-open 이 풀린다', kb2)
    ok(kb2['appH2'] == 844, '앱 높이가 다시 844 (%d)' % kb2['appH2'], kb2)
    ok(kb2['navShown'], '하단 탭바가 다시 보인다 (top=%s h=%s)' % (kb2['navTop'], kb2['navH']), kb2)
    ok(kb2['barBottom'] <= 844, '입력줄이 화면 안으로 돌아온다 (%d)' % kb2['barBottom'], kb2)
    # 맞춤법 칩이 떠 있을 때도 칩이 키보드 위에 오는지
    pg3.click('#chatInput')
    pg3.fill('#chatInput', '어케 했어')
    pg3.wait_for_timeout(600)
    chip_on = pg3.evaluate("() => { const c = document.getElementById('spellChip'); return !c.hidden; }")
    pg3.evaluate('() => window.__kbSet(508)')
    pg3.wait_for_timeout(1100)
    ch = pg3.evaluate("""() => { const c = document.getElementById('spellChip');
      const b = c.hidden ? null : c.getBoundingClientRect();
      return {on: !c.hidden, bottom: b ? Math.round(b.bottom) : null}; }""")
    ok(ch['on'] == chip_on, '맞춤법 칩 표시 상태 유지', (chip_on, ch))
    if ch['on']:
        ok(ch['bottom'] <= 508 + 2, '칩이 떠 있으면 칩 아랫끝이 키보드 위 (%s)' % ch['bottom'], ch)
    pg3.evaluate('() => window.__kbSet(844)')
    pg3.wait_for_timeout(400)
    ctx2.close()

    # ══════════════ D. 주요 기능 ══════════════
    print('\n══════ D. 주요 기능 (390×844) ══════')
    ctx3 = br.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                          is_mobile=True, has_touch=True, service_workers='block',
                          permissions=['microphone'],
                          user_agent=('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
                                      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'))
    pg4 = ctx3.new_page()
    pg4.on('console', lambda m: errors.append('console: ' + m.text) if m.type == 'error' else None)
    pg4.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    pg4.route('**/functions/v1/send-push', lambda r: r.fulfill(status=200, body='{"ok":true,"sent":0}'))
    pg4.goto(URL)
    pg4.wait_for_selector('#views:not([hidden])', timeout=30000)
    pg4.wait_for_timeout(1800)

    # D1. v60 알림 워터마크
    nfs = pg4.evaluate('() => window.__CD && window.__CD.nf ? window.__CD.nf.state() : null')
    ok(nfs and nfs['loaded'] is True, 'v60 — 톡 목록을 다 불러왔다', nfs)
    ok(nfs and isinstance(nfs['wm'], int) and nfs['wm'] > 0, 'v60 — 알림 워터마크가 최신 톡 id 로 잡힘', nfs)

    # D2. 맞춤법 칩
    pg4.click('.nav button[data-tab="chat"]')
    pg4.wait_for_timeout(700)
    pg4.fill('#chatInput', '어케 했어 진짜?')
    pg4.wait_for_timeout(700)
    sp = pg4.evaluate("""() => { const c = document.getElementById('spellChip');
      return {on: !c.hidden, tx: document.getElementById('spellChipTx').textContent}; }""")
    ok(sp['on'], '맞춤법 칩이 뜬다 (%r)' % sp['tx'], sp)
    ok('어떻게' in sp['tx'], '어케 → 어떻게 교정을 보여 준다', sp)
    pg4.click('#spellChip')
    pg4.wait_for_timeout(500)
    val = pg4.input_value('#chatInput')
    ok('어떻게' in val, '칩을 누르면 입력창이 교정된다 (%r)' % val, val)

    # D3. 톡 보내기
    pg4.fill('#chatInput', '크로스체크 톡')
    pg4.click('#chatSend')
    pg4.wait_for_timeout(1800)
    sent = rest('/couple_messages?select=id,text&room_code=eq.' + ROOM + '&order=id.desc&limit=1')[0]
    ok(sent['text'] == '크로스체크 톡', '톡이 DB 에 저장된다', sent)
    ok(pg4.eval_on_selector_all('#chatList .bubble', 'e => e.length') >= 4, '톡 말풍선이 그려진다', '')

    # D4. 말풍선 수정·삭제 (⋯ 메뉴)
    mid = sent['id']
    pg4.evaluate("""(id) => {
      const n = [...document.querySelectorAll('#chatList .msg')].find(x => x.getAttribute('data-mid') === String(id));
      const b = n && n.querySelector('.bubble');
      if (b) b.click();
    }""", mid)
    pg4.wait_for_timeout(600)
    ok(pg4.locator('.react-bar').count() == 1, '내 말풍선에서 공감·⋯ 줄이 열린다', '')
    pg4.click('.react-bar .rb-more')
    pg4.wait_for_selector('#sheet.on', timeout=6000)
    pg4.wait_for_timeout(500)
    ok('✏️ 수정 · 삭제' in pg4.inner_text('#sheetBody h3') or '보낸 톡 수정' in pg4.inner_text('#sheetBody h3'),
       '✏️ 수정·삭제 시트가 열린다', pg4.inner_text('#sheetBody h3'))
    ove = overflow_report(pg4, ['#sheet', '#sheetBody', '#sheetBody .f'])
    ok(len(ove) == 0, '수정 시트 가로 넘침 0', ove)
    pg4.fill('#sheetBody .g-input', '크로스체크 톡 (고침)')
    pg4.evaluate("() => { const b = [...document.querySelectorAll('#sheetBody .acts button')].find(x => x.textContent.includes('수정 저장')); if (b) b.click(); }")
    pg4.wait_for_timeout(1800)
    row = rest('/couple_messages?select=text&room_code=eq.' + ROOM + '&id=eq.' + str(mid))[0]
    ok(row['text'] == '크로스체크 톡 (고침)', '수정이 DB 에 반영된다', row)
    # 삭제
    pg4.evaluate("""(id) => {
      const n = [...document.querySelectorAll('#chatList .msg')].find(x => x.getAttribute('data-mid') === String(id));
      const b = n && n.querySelector('.bubble');
      if (b) b.click();
    }""", mid)
    pg4.wait_for_timeout(500)
    pg4.click('.react-bar .rb-more')
    pg4.wait_for_selector('#sheet.on', timeout=6000)
    pg4.wait_for_timeout(400)
    pg4.evaluate("() => { const b = [...document.querySelectorAll('#sheetBody .acts button')].find(x => x.textContent.includes('삭제')); if (b) b.click(); }")
    pg4.wait_for_timeout(500)
    if pg4.locator('.g-err, #sheetBody .acts button.danger').count():
        pg4.evaluate("() => { const b = [...document.querySelectorAll('#sheetBody button')].find(x => x.classList.contains('danger') || /지울|삭제/.test(x.textContent)); if (b) b.click(); }")
        pg4.wait_for_timeout(1200)
    gone = rest('/couple_messages?select=id&room_code=eq.' + ROOM + '&id=eq.' + str(mid))
    ok(len(gone) == 0, '삭제하면 DB 에서도 사라진다', gone)
    pg4.wait_for_timeout(1200)
    still = pg4.evaluate("""(id) => [...document.querySelectorAll('#chatList .msg')]
        .filter(x => x.getAttribute('data-mid') === String(id)).length""", mid)
    ok(still == 0, '삭제한 말풍선이 화면에서도 사라진다', still)
    if pg4.locator('#sheet.on').count():
        pg4.evaluate("() => { const b = [...document.querySelectorAll('#sheetBody button')].find(x => /그만|닫기|취소/.test(x.textContent)); if (b) b.click(); }")
        pg4.wait_for_timeout(400)

    # D5. 사진 업로드 / 보기
    pg4.click('.nav button[data-tab="feed"]')
    pg4.wait_for_timeout(800)
    pg4.set_input_files('#photoFile', PHOTO)
    pg4.wait_for_selector('#sheet.on', timeout=8000)
    pg4.wait_for_timeout(700)
    ok('사진 올리기' in pg4.inner_text('#sheetBody h3'), '사진 시트가 열린다', '')
    pg4.fill('#sheetBody textarea', '크로스체크 사진')
    pg4.evaluate("() => { const b = [...document.querySelectorAll('#sheetBody .acts button')].find(x => x.textContent.includes('올리기')); if (b) b.click(); }")
    pg4.wait_for_timeout(4000)
    n_feed = pg4.eval_on_selector_all('#feedList .feed-card, #feedList article, #feedList .fp', 'e => e.length')
    feed_rows = rest('/couple_feed?select=id,caption&room_code=eq.' + ROOM + '&order=id.desc&limit=1')
    ok(len(feed_rows) == 1 and feed_rows[0]['caption'] == '크로스체크 사진', '사진이 피드에 올라간다', feed_rows)
    ok(n_feed >= 1, '피드에 사진 카드가 그려진다 (%d)' % n_feed, n_feed)
    # 사진 보기(라이트박스) — 사진을 직접 톡 친다
    pg4.evaluate("() => { const i = document.querySelector('#feedList .post .ph'); if (i) i.click(); }")
    pg4.wait_for_timeout(1200)
    ok(pg4.locator('#sheet.on').count() == 1 and pg4.eval_on_selector_all('#sheetBody img', 'e => e.length') >= 1,
       '사진을 톡 치면 크게 볼 수 있다', '')
    close_sheet(pg4)

    # D6. 사랑의 판결 (AI 톡 분석)
    pg4.click('.nav button[data-tab="chat"]')
    pg4.wait_for_timeout(700)
    pg4.click('#chatAnalyze')
    pg4.wait_for_timeout(1500)
    rep = pg4.locator('#sheet.on').count()
    txt = pg4.inner_text('#sheetBody') if rep else ''
    ok(rep == 1 and len(txt) > 80, '사랑의 판결(톡 분석)이 열린다', txt[:60])
    ovr = overflow_report(pg4, ['#sheet', '#sheetBody'])
    ok(len(ovr) == 0, '판결 시트 가로 넘침 0', ovr)
    pg4.screenshot(path=SHOTS + '/390-verdict.png')
    # 판결 결과를 톡방에 공유
    if pg4.locator('.tr-share-btn').count():
        pg4.click('.tr-share-btn')
        pg4.wait_for_timeout(2500)
        shared = rest('/couple_messages?select=kind,text&room_code=eq.' + ROOM + '&order=id.desc&limit=1')[0]
        ok(shared['kind'] == 'text' and ('사랑' in (shared['text'] or '') or '판결' in (shared['text'] or '')),
           '판결 결과가 톡방으로 공유된다', (shared['text'] or '')[:40])
        ok(pg4.locator('#sheet.on').count() == 0, '공유하면 판결 시트가 닫힌다', '')
    close_sheet(pg4)

    # D6-1. 공감(하트) · 답장
    pg4.wait_for_timeout(800)
    target = pg4.evaluate("""() => { const n = document.querySelector('#chatList .msg');
      return n ? n.getAttribute('data-mid') : null; }""")
    pg4.evaluate("""() => { const b = document.querySelector('#chatList .msg .bubble'); if (b) b.click(); }""")
    pg4.wait_for_timeout(600)
    pg4.evaluate("() => { const b = document.querySelector('.react-bar .rb'); if (b) b.click(); }""")
    pg4.wait_for_timeout(1800)
    react_row = rest('/couple_messages?select=reactions&room_code=eq.' + ROOM + '&id=eq.' + str(target))[0]
    ok(isinstance(react_row.get('reactions'), dict) and react_row['reactions'].get('a'),
       '말풍선 공감(하트)이 저장된다', react_row)
    pg4.evaluate("""() => { const n = [...document.querySelectorAll('#chatList .msg')].reverse()[0];
      const b = n && n.querySelector('.bubble'); if (b) b.click(); }""")
    pg4.wait_for_timeout(600)
    pg4.evaluate("() => { const b = document.querySelector('.react-bar .rb-reply'); if (b) b.click(); }""")
    pg4.wait_for_timeout(600)
    rp = pg4.evaluate("() => { const r = document.getElementById('replyBar'); return {on: !r.hidden}; }")
    ok(rp['on'], '↩️ 답장을 고르면 인용 줄이 뜬다', rp)
    pg4.fill('#chatInput', '답장이야')
    pg4.click('#chatSend')
    pg4.wait_for_timeout(2000)
    rep_row = rest('/couple_messages?select=reply_to&room_code=eq.' + ROOM + '&order=id.desc&limit=1')[0]
    ok(isinstance(rep_row.get('reply_to'), dict) and rep_row['reply_to'].get('id'),
       '답장이 원본 톡을 달고 저장된다', rep_row)

    # D7. 팡 게임 한 판 (스왑 → 점수·남은 수)
    pg4.click('.nav button[data-tab="home"]')
    pg4.wait_for_timeout(700)
    open_game(pg4)
    pg4.evaluate("() => document.querySelector('#gameStart .gs-btn[data-mode=\"moves\"]').click()")
    pg4.wait_for_timeout(1200)
    st0 = pg4.evaluate("() => ({moves: window.__CD.G.moves, score: window.__CD.G.score, busy: window.__CD.G.busy})")
    el0 = pg4.evaluate("""() => {
      const G = window.__CD.G, R = G.R, C = G.C;
      const g = G.grid.slice();
      function mat() {
        for (let r = 0; r < R; r++) for (let c = 0; c < C - 2; c++) {
          const v = g[r * C + c];
          if (v != null && v === g[r * C + c + 1] && v === g[r * C + c + 2]) return true;
        }
        for (let c = 0; c < C; c++) for (let r = 0; r < R - 2; r++) {
          const v = g[r * C + c];
          if (v != null && v === g[(r + 1) * C + c] && v === g[(r + 2) * C + c]) return true;
        }
        return false;
      }
      let found = null;
      outer:
      for (let r = 0; r < R; r++) for (let c = 0; c < C; c++) {
        const i = r * C + c;
        [[i + 1, c + 1 < C], [i + C, r + 1 < R]].forEach(function (t) {});
        const cand = [];
        if (c + 1 < C) cand.push([i, i + 1]);
        if (r + 1 < R) cand.push([i, i + C]);
        for (const [a, b] of cand) {
          const t = g[a]; g[a] = g[b]; g[b] = t;
          const hit = mat();
          g[b] = g[a]; g[a] = t;
          if (hit) { found = { a: a, b: b }; break outer; }
        }
      }
      if (!found) return null;
      const cells = [...document.querySelectorAll('#gameBoard .gb')];
      const ra = cells[found.a].getBoundingClientRect(), rb = cells[found.b].getBoundingClientRect();
      return { ax: ra.x + ra.width / 2, ay: ra.y + ra.height / 2, bx: rb.x + rb.width / 2, by: rb.y + rb.height / 2 };
    }""")
    ok(el0 is not None, '터질 수 있는 수를 찾았다', '')
    pg4.mouse.move(el0['ax'], el0['ay'])
    pg4.mouse.down()
    pg4.mouse.move(el0['bx'], el0['by'], steps=8)
    pg4.mouse.up()
    pg4.wait_for_timeout(2600)
    st1 = pg4.evaluate("() => ({moves: window.__CD.G.moves, score: window.__CD.G.score, busy: window.__CD.G.busy})")
    ok(st1['moves'] == st0['moves'] - 1, '블록을 밀면 한 수가 줄어든다 (%s → %s)' % (st0['moves'], st1['moves']), (st0, st1))
    ok(st1['score'] > st0['score'], '터뜨리면 점수가 오른다 (%s → %s)' % (st0['score'], st1['score']), (st0, st1))
    pg4.screenshot(path=SHOTS + '/390-game-play.png')
    close_game(pg4)

    # D8. 복권 한 장
    open_game(pg4)
    pg4.click('#gameSwitch button[data-gm="lot"]')
    pg4.wait_for_timeout(1200)
    lot_before = pg4.evaluate("() => ({free: window.__CD.lotApi.free(), coins: window.__CD.lot.coins})")
    ok(pg4.locator('#lotCard').count() == 1 and pg4.eval_on_selector_all('#lotGrid > *', 'e => e.length') == 6,
       '복권 카드 6칸이 그려진다', '')
    pg4.click('#lotSweep')
    pg4.wait_for_timeout(1800)
    lot_after = pg4.evaluate("""() => ({free: window.__CD.lotApi.free(), coins: window.__CD.lot.coins,
      result: !document.getElementById('lotResult').hidden,
      next: !document.getElementById('lotNext').hidden})""")
    ok(lot_after['free'] == lot_before['free'] - 1, '쓱 긁기로 무료 복권이 한 장 줄어든다 (%s → %s)'
       % (lot_before['free'], lot_after['free']), (lot_before, lot_after))
    ok(lot_after['result'] or lot_after['next'], '긁으면 결과가 나타난다', lot_after)
    ovl2 = overflow_report(pg4, ['.lot-shell', '.lot-body', '#lotResult', '#lotShop'])
    ok(len(ovl2) == 0, '복권 결과·상점 가로 넘침 0', ovl2)
    ok(not errors, '복권 동작 중 콜솔·페이지 에러 0', errors[-2:])
    pg4.click('#lotClose')
    pg4.wait_for_timeout(600)

    # D9. 지도 상세·룰렛
    pg4.click('.nav button[data-tab="map"]')
    pg4.wait_for_timeout(800)
    pg4.click('#slotBtn')
    pg4.wait_for_timeout(2200)
    slot = pg4.inner_text('#slotCity')
    ok(slot and slot != '다음 여행지는?', '룰렛이 도시를 뽑는다 (%r)' % slot, slot)
    ovm = overflow_report(pg4, ['#v-map', '.map-bar', '#slotActs', '#slotGuide', '#slotHint'])
    ok(len(ovm) == 0, '룰렛 결과 뒤에도 가로 넘침 0', ovm)
    pg4.screenshot(path=SHOTS + '/390-map-slot.png')

    # D9-1. 이모티콘·스티커 보내기
    pg4.click('.nav button[data-tab="chat"]')
    pg4.wait_for_timeout(700)
    pg4.evaluate("() => document.getElementById('stickerBtn').click()")
    pg4.wait_for_timeout(700)
    ok(pg4.eval_on_selector_all('#stickerTray button', 'e => e.length') >= 12, '이모티콘 판이 뜼다', '')
    pg4.evaluate("() => { const b = document.querySelector('#stickerTray button'); if (b) b.click(); }")
    pg4.wait_for_timeout(1800)
    st_row = rest('/couple_messages?select=kind&room_code=eq.' + ROOM + '&order=id.desc&limit=1')[0]
    ok(st_row['kind'] == 'sticker', '스티커가 전송된다', st_row)
    ok(pg4.eval_on_selector_all('#chatList .msg .stk, #chatList .msg img', 'e => e.length') >= 1,
       '스티커가 화면에 그려진다', '')

    # D9-2. 톡으로 사진 보내기 → 사진을 톡 치면 크게 보기
    pg4.set_input_files('#chatPhotoFile', PHOTO)
    pg4.wait_for_timeout(4500)
    ph_row = rest('/couple_messages?select=kind,text&room_code=eq.' + ROOM + '&order=id.desc&limit=1')[0]
    ok(ph_row['kind'] == 'photo' and (ph_row['text'] or '').startswith('http'), '톡 사진이 전송된다', ph_row)
    pg4.evaluate("""() => { const m = [...document.querySelectorAll('#chatList .msg')].reverse()
        .find(x => x.querySelector('img')); const i = m && m.querySelector('img'); if (i) i.click(); }""")
    pg4.wait_for_timeout(1200)
    ok(pg4.locator('#sheet.on').count() == 1 and pg4.eval_on_selector_all('#sheetBody img', 'e => e.length') >= 1,
       '톡 사진을 톡 치면 크게 볼 수 있다', '')
    close_sheet(pg4)

    # D9-3. 무료 통화 화면 — 레이아웃만 (상대가 없으니 벨만 울린다)
    pg4.click('#hCall')
    pg4.wait_for_timeout(1500)
    ok(pg4.locator('#callOv:not([hidden])').count() == 1, '통화 화면이 열린다', '')
    ovcall = overflow_report(pg4, ['.call-card', '.call-acts', '#callState'])
    ok(len(ovcall) == 0, '통화 화면 가로 넘침 0', ovcall)
    pg4.screenshot(path=SHOTS + '/390-call.png')
    pg4.evaluate("() => { const b = document.getElementById('callEnd'); if (b && !b.hidden) b.click(); else document.getElementById('callDecline').click(); }")
    pg4.wait_for_timeout(1200)
    ok(pg4.locator('#callOv[hidden]').count() == 1, '통화를 끝으면 화면이 닫힌다', '')

    # D10. 다이어리·주기 탭 기본 동작
    pg4.click('.nav button[data-tab="diary"]')
    pg4.wait_for_timeout(800)
    ok(pg4.eval_on_selector_all('#dyCalGrid > *', 'e => e.length') >= 28, '다이어리 달력이 그려진다', '')
    pg4.click('#dyPlanAdd')
    pg4.wait_for_selector('#sheet.on', timeout=6000)
    pg4.wait_for_timeout(500)
    ovp = overflow_report(pg4, ['#sheet', '#sheetBody', '#sheetBody .f', '#sheetBody .time-row, #sheetBody .row'])
    ok(len(ovp) == 0, '약속 추가 시트 가로 넘침 0', ovp)
    pg4.fill('#sheetBody input[placeholder^="예: 경주"]', '크로스체크 약속')
    pg4.evaluate("() => document.querySelector('#sheetBody .acts .ok').click()")
    pg4.wait_for_timeout(2200)
    ok('크로스체크 약속' in pg4.inner_text('#dyPlanList'), '약속이 저장·표시된다', '')
    pg4.evaluate("() => { const b = document.getElementById('dyDiaryWrite'); if (b) b.click(); }")
    pg4.wait_for_selector('#sheet.on', timeout=6000)
    pg4.wait_for_timeout(500)
    ovw = overflow_report(pg4, ['#sheet', '#sheetBody', '#sheetBody .f'])
    ok(len(ovw) == 0, '일기 쓰기 시트 가로 넘침 0', ovw)
    pg4.screenshot(path=SHOTS + '/390-diary-sheet.png')
    close_sheet(pg4)
    pg4.click('.nav button[data-tab="cycle"]')
    pg4.wait_for_timeout(800)
    cells = pg4.eval_on_selector_all('#calGrid > *', 'e => e.length')
    ok(cells >= 28, '주기 달력이 그려진다 (%d칸)' % cells, cells)
    ovc = overflow_report(pg4, ['#v-cycle', '.cal-card', '.cyc-settings'])
    ok(len(ovc) == 0, '주기 탭 가로 넘침 0', ovc)

    pg4.screenshot(path=SHOTS + '/390-final.png')
    ctx3.close()

    # ══════════════ E. 긴 글 스트레스 (320×568) ══════════════
    print('\n══════ E. 긴 글 (320×568) ══════')
    ctx5 = br.new_context(viewport={'width': 320, 'height': 568}, device_scale_factor=2,
                          is_mobile=True, has_touch=True, service_workers='block',
                          user_agent=('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
                                      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'))
    pg5 = ctx5.new_page()
    pg5.on('console', lambda m: errors.append('console: ' + m.text) if m.type == 'error' else None)
    pg5.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    pg5.goto(URL)
    pg5.wait_for_selector('#views:not([hidden])', timeout=30000)
    pg5.wait_for_timeout(1500)
    LONG = '아주길고띄어쓰기없는한국어문장을계속이어서보내면말풍선이화면밖으로넘치는지확인하는테스트입니다정말로길게' * 2
    LONG_URL = 'https://example.com/' + ('a' * 90)

    pg5.click('.nav button[data-tab="chat"]')
    pg5.wait_for_timeout(700)
    pg5.fill('#chatInput', LONG)
    pg5.wait_for_timeout(500)
    ov_sp = overflow_report(pg5, ['#spellChip', '.chat-input', '#v-chat', '#chatList'])
    ok(len(ov_sp) == 0, '긴 문장의 맞춤법 칩·입력줄이 넘치지 않는다', ov_sp)
    pg5.click('#chatSend')
    pg5.wait_for_timeout(1800)
    pg5.fill('#chatInput', LONG_URL)
    pg5.click('#chatSend')
    pg5.wait_for_timeout(1800)
    geo = pg5.evaluate("""() => {
      const vs = window.innerWidth;
      const bad = [...document.querySelectorAll('#chatList .bubble')].filter(function (b) {
        const r = b.getBoundingClientRect(); return r.right > vs + 1 || r.left < -1;
      }).map(function (b) { return { w: Math.round(b.getBoundingClientRect().width),
                                      t: (b.textContent || '').slice(0, 20) }; });
      return { bad: bad, n: document.querySelectorAll('#chatList .bubble').length,
               sw: document.getElementById('chatList').scrollWidth,
               cw: document.getElementById('chatList').clientWidth };
    }""")
    ok(len(geo['bad']) == 0 and geo['sw'] <= geo['cw'] + 1,
       '긴 톡·URL 말풍선이 화면 안에 들어온다 (%d개 말풍선)' % geo['n'], geo)
    pg5.screenshot(path=SHOTS + '/320-long-chat.png')

    pg5.click('.nav button[data-tab="home"]')
    pg5.wait_for_timeout(700)
    pg5.fill('#bucketInput', LONG[:60])
    pg5.click('#bucketAddBtn')
    pg5.wait_for_timeout(1600)
    ovb = overflow_report(pg5, ['#bucketList', '#v-home'])
    ok(len(ovb) == 0, '긴 버킷리스트 항목이 넘치지 않는다', ovb)

    pg5.click('.nav button[data-tab="diary"]')
    pg5.wait_for_timeout(700)
    pg5.click('#dyPlanAdd')
    pg5.wait_for_selector('#sheet.on', timeout=6000)
    pg5.wait_for_timeout(500)
    pg5.fill('#sheetBody input[placeholder^="예: 경주"]', LONG[:50])
    pg5.evaluate("() => document.querySelector('#sheetBody .acts .ok').click()")
    pg5.wait_for_timeout(2200)
    ovpl = overflow_report(pg5, ['#dyPlanList', '#v-diary'])
    ok(len(ovpl) == 0, '긴 약속 제목이 넘치지 않는다', ovpl)
    pg5.screenshot(path=SHOTS + '/320-long-diary.png')

    pg5.click('.nav button[data-tab="feed"]')
    pg5.wait_for_timeout(900)
    if pg5.locator('#feedList .post .cin input').count():
        pg5.fill('#feedList .post .cin input', LONG[:40])
        pg5.evaluate("() => { const b = document.querySelector('#feedList .post .cin button'); if (b) b.click(); }")
        pg5.wait_for_timeout(2000)
        ovf = overflow_report(pg5, ['#feedList', '#v-feed'])
        ok(len(ovf) == 0, '긴 댓글이 넘치지 않는다', ovf)
    ok(len(errors) == 0, '긴 글 점검 중 콘솔·페이지 에러 0', errors[-3:])
    ctx5.close()
    br.close()

wipe_room(ROOM)

print('\n══════ 결과 ══════')
print('콘솔·페이지 에러:', errors if errors else '0건')
if errors:
    fails.append('콘솔 에러 %d건' % len(errors))
print('%s — 실패 %d건' % ('✅ 통과' if not fails else '❌ 실패', len(fails)))
for f in fails:
    print('  -', f)
sys.exit(1 if fails else 0)
