# -*- coding: utf-8 -*-
"""v55 배포 전 점검 (390×844) — 지도 확대/이동 · 커플 스티커 · 배지 회귀.

로컬 http://localhost:8921 (couple-date-web) 을 열어서
  · 지도 1x 한 화면 핏(v54 회귀) / + 확대 / 1x 복귀 / 확대 후 핀 톡 / 드래그·핀치
  · 톡 이모티콘 트레이의 「토끼 & 흑곰」 12종 + 실제 전송(DB 저장)
  · 콘솔 에러 0건
을 확인한다. 테스트 방(v55check)은 끝나면 지운다.
"""
import json
import os
import sys
import urllib.request

os.environ['LD_LIBRARY_PATH'] = ('/workspace/.local/chromelibs-root/usr/lib/x86_64-linux-gnu:'
                                 '/workspace/.local/chromelibs-root/lib/x86_64-linux-gnu')
from playwright.sync_api import sync_playwright

BASE = 'http://localhost:8921/index.html'

# 테스트용 정적 서버 (이 폴더를 그대로 내보낸다) — 프로세스가 남지 않게 스레드로 띄운다
import functools
import threading
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
class _Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


_handler = functools.partial(_Quiet, directory=_ROOT)
_srv = ThreadingHTTPServer(('127.0.0.1', 8921), _handler)
_srv.daemon_threads = True
threading.Thread(target=_srv.serve_forever, daemon=True).start()
ROOM = 'v55check'
PIN = '1234'
SB = 'https://njydvqnzdfuecffandoj.supabase.co'
KEY = ('eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Im5qeWR2cW56ZGZ1ZWNmZmFuZG9q'
       'Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTcyMjU5MzksImV4cCI6MjExMjgwMTkzOX0.'
       'FPFg3Aa5L7PxBHAjquo_qsVbaenABv91PKgBZBHADwE')
SHOTS = '/workspace/tmp/v55shots'
os.makedirs(SHOTS, exist_ok=True)

fails, notes = [], []


def ok(cond, label, extra=''):
    if cond:
        print('  ✅', label)
    else:
        fails.append(label + ((' — ' + str(extra)) if extra != '' else ''))
        print('  ❌', label, extra)


def rest(method, path, body=None, extra=None):
    hdr = {'apikey': KEY, 'Authorization': 'Bearer ' + KEY, 'Content-Type': 'application/json',
           'Prefer': 'return=representation'}
    if extra:
        hdr.update(extra)
    req = urllib.request.Request(SB + '/rest/v1/' + path, method=method,
                                 data=(json.dumps(body).encode() if body is not None else None), headers=hdr)
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read().decode()
        return r.status, (json.loads(raw) if raw else None)


TABLES = ['couple_messages', 'couple_map', 'couple_comments', 'couple_diaries', 'couple_plans',
          'couple_bucket', 'couple_feed', 'couple_push_subs', 'couple_rooms']


def wipe_room(code):
    out = {}
    for tbl in TABLES:
        try:
            st, rows = rest('DELETE', tbl + '?room_code=eq.' + code)
            out[tbl] = (st, len(rows or []))
        except Exception as e:
            out[tbl] = ('ERR', str(e)[:100])
    return out


print('사전 정리:', json.dumps(wipe_room(ROOM), ensure_ascii=False))

errors = []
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

    # ── 테스트 방 만들기 ──────────────────────────────────────────────
    pg.click('#btnCreate')
    pg.wait_for_selector('#sheet.on')
    fields = pg.locator('#sheetBody .f input')
    fields.nth(0).fill(ROOM)
    fields.nth(1).fill(PIN)
    fields.nth(2).fill('유진')
    fields.nth(3).fill('은지')
    pg.click('#sheetBody .acts .ok')
    try:
        pg.wait_for_selector('#views:not([hidden])', timeout=25000)
    except Exception:
        print('  방 만들기 실패 — gateErr:', repr(pg.text_content('#gateErr')),
              'toast:', repr(pg.text_content('#toast')),
              'sheet:', repr((pg.text_content('#sheetBody') or '')[:200]))
        raise
    pg.wait_for_timeout(1200)

    # ── 지도 탭 ────────────────────────────────────────────────────
    print('\n[1] 지도 1x 한 화면 핏 (v54 회귀)')
    pg.click('.nav button[data-tab="map"]')
    pg.wait_for_timeout(700)
    fit = pg.evaluate("""() => {
      const v = document.querySelector('#v-map');
      const wrap = document.querySelector('.map-stage .map-wrap');
      const wr = wrap.getBoundingClientRect();
      const jeju = document.querySelector('#koreaSvg .city[data-id="jeju"] .halo').getBoundingClientRect();
      const seorip = document.querySelector('#koreaSvg .city[data-id="jeju"] .lbl').getBoundingClientRect();
      const svg = document.querySelector('#koreaSvg');
      const st = getComputedStyle(svg).transform;
      return {
        viewScroll: v.scrollHeight - v.clientHeight,
        docScroll: document.documentElement.scrollHeight - document.documentElement.clientHeight,
        scrollY: window.scrollY,
        wrap: {x: wr.x, y: wr.y, w: wr.width, h: wr.height},
        jeju: {x: jeju.x, y: jeju.y, w: jeju.width, h: jeju.height},
        seorip: {bottom: seorip.bottom, right: seorip.right},
        transform: st,
        zoomAttr: document.querySelector('.map-stage').getAttribute('data-zoom'),
        zoomState: window.__mapZoom(),
        resetHidden: document.getElementById('mapZoomReset').hidden,
        outDisabled: document.getElementById('mapZoomOut').disabled
      };
    }""")
    notes.append(('fit', fit))
    ok(fit['viewScroll'] <= 0, '지도 탭이 스크롤 없이 한 화면에 들어온다', fit['viewScroll'])
    ok(fit['scrollY'] == 0, '문서 스크롤 0', fit['scrollY'])
    ok(fit['jeju']['y'] + fit['jeju']['h'] <= fit['wrap']['y'] + fit['wrap']['h'] + 0.5,
       '제주 핀이 지도 칸 안에 다 보인다',
       (fit['jeju'], fit['wrap']))
    ok(fit['jeju']['x'] - fit['wrap']['x'] > 8, '제주 핀이 왼쪽 밖으로 잘리지 않는다')
    ok(fit['transform'] in ('none', 'matrix(1, 0, 0, 1, 0, 0)'), '1x 에서 SVG 변형 없음', fit['transform'])
    ok(abs(fit['zoomState']['z'] - 1) < 0.001, '1x 배율', fit['zoomState'])
    ok(fit['resetHidden'] is True, '1x 일 때 1x 버튼 숨김')
    ok(fit['outDisabled'] is True, '1x 일 때 − 버튼 비활성')
    pg.screenshot(path=SHOTS + '/01-map-1x.png')

    print('\n[2] + 확대 / 1x 복귀')
    lbl0 = pg.evaluate("() => document.querySelector('#koreaSvg .city[data-id=seoul] .lbl').getBoundingClientRect().width")
    pg.click('#mapZoomIn')
    pg.wait_for_timeout(250)
    z1 = pg.evaluate('window.__mapZoom()')
    pg.click('#mapZoomIn')
    pg.wait_for_timeout(250)
    z2 = pg.evaluate('window.__mapZoom()')
    lbl1 = pg.evaluate("() => document.querySelector('#koreaSvg .city[data-id=seoul] .lbl').getBoundingClientRect().width")
    ok(z1['z'] > 1.3 and z2['z'] > z1['z'], '+ 로 배율이 커진다', (z1, z2))
    ok(lbl1 > lbl0 * 1.25, '도시 이름 글씨가 실제로 커진다', (lbl0, lbl1))
    ok(pg.evaluate("() => document.getElementById('mapZoomReset').hidden") is False, '확대하면 1x 버튼이 나타난다')
    pg.screenshot(path=SHOTS + '/02-map-zoom2.png')
    pg.click('#mapZoomReset')
    pg.wait_for_timeout(250)
    z3 = pg.evaluate('window.__mapZoom()')
    ok(abs(z3['z'] - 1) < 0.001 and abs(z3['x']) < 0.6 and abs(z3['y']) < 0.6, '1x 누르면 즉시 원래 크기로', z3)
    ok(pg.evaluate("() => document.getElementById('mapZoomReset').hidden") is True, '1x 복귀 후 버튼 숨김')

    print('\n[3] 두 손가락 핀치')
    wrap = pg.evaluate("() => { const r = document.querySelector('.map-stage .map-wrap').getBoundingClientRect();"
                       " return {x: r.x, y: r.y, w: r.width, h: r.height}; }")
    cx, cy = wrap['x'] + wrap['w'] / 2, wrap['y'] + wrap['h'] / 2
    cdp = ctx.new_cdp_session(pg)
    cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart',
                                          'touchPoints': [{'x': cx - 20, 'y': cy, 'id': 1},
                                                          {'x': cx + 20, 'y': cy, 'id': 2}]})
    for i in range(1, 7):
        d = 20 + i * 14
        cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove',
                                              'touchPoints': [{'x': cx - d, 'y': cy, 'id': 1},
                                                              {'x': cx + d, 'y': cy, 'id': 2}]})
        pg.wait_for_timeout(40)
    cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
    pg.wait_for_timeout(300)
    zp = pg.evaluate('window.__mapZoom()')
    ok(zp['z'] > 1.8, '두 손가락을 벌리면 확대된다', zp)
    ok(pg.evaluate("() => document.getElementById('sheet').classList.contains('on')") is False,
       '핀치 중에는 도시 시트가 열리지 않는다')
    pg.screenshot(path=SHOTS + '/03-map-pinch.png')

    print('\n[4] 확대 상태에서 도시 핀 톡 → 상세 시트')
    pg.click('#mapZoomReset')
    pg.wait_for_timeout(250)
    pg.click('#mapZoomIn')
    pg.wait_for_timeout(200)
    pg.click('#mapZoomIn')
    pg.wait_for_timeout(300)
    # 확대한 화면 안에 들어와 있는 도시 하나를 찾아 그 핀을 톡 친다
    target = pg.evaluate("""() => {
      const wr = document.querySelector('.map-stage .map-wrap').getBoundingClientRect();
      const list = Array.from(document.querySelectorAll('#koreaSvg .city'));
      for (const g of list) {
        const r = g.querySelector('.halo').getBoundingClientRect();
        const cx = r.x + r.width / 2, cy = r.y + r.height / 2;
        if (cx > wr.x + 14 && cx < wr.x + wr.width - 14 && cy > wr.y + 14 && cy < wr.y + wr.height - 14) {
          return {id: g.getAttribute('data-id'), name: (g.querySelector('.lbl').textContent || '').trim(),
                  x: cx, y: cy};
        }
      }
      return null;
    }""")
    ok(target is not None, '확대한 화면 안에 도시 핀이 있다', target)
    pg.screenshot(path=SHOTS + '/04a-zoom-pin.png')
    if target:
        # v54 규칙: 첫 톡 = 자석 꽂기, 다시 톡 = 상세 시트
        pg.mouse.click(target['x'], target['y'])
        pg.wait_for_timeout(900)
        pinned = pg.evaluate(
            "(id) => Array.from(document.querySelectorAll('#koreaSvg .city.visited'))"
            ".some(function (g) { return g.getAttribute('data-id') === id; })",
            target['id'])
        ok(pinned, '확대 상태에서 핀을 톡 치면 자석이 꽂힌다', target['id'])
        pg.mouse.click(target['x'], target['y'])
        pg.wait_for_timeout(900)
        sheet_on = pg.evaluate("() => document.getElementById('sheet').classList.contains('on')")
        sheet_txt = pg.text_content('#sheetBody') or ''
        ok(sheet_on, '확대 상태에서도 도시 핀이 눌린다')
        ok(target['name'][:2] in sheet_txt, '핀을 누른 도시의 상세 시트가 열린다', (target, sheet_txt[:80]))
        pg.screenshot(path=SHOTS + '/04-city-sheet.png')
        if sheet_on:
            pg.click('#sheetClose')
            pg.wait_for_timeout(450)
        zoomed = pg.evaluate('window.__mapZoom()')
        ok(zoomed['z'] > 1.3, '시트를 닫아도 확대 상태가 유지된다', zoomed)

    print('\n[5] 확대 상태 한 손가락 드래그(팬) — 핀 톡으로 오작동하지 않음')
    pg.evaluate("() => { const s=document.querySelector('#sheet'); if (s.classList.contains('on')) document.getElementById('sheetClose').click(); }")
    pg.wait_for_timeout(350)
    before = pg.evaluate('window.__mapZoom()')
    sx, sy = cx, cy + 90
    pg.mouse.move(sx, sy)
    pg.mouse.down()
    for i in range(1, 9):
        pg.mouse.move(sx + i * 6, sy - i * 7)
        pg.wait_for_timeout(25)
    pg.mouse.up()
    pg.wait_for_timeout(350)
    after = pg.evaluate('window.__mapZoom()')
    ok(abs(after['x'] - before['x']) > 8 or abs(after['y'] - before['y']) > 8, '드래그로 지도가 움직인다', (before, after))
    ok(pg.evaluate("() => document.getElementById('sheet').classList.contains('on')") is False,
       '드래그로는 도시 시트가 열리지 않는다')
    # 지도가 빈 화면으로 흘러가지 않았는지 — 지도 사각형이 화면을 덮고 있는지
    cover = pg.evaluate("""() => {
      const wrap = document.querySelector('.map-stage .map-wrap');
      const wr = wrap.getBoundingClientRect();
      const svg = document.querySelector('#koreaSvg');
      const vb = svg.viewBox.baseVal, sr = svg.getBoundingClientRect();
      const s = Math.min(sr.width / vb.width, sr.height / vb.height);
      const left = sr.x + (sr.width - vb.width * s) / 2;
      const top = sr.y + (sr.height - vb.height * s) / 2;
      return {left: left - wr.x, top: top - wr.y, right: left + vb.width * s - wr.x, bottom: top + vb.height * s - wr.y,
              w: wr.width, h: wr.height};
    }""")
    ok(cover['left'] <= 1 and cover['top'] <= 1 and cover['right'] >= cover['w'] - 1 and cover['bottom'] >= cover['h'] - 1,
       '확대·드래그 후에도 지도가 빈 화면으로 흘러가지 않는다', cover)
    pg.screenshot(path=SHOTS + '/05-map-drag.png')
    pg.click('#mapZoomReset')
    pg.wait_for_timeout(300)

    # ── 톡 이모티콘 ────────────────────────────────────────────────
    print('\n[6] 톡 이모티콘 트레이 — 토끼 & 흑곰 스티커')
    pg.click('.nav button[data-tab="chat"]')
    pg.wait_for_timeout(600)
    pg.click('#stickerBtn')
    pg.wait_for_timeout(500)
    tray = pg.evaluate("""() => {
      const t = document.getElementById('stickerTray');
      const btns = Array.from(t.querySelectorAll('button'));
      const sep = t.querySelector('.tray-sep');
      return {hidden: t.hidden, count: btns.length, sep: sep ? sep.textContent : '',
              first: btns.slice(0, 3).map(b => b.getAttribute('aria-label')),
              firstHasSvg: btns[0] ? !!btns[0].querySelector('svg') : false,
              svgCount: Object.keys(window.STICKER_SVG).length};
    }""")
    ok(tray['hidden'] is False, '이모티콘 트레이가 열린다')
    ok(tray['count'] >= 36, '스티커가 36종(기존 24 + 커플 12)', tray['count'])
    ok('토끼' in tray['sep'] and '흑곰' in tray['sep'], '새 팩 이름표가 있다', tray['sep'])
    ok(tray['firstHasSvg'], '커플 스티커가 SVG 로 그려진다')
    ok(tray['first'][0] == '🐻 사랑해', '첫 스티커가 「사랑해」', tray['first'])
    pg.screenshot(path=SHOTS + '/06-sticker-tray.png')

    before_ids = pg.evaluate("() => Array.from(document.querySelectorAll('.msg')).map(m => m.dataset.mid)")
    pg.click('#stickerTray button:nth-of-type(1)')   # 트레이의 이름표(div) 다음 첫 버튼
    pg.wait_for_timeout(1500)
    sent = pg.evaluate("""() => {
      const msgs = Array.from(document.querySelectorAll('.msg.me .bubble.sticker'));
      if (!msgs.length) return null;
      const b = msgs[msgs.length - 1];
      const svg = b.querySelector('svg');
      const r = svg ? svg.getBoundingClientRect() : null;
      return {svgW: r ? Math.round(r.width) : 0, text: b.textContent.trim().slice(0, 10)};
    }""")
    ok(sent is not None, '커플 스티커가 내 말풍선으로 붙는다', sent)
    if sent:
        ok(sent['svgW'] >= 100, '말풍선 안에서 큰 스티커(112px)로 보인다', sent)
        ok('사랑해' in sent['text'], '보낸 스티커가 「사랑해」', sent['text'])
    pg.screenshot(path=SHOTS + '/07-sticker-sent.png')

    # 상대 화면(같은 방, me=b)에서도 같은 스티커가 보이는지 — 새 탭으로 확인
    print('\n[7] 상대 화면에서도 같은 스티커로 보인다')
    pg2 = ctx.new_page()
    pg2.on('console', lambda m: errors.append('console(b): ' + m.text) if m.type == 'error' else None)
    pg2.on('pageerror', lambda e: errors.append('pageerror(b): ' + str(e)))
    pg2.goto(BASE + '?room=' + ROOM + '&pin=' + PIN + '&me=b')
    pg2.wait_for_selector('#views:not([hidden])', timeout=25000)
    pg2.wait_for_timeout(1800)
    partner = pg2.evaluate("""() => {
      const msgs = Array.from(document.querySelectorAll('.msg .bubble.sticker'));
      if (!msgs.length) return null;
      const b = msgs[msgs.length - 1];
      return {text: b.textContent.trim().slice(0, 10), svg: !!b.querySelector('svg'),
              id: (b.closest('.msg').dataset.mid || '')};
    }""")
    ok(partner is not None and partner['svg'] and '사랑해' in (partner['text'] or ''),
       '은지 화면에도 같은 커플 스티커가 그려진다', partner)
    pg2.close()

    # ── 배지 회귀 ──────────────────────────────────────────────────
    print('\n[8] 배지 회귀 (v54)')
    badge = pg.evaluate("""() => ({
      nav: typeof navigator.setAppBadge,
      clr: typeof navigator.clearAppBadge,
      sw: !!navigator.serviceWorker
    })""")
    notes.append(('badge env', badge))
    ok(pg.evaluate("() => typeof window.__mapZoom === 'function'"), '지도 확대 훅이 살아 있다')
    ok(pg.evaluate("() => Object.keys(window.STICKER_SVG).length") == 36, '스티커 사전 36종')

    # ── 정리: 테스트 방 삭제 ────────────────────────────────────────
    print('\n[9] 테스트 방 정리')
    ctx.close()
    b.close()


deleted = {}
for tbl in ['couple_messages', 'couple_map', 'couple_comments', 'couple_diaries', 'couple_plans',
            'couple_bucket', 'couple_feed', 'couple_push_subs', 'couple_rooms']:
    try:
        st, rows = rest('DELETE', tbl + '?room_code=eq.' + ROOM)
        deleted[tbl] = (st, len(rows or []))
    except Exception as e:                     # 테이블이 없거나 권한 없음 → 기록만
        deleted[tbl] = ('ERR', str(e)[:120])
print(json.dumps(deleted, ensure_ascii=False, indent=1))
st, rows = rest('GET', 'couple_rooms?select=room_code')
left = [r['room_code'] for r in (rows or [])]
ok(ROOM not in left, '테스트 방이 지워졌다', left)
ok('토끼와흑곰' in left, '실제 방 데이터는 그대로 있다', left)
ok(not any('v55' in c for c in left), '테스트 방 찌꺼기 없음', left)

print('\n=== 콘솔 에러', len(errors), '건 ===')
for e in errors[:12]:
    print('  ', e)
print('\n실패', len(fails), '건')
for f in fails:
    print(' ❌', f)
_srv.shutdown()
sys.exit(1 if (fails or errors) else 0)
