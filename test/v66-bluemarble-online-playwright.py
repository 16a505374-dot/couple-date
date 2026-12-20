# -*- coding: utf-8 -*-
"""v66 「📱 각자 폰으로 실시간 같이 하기」 커플 부루마불 2폰 대전 점검 — 실브라우저 · 실제 Supabase Realtime.

  브라우저 컨텍스트 2개(유진 me=a 창 + 은지 me=b 창)를 동시에 열어, 테스트용 임시 방에서 확인한다.
  A. 메뉴 — 모드 3개(한 폰 · 📱 2폰 실시간 · AI) · 상대 온라인 배지(Presence 🟢/⏳)
  B. 온라인 로비 → 한쪽이 「새 게임 시작」 → 상대 창이 같은 판에 자동 합류
  C. 내 차례에만 굴리기 — 상대 차례엔 단추 잠김 · "🐻 유진님 차례예요..." 안내 · 상대 폰에선 굴러가지 않음
  D. 주사위·이동·황금열쇠 팝업·로그·지갑이 상대 화면에 실시간 미러링 (주사위 애니메이션 포함)
  E. 땅 매입(단계 선택 팝업 미러 → 소유 칸 색·배지·토스트·자금 동기화)
  F. 상대 여행지 통행료 + 💞 애정 미션 팝업 미러
  G. 🔥 MAX RAGE 꾹 누르기 — 상대 폰에도 폭발 연출 + 보너스 +2칸
  H. 🚄 KTX 환승역 → 👑 설악산 공룡능선 국내 황금 여행지 매입 미러
  I. 새로고침 후 이어하기(localStorage 백업 + sync_request → sync_state)
  J. 은지 차례 → 공룡능선 통행료 미러, 그만두기(bye) 토스트
  K. 게임 중 DB 쓰기 0 (「💬 톡에 공유」를 누를 때만 couple_messages 1건)
  L. 320×568 좁은 화면 가로 넘침 0 · JS 콘솔 오류 0
  L0. 100% 국내 여행지 28칸(해외 0건 · 국내 황금 2곳 · ⛈️ 기상 악화 · 🚄 KTX 환승역) · 기존 모드(한 폰 · AI) 그대로
  L2. 🧪 혼자 테스트 방(solo-) — 온라인 모드 잠금 안내 · UI 유지
  M. 유진님·은지님 실제 방(토끼와흑곰)·couple-review 데이터 변화 0 · 테스트 방 정리
"""
import atexit
import functools
import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

os.environ['LD_LIBRARY_PATH'] = ('/workspace/.local/chromelibs-root/usr/lib/x86_64-linux-gnu:'
                                 '/workspace/.local/chromelibs-root/lib/x86_64-linux-gnu')
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8946
BASE = os.environ.get('CD_BASE', 'http://127.0.0.1:%d/index.html' % PORT)   # CD_BASE 로 배포본(GitHub Pages)에도 같은 점검을 돌릴 수 있다
SHOTS = '/workspace/tmp/v66shots'
DL = '/workspace/downloads'
os.makedirs(SHOTS, exist_ok=True)

SB = 'https://njydvqnzdfuecffandoj.supabase.co'
KEY = ('eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Im5qeWR2cW56ZGZ1ZWNmZmFuZG9q'
       'Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTcyMjU5MzksImV4cCI6MjExMjgwMTkzOX0.'
       'FPFg3Aa5L7PxBHAjquo_qsVbaenABv91PKgBZBHADwE')
HDR = {'apikey': KEY, 'Authorization': 'Bearer ' + KEY, 'Content-Type': 'application/json'}
TABLES = ['couple_messages', 'couple_map', 'couple_comments', 'couple_diaries', 'couple_plans',
          'couple_bucket', 'couple_feed', 'couple_push_subs', 'couple_rooms']
fails = []
passes = [0]
created = []


class _Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


_srv = ThreadingHTTPServer(('127.0.0.1', PORT), functools.partial(_Quiet, directory=ROOT))
_srv.daemon_threads = True
threading.Thread(target=_srv.serve_forever, daemon=True).start()


def ok(cond, label, extra=''):
    if cond:
        passes[0] += 1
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


@atexit.register
def _cleanup():
    for c in list(created):
        wipe_room(c)


def snapshot_room(code):
    q = urllib.parse.quote(code)
    row = rest('/couple_rooms?select=*&room_code=eq.' + q)
    counts = {}
    for t in TABLES:
        if t == 'couple_rooms':
            continue
        r = rest('/' + t + '?select=room_code&room_code=eq.' + q)
        counts[t] = len(r or [])
    return json.dumps({'row': row, 'counts': counts}, sort_keys=True, ensure_ascii=False)


def make_room(prefix, pin, na, nb):
    code = prefix + '%06d' % (int(time.time() * 1000) % 1000000)
    rest('/couple_rooms', 'POST', {'room_code': code, 'pin': pin, 'nick_a': na, 'nick_b': nb,
                                   'start_date': '2026-12-20', 'last_period': '', 'cycle_len': 28, 'period_len': 5},
         prefer='return=minimal')
    created.append(code)
    return code


def st(pg):
    return pg.evaluate("() => window.__bmState()")


def modal_info(pg):
    return pg.evaluate("""() => { const m = document.getElementById('bmModal');
      if (!m || !m.classList.contains('on')) return null;
      const q = function (s) { const e = m.querySelector(s); return e ? e.innerText : ''; };
      return { title: q('h4'), text: q('.bm-mbody'),
               btns: [...m.querySelectorAll('[data-bm-pick]')].map(b => ({ i: b.getAttribute('data-bm-pick'), t: b.innerText.trim(), cls: b.className })) }; }""")


def norm(s):
    return re.sub(r'\s+', ' ', (s or '')).strip()


def wait_until(fn, timeout=4000, step=80):
    end = time.time() + timeout / 1000.0
    while time.time() < end:
        v = fn()
        if v:
            return v
        time.sleep(step / 1000.0)
    return None


def wait_modal(pg, timeout=14000, want=None):
    end = time.time() + timeout / 1000.0
    while time.time() < end:
        m = modal_info(pg)
        if m and (want is None or want(m)):
            return m
        time.sleep(0.09)
    return None


def click_pick(pg, idx=0):
    pg.evaluate("(i) => { const b = document.querySelector('#bmModal [data-bm-pick=\\\"' + i + '\\\"]'); if (b) b.click(); }", idx)


def wait_turn(pg, turn, timeout=14000):
    end = time.time() + timeout / 1000.0
    s = st(pg)
    while time.time() < end:
        s = st(pg)
        if (not s['busy']) and (not s['over']) and s['turn'] == turn and modal_info(pg) is None:
            return s
        time.sleep(0.1)
    return s


def roll_box(pg):
    box = pg.locator('#bmRoll').bounding_box()
    return box['x'] + box['width'] / 2.0, box['y'] + box['height'] / 2.0


def do_roll(pg, d1, d2, hold_ms=90, max_rage=False):
    pg.evaluate("([a, b]) => window.__bmForceDice(a, b)", [d1, d2])
    cx, cy = roll_box(pg)
    pg.mouse.move(cx, cy)
    pg.mouse.down()
    pg.wait_for_timeout(1350 if max_rage else hold_ms)
    pg.mouse.up()


def overflow(pg, ids=('bmOv', 'bmBody', 'bmBoard')):
    r = pg.evaluate("""(ids) => { const g = id => { const e = document.getElementById(id); return e ? [e.scrollWidth, e.clientWidth] : null; };
      const o = { doc: document.documentElement.scrollWidth - innerWidth,
                  app: (function () { const a = document.getElementById('app'); return a ? a.scrollWidth - a.clientWidth : 0; })() };
      ids.forEach(k => { o[k] = g(k); });
      return o; }""", list(ids))
    bad = (r['doc'] > 1 or r['app'] > 1)
    for k in ids:
        if r.get(k) and r[k][0] > r[k][1] + 1:
            bad = True
    return bad, r


BEFORE_MAIN = snapshot_room('토끼와흑곰')
BEFORE_REVIEW = snapshot_room('couple-review')

errors = []
writes = []
reqs = []

with sync_playwright() as p:
    br = p.chromium.launch(args=['--disable-dev-shm-usage', '--mute-audio'])

    code = make_room('bm66', '7743', '유진 🐻', '은지 🐰')
    print('임시 방:', code)

    def mk(me, w=390, h=844, tag=''):
        ctx = br.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2,
                             is_mobile=True, has_touch=True, service_workers='block')
        pg = ctx.new_page()

        def _on_req(r):
            u = r.url
            if 'supabase.co/rest/v1' in u or 'supabase.co/functions/v1' in u:
                reqs.append({'m': r.method, 'u': u, 'b': r.post_data or ''})
                if r.method in ('POST', 'PATCH', 'PUT', 'DELETE'):
                    writes.append({'m': r.method, 'u': u, 'b': r.post_data or ''})
        pg.on('request', _on_req)
        pg.on('console', lambda m: errors.append(tag + ' console: ' + m.text) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: errors.append(tag + ' pageerror: ' + str(e)))
        return ctx, pg

    def enter_bm(pg, me):
        pg.goto(BASE + '?room=' + code + '&pin=7743&me=' + me)
        pg.wait_for_selector('#views:not([hidden])', timeout=30000)
        pg.wait_for_timeout(2200)
        pg.evaluate("() => document.querySelector('#gameCard .mini-card.game').click()")
        pg.wait_for_timeout(700)
        pg.click('#gameSwitch button[data-gm="bm"]')
        pg.wait_for_timeout(500)

    ctxA, A = mk('a', tag='A')
    ctxB, B = mk('b', tag='B')
    enter_bm(A, 'a')
    enter_bm(B, 'b')

    print('\nA. 메뉴 · Presence 상대 온라인 배지 (390×844)')
    wait_until(lambda: st(A)['on']['joined'] and st(B)['on']['joined'], 6000)
    wait_until(lambda: st(A)['on']['peerOnline'] and st(B)['on']['peerOnline'], 6000)
    sA, sB = st(A), st(B)
    ok(sA['on']['joined'] and sB['on']['joined'], '두 창 모두 bluemarble 실시간 채널에 접속')
    ok(sA['on']['peerOnline'] and sB['on']['peerOnline'], '두 창이 상대 온라인을 감지 (Presence)')
    ok(A.is_visible('[data-bm-mode="local"]') and A.is_visible('[data-bm-mode="online"]') and A.is_visible('[data-bm-mode="ai"]'),
       '모드 3개 — 한 폰 같이 하기 · 📱 각자 폰 실시간 · 🤖 AI 짝꿍')
    mt = norm(A.inner_text('[data-bm-mode="online"]'))
    ok('각자 폰으로 실시간 같이 하기' in mt and '🟢 은지님 접속 중' in mt, '유진 창 온라인 모드 카드에 「🟢 은지님 접속 중」', mt)
    mtB = norm(B.inner_text('[data-bm-mode="online"]'))
    ok('🟢 유진님 접속 중' in mtB, '은지 창 온라인 모드 카드에 「🟢 유진님 접속 중」', mtB)
    bad, r = overflow(A)
    ok(not bad, '390px 메뉴 가로 넘침 0', r)
    A.screenshot(path=SHOTS + '/390-a-menu-a.png')
    B.screenshot(path=SHOTS + '/390-a-menu-b.png')

    print('\nB. 온라인 로비 → 새 게임 시작 → 상대 자동 합류')
    A.click('[data-bm-mode="online"]')
    wait_until(lambda: st(A)['phase'] == 'lobby', 3000)
    ok(st(A)['phase'] == 'lobby' and st(A)['mode'] == 'online' and st(A)['on']['active'], '유진 창 → 온라인 로비(대기 화면)')
    lob = norm(A.inner_text('#bmBody'))
    ok('각자 폰으로 실시간 같이 하기' in lob and '🟢 은지님 접속 중' in lob and '새 게임 시작' in lob and '유진 vs 은지' in lob,
       '로비에 제목·접속 배지·유진 vs 은지·새 게임 시작', lob[:120])
    bad, r = overflow(A)
    ok(not bad, '390px 로비 가로 넘침 0', r)
    A.screenshot(path=SHOTS + '/390-b-lobby-a.png')
    B.click('[data-bm-mode="online"]')
    wait_until(lambda: st(B)['phase'] == 'lobby', 3000)
    ok(st(B)['phase'] == 'lobby', '은지 창도 온라인 로비')
    A.click('#bmOnlineStart')
    wait_until(lambda: st(A)['phase'] == 'play' and st(B)['phase'] == 'play' and st(B)['gid'] == st(A)['gid'], 5000)
    sA, sB = st(A), st(B)
    ok(sA['phase'] == 'play' and sA['mode'] == 'online' and sA['gid'] != '', '유진이 새 게임 시작 — phase play · mode online · gid', sA['gid'])
    ok(sB['phase'] == 'play' and sB['mode'] == 'online' and sB['gid'] == sA['gid'] and sB['rev'] == sA['rev'],
       '은지 창이 같은 판(gid·rev)에 자동 합류', (sA['gid'], sA['rev'], sB['gid'], sB['rev']))
    ok(sA['players'] == sB['players'], '양쪽 말·이름·자금이 같다', (sA['players'], sB['players']))
    ok(sA['turn'] == 0 and sA['on']['myTurn'] and not sB['on']['myTurn'], '유진(0) 차례 — 유진만 myTurn')

    print('\nC. 차례 잠금 — 유진 차례엔 유진만 굴리고, 은지 창은 잠김 + 안내')
    btnA = A.evaluate("() => { const b = document.getElementById('bmRoll'); return [b.disabled, b.textContent]; }")
    btnB = B.evaluate("() => { const b = document.getElementById('bmRoll'); return [b.disabled, b.textContent]; }")
    ok(btnA == [False, '🎲 주사위 굴리기'], '유진 창 주사위 단추 활성', btnA)
    ok(btnB[0] is True and '유진님 차례' in btnB[1], '은지 창 주사위 단추 잠김 — 「⏳ 🐻 유진님 차례...」', btnB)
    ok(B.inner_text('#bmTurnTxt') == '🐻 유진님 차례예요...', '은지 창 안내 「🐻 유진님 차례예요...」', B.inner_text('#bmTurnTxt'))
    ok(A.inner_text('#bmTurnTxt') == '🎲 🐻 유진님 차례예요!', '유진 창 안내 「🎲 🐻 유진님 차례예요!」', A.inner_text('#bmTurnTxt'))
    # 은지 창에서 강제로 눌러도 아무 일도 없다
    B.evaluate("() => window.__bmForceDice(1, 1)")
    cx, cy = roll_box(B)
    B.mouse.move(cx, cy); B.mouse.down(); B.wait_for_timeout(80); B.mouse.up()
    B.wait_for_timeout(500)
    ok(st(B)['turn'] == 0 and st(B)['dice'] == [1, 1] and not st(B)['busy'] and st(B)['log'] == st(A)['log'],
       '은지 창에서 주사위 단추를 눌러도 굴러가지 않는다 (차례 잠금)')
    B.screenshot(path=SHOTS + '/390-c-start-b-waiting.png')
    A.screenshot(path=SHOTS + '/390-c-start-a.png')

    print('\nD. 유진 굴림(1+2=3 → 여행 황금열쇠) — 은지 화면에 주사위·이동·팝업·로그·지갑 미러')
    do_roll(A, 1, 2)
    mirror = wait_until(lambda: st(B)['on']['mirrorDice'], 1500, 40)
    ok(bool(mirror), '은지 화면에 주사위 굴림 연출이 시작된다 (mirrorDice)')
    mid = B.evaluate("() => ({ roll: document.getElementById('bmDices').classList.contains('roll'), btn: document.getElementById('bmRoll').textContent })")
    ok(mid['roll'] or '또르르' in mid['btn'], '은지 화면 주사위가 또르르 도는 중', mid)
    mA = wait_modal(A)
    mB = wait_modal(B)
    ok(mA is not None and '여행 황금열쇠' in mA['title'], '유진 창 🗝️ 여행 황금열쇠 카드 팝업', mA and mA['title'])
    ok(mB is not None and mB['title'] == mA['title'] and norm(mB['text']) == norm(mA['text']),
       '은지 창에도 같은 황금열쇠 카드가 떴다', mB and mB['text'][:50])
    ok(len(mB['btns']) == 1 and mB['btns'][0]['t'] == '확인', '은지 창 카드 팝업은 읽기 전용(확인 1개)', mB and [b['t'] for b in mB['btns']])
    B.screenshot(path=SHOTS + '/390-d-card-b.png')
    click_pick(A, 0)
    sA = wait_turn(A, 1)
    sB = wait_until(lambda: (lambda s: s if (s['turn'] == 1 and not s['busy'] and modal_info(B) is None) else None)(st(B)), 4000)
    ok(bool(sB), '유진 확인 → 은지 창도 차례가 넘어왔다')
    sB = st(B); sA = st(A)
    ok(sA['players'][0]['pos'] == 3 and sB['players'][0]['pos'] == 3, '은지 창 🐰 말이 3칸(황금열쇠)으로 이동', (sA['players'][0]['pos'], sB['players'][0]['pos']))
    ok(sA['players'][0]['cash'] == sB['players'][0]['cash'] and sA['players'][0]['cash'] != 10000000,
       '황금열쇠 금액이 은지 창에도 반영', (sA['players'][0]['cash'], sB['players'][0]['cash']))
    ok(sB['log'][0] == sA['log'][0] and '여행 황금열쇠' in sB['log'][0], '은지 창 로그에 여행 황금열쇠 결과', sB['log'][0])
    ok(sB['on']['myTurn'] and B.evaluate("() => !document.getElementById('bmRoll').disabled"), '은지 차례 — 은지 창 주사위 단추 활성')
    ok(B.inner_text('#bmTurnTxt') == '🎲 🐰 은지님 차례예요!', '은지 창 안내 「🎲 🐰 은지님 차례예요!」', B.inner_text('#bmTurnTxt'))
    ok(B.evaluate("() => document.querySelector('[data-bm-cell=\\\"3\\\"]').classList.contains('here')"), '은지 보드 3번 칸에 말 위치 표시')
    btnA = A.evaluate("() => { const b = document.getElementById('bmRoll'); return [b.disabled, b.textContent]; }")
    ok(btnA[0] is True and '은지님 차례' in btnA[1] and A.inner_text('#bmTurnTxt') == '🐰 은지님 차례예요...',
       '유진 창은 잠기고 「🐰 은지님 차례예요...」 안내', btnA)

    print('\nE. 은지 굴림(1+5=6 → 진주 남강) · 매입(글램핑장 1단계) → 유진 화면 미러')
    do_roll(B, 1, 5)
    ok(bool(wait_until(lambda: st(A)['on']['mirrorDice'], 1500, 40)), '유진 화면에 은지의 주사위 굴림 연출')
    mA = wait_modal(A)
    mB = wait_modal(B)
    ok(mB is not None and '매입' in mB['title'] and '진주 남강' in mB['title'], '은지 창 🏷️ 진주 남강 매입 팝업', mB and mB['title'])
    ok(mA is not None and mA['title'] == mB['title'] and len(mA['btns']) == 1 and '고르는 중' in mA['text'],
       '유진 창에도 은지의 매입 선택 안내(읽기 전용)', mA and norm(mA['text'])[:60])
    B.evaluate("() => { const s = document.querySelector('#bmModal [data-bm-lv=\\\"1\\\"]'); if (s) s.click(); }")
    B.wait_for_timeout(250)
    ok(bool(wait_until(lambda: (modal_info(A) or {}).get('text', '').find('고르는 중') >= 0, 2000)), '유진 창 매입 안내 유지')
    click_pick(B, 0)
    sA = wait_turn(A, 0)
    sB = wait_until(lambda: (lambda s: s if (s['turn'] == 0 and not s['busy']) else None)(st(B)), 4000)
    sA, sB = st(A), st(B)
    ok(sA['owners'].get('6') == {'p': 1, 'lv': 1} and sB['owners'].get('6') == {'p': 1, 'lv': 1}, '유진·은지 양쪽 owners[6] = 은지 · 글램핑장(1단계)', (sA['owners'].get('6'), sB['owners'].get('6')))
    ok(sA['players'][1]['cash'] == sB['players'][1]['cash'] == 10000000 - 1305000, '은지 자금 1,305,000원 차감이 유진 창에도', (sA['players'][1]['cash'], sB['players'][1]['cash']))
    cell = A.evaluate("() => { const c = document.querySelector('[data-bm-cell=\\\"6\\\"]'); return { own: c.getAttribute('data-own'), cls: c.className, txt: c.innerText.replace(/\\s+/g,' ') }; }")
    ok(cell['own'] == '1' and 'own' in cell['cls'] and '🏕️' in cell['txt'] and '토끼' in cell['txt'], '유진 보드 6번 칸이 은지(토끼) 소유 색·글램핑장 배지로 바뀌었다', cell)
    toast_txt = A.evaluate("() => { const t = document.getElementById('toast'); return [t.classList.contains('on'), t.textContent]; }")
    ok(toast_txt[0] and '진주' in toast_txt[1], '유진 화면에 매입 토스트가 뜬다', toast_txt)
    ok(sB['log'][0] == sA['log'][0] and '진주 남강' in sA['log'][0], '양쪽 로그 동일 — 진주 남강 인수', sA['log'][0])
    ok(sA['turn'] == 0 and sA['on']['myTurn'] and not sB['on']['myTurn'], '턴이 유진에게 돌아왔다')
    ok(A.evaluate("() => !document.getElementById('bmRoll').disabled"), '유진 창 주사위 단추 다시 활성')
    A.screenshot(path=SHOTS + '/390-e-bought-a.png')
    B.screenshot(path=SHOTS + '/390-e-bought-b.png')

    print('\nF. 유진 굴림(1+2=3 → 은지의 진주 남강) · 통행료 + 💞 애정 미션 팝업 미러')
    do_roll(A, 1, 2)
    ok(bool(wait_until(lambda: st(B)['on']['mirrorDice'], 1500, 40)), '은지 화면에 유진의 주사위 굴림 연출')
    mA = wait_modal(A); mB = wait_modal(B)
    ok(mA is not None and '통행료' in mA['title'] and '애정 미션' in mA['text'], '유진 창 💸 통행료 + 💞 애정 미션 팝업', mA and mA['title'])
    ok(mB is not None and mB['title'] == mA['title'] and norm(mB['text']) == norm(mA['text']),
       '은지 창에도 같은 통행료·애정 미션 팝업', mB and norm(mB['text'])[:60])
    ok(len(mB['btns']) == 1 and mB['btns'][0]['t'] == '확인', '은지 창 통행료 팝업은 읽기 전용')
    ok('27만원' in mA['text'] and '은지' in mA['text'], '통행료 27만원(글램핑장 1.5배) · 주인 은지', norm(mA['text'])[:80])
    B.screenshot(path=SHOTS + '/390-f-toll-b.png')
    click_pick(A, 0)
    sA = wait_turn(A, 1)
    wait_until(lambda: (lambda s: s if (s['turn'] == 1 and not s['busy']) else None)(st(B)), 4000)
    sA, sB = st(A), st(B)
    ok(sA['players'][0]['cash'] == sB['players'][0]['cash'] and sA['players'][1]['cash'] == sB['players'][1]['cash'],
       '통행료 지불·수령이 양쪽 자금에 똑같이 반영', ([p['cash'] for p in sA['players']], [p['cash'] for p in sB['players']]))
    ok(sA['players'][1]['cash'] - (10000000 - 1305000) == 270000, '은지가 유진에게 통행료 27만원 수령', sA['players'][1]['cash'])
    ok(sA['log'] == sB['log'] and any('애정 미션' in l for l in sA['log']), '양쪽 로그에 애정 미션 기록', sA['log'][:3])

    print('\nG. 은지 🔥 MAX RAGE 꾹 누르기(1+2 +2 = 5칸 → 11 황금열쇠) — 유진 화면에도 폭발 연출')
    do_roll(B, 1, 2, max_rage=True)
    fx = wait_until(lambda: A.evaluate("""() => { const fx = document.querySelector('.bm-rage-fx'); if (!fx || !fx.classList.contains('full')) return null;
        const b = fx.querySelector('.rf-badge'), n = fx.querySelector('.rf-bonus');
        return { badge: b ? b.textContent : '', bonus: n ? n.textContent : '', hearts: fx.querySelectorAll('.rf-sp.hr').length, flames: fx.querySelectorAll('.rf-sp.fl').length }; }"""), 1200, 30)
    ok(bool(fx) and fx['badge'] == '🔥 MAX RAGE!' and '+2' in fx['bonus'] and fx['hearts'] > 0 and fx['flames'] > 0,
       '유진 화면에 🔥 MAX RAGE! 풀 폭발(불꽃·하트) 연출이 터진다', fx)
    try:
        A.screenshot(path=SHOTS + '/390-g-max-blast-a.png')
    except Exception:
        pass
    spark = wait_until(lambda: A.evaluate("() => { const e = document.querySelector('#bmDices .bm-fx em'); return e ? e.textContent : null; }"), 2500, 40)
    ok(bool(spark) and '🔥' in (spark or '') and '= 5' in (spark or ''), '유진 화면 주사위 결과 라벨에 「🔥 1 + 2 + 2 = 5」', spark)
    mA = wait_modal(A); mB = wait_modal(B)
    ok(mB is not None and '여행 황금열쇠' in mB['title'] and mA is not None and mA['title'] == mB['title'] and norm(mA['text']) == norm(mB['text']),
       'MAX RAGE 뒤 황금열쇠 카드도 양쪽에 같게', (mA and mA['title'], mB and mB['title']))
    click_pick(B, 0)
    sA = wait_turn(A, 0)
    wait_until(lambda: (lambda s: s if (s['turn'] == 0 and not s['busy']) else None)(st(B)), 4000)
    sA, sB = st(A), st(B)
    ok(sB['players'][1]['pos'] == 11 and sA['players'][1]['pos'] == 11, '보너스 포함 5칸 이동 (6 → 11) 양쪽 동일', (sA['players'][1]['pos'], sB['players'][1]['pos']))
    ok(any('MAX 보너스 +2' in l for l in sA['log']) and sA['log'][0] == sB['log'][0], '양쪽 로그에 「🔥 MAX 보너스 +2」', sA['log'][:2])
    ok(sA['players'][1]['cash'] == sB['players'][1]['cash'], '황금열쇠 금액도 양쪽 동일', (sA['players'][1]['cash'], sB['players'][1]['cash']))

    print('\nH. 유진 굴림(2+6=8 → 14 KTX 환승역 → 👑 설악산 공룡능선) — 환승·매입 미러')
    ok(st(A)['players'][0]['pos'] == 6, '유진 말은 6번 칸(진주 남강)')
    do_roll(A, 2, 6)
    ok(bool(wait_until(lambda: st(B)['on']['mirrorDice'], 1500, 40)), '은지 화면에 주사위 굴림 연출')
    mA = wait_modal(A); mB = wait_modal(B)
    ok(mA is not None and 'KTX 환승역' in mA['title'] and A.evaluate("() => document.querySelectorAll('#bmModal [data-bm-transit]').length") == 22,
       '유진 창 🚄 KTX 환승역 — 22개 국내 여행지 칩', mA and mA['title'])
    ok(mB is not None and 'KTX 환승역' in mB['title'] and '고르는 중' in mB['text'] and len(mB['btns']) == 1,
       '은지 창에도 KTX 환승역 선택 안내(읽기 전용)', mB and norm(mB['text'])[:50])
    a_cash_before = st(A)['players'][0]['cash']
    A.evaluate("() => document.querySelector('#bmModal [data-bm-transit=\\\"17\\\"]').click()")
    mA = wait_modal(A, want=lambda m: '공룡능선' in m['title']); mB = wait_modal(B, want=lambda m: '공룡능선' in m['title'])
    ok(mA is not None and '공룡능선' in mA['title'] and '설악산' in mA['text'] and '황금 여행지' in mA['text'] and '320만' in mA['text'] and '매입하기' in mA['btns'][0]['t'],
       '유진 창 👑 설악산 공룡능선 국내 황금 여행지 매입 팝업 (320만원)', mA and [b['t'] for b in mA['btns']])
    ok(mB is not None and '공룡능선' in mB['title'] and '설악산 공룡능선' in mB['text'] and '320만' in mB['text'] and len(mB['btns']) == 1 and '확인' == mB['btns'][0]['t'],
       '은지 창에도 공룡능선 매입 안내(읽기 전용)', mB and (mB['title'], norm(mB['text'])[:40]))
    click_pick(A, 0)
    sA = wait_turn(A, 1)
    wait_until(lambda: (lambda s: s if (s['turn'] == 1 and not s['busy']) else None)(st(B)), 4000)
    sA, sB = st(A), st(B)
    ok(sA['owners'].get('17') == {'p': 0, 'lv': 0} and sB['owners'].get('17') == {'p': 0, 'lv': 0}, '양쪽 owners[17] = 유진의 설악산 공룡능선(국내 황금 여행지)', (sA['owners'].get('17'), sB['owners'].get('17')))
    ok(sA['players'][0]['cash'] == sB['players'][0]['cash'] == a_cash_before - 3200000, '유진 자금 320만원 차감 미러', (a_cash_before, sA['players'][0]['cash'], sB['players'][0]['cash']))
    cell = B.evaluate("() => { const c = document.querySelector('[data-bm-cell=\\\"17\\\"]'); return { own: c.getAttribute('data-own'), txt: c.innerText.replace(/\\s+/g,' ') }; }")
    ok(cell['own'] == '0' and '👑' in cell['txt'] and '흑곰' in cell['txt'] and '공룡능선' in cell['txt'], '은지 보드 17번 칸이 유진(흑곰) 소유(공룡능선 👑 국내 황금 여행지)', cell)
    B.screenshot(path=SHOTS + '/390-h-paris-b.png')
    gid_before = st(A)['gid']

    print('\nI. 새로고침 이어하기 — localStorage 백업 + sync_request → sync_state')
    A.reload()
    A.wait_for_selector('#views:not([hidden])', timeout=30000)
    A.wait_for_timeout(2200)
    A.evaluate("() => document.querySelector('#gameCard .mini-card.game').click()")
    A.wait_for_timeout(700)
    A.click('#gameSwitch button[data-gm="bm"]')
    A.wait_for_timeout(400)
    ok(st(A)['phase'] == 'setup', '새로고침 직후엔 메뉴 (아직 온라인 모드 전)')
    wait_until(lambda: st(A)['on']['joined'], 5000)
    A.click('[data-bm-mode="online"]')
    wait_until(lambda: st(A)['phase'] == 'play', 4000)
    sA = st(A)
    ok(sA['phase'] == 'play' and sA['mode'] == 'online' and sA['gid'] == gid_before, '백업으로 지난 판을 바로 이어서 연다 (같은 gid)', (sA['gid'], gid_before))
    ok(sA['owners'].get('6') == {'p': 1, 'lv': 1} and sA['owners'].get('17') == {'p': 0, 'lv': 0} and sA['players'][0]['pos'] == 17,
       '백업의 보드 상태(소유 칸·말 위치)가 그대로', (sA['owners'], sA['players'][0]['pos']))
    ok(sA['turn'] == 1 and not sA['on']['myTurn'], '차례(은지)도 그대로 — 유진 창 잠김')
    wait_until(lambda: st(A)['rev'] >= st(B)['rev'], 3000)
    sA, sB = st(A), st(B)
    ok(sA['rev'] == sB['rev'] and sA['gid'] == sB['gid'] and sA['players'] == sB['players'],
       'sync_request → sync_state 로 은지의 최신 상태와 맞춘다 (rev·players 동일)', (sA['rev'], sB['rev']))
    ok(A.evaluate("() => document.getElementById('bmRoll').disabled") and '은지님 차례' in A.inner_text('#bmRoll'),
       '이어하기 뒤에도 은지 차례엔 단추 잠김', A.inner_text('#bmRoll'))
    A.screenshot(path=SHOTS + '/390-i-resumed-a.png')

    print('\nJ. 은지 굴림(1+2=3 → 14 KTX 환승역 → 공룡능선) · 유진의 공룡능선 통행료 120만원 미러 → 은지 그만두기')
    do_roll(B, 1, 2)
    ok(bool(wait_until(lambda: st(A)['on']['mirrorDice'], 1500, 40)), '유진 화면에 은지의 주사위 굴림 연출')
    mB = wait_modal(B); mA = wait_modal(A)
    ok(mB is not None and 'KTX 환승역' in mB['title'] and mA is not None and 'KTX 환승역' in mA['title'],
       '은지 창 🚄 KTX 환승역 · 유진 창에도 안내', (mB and mB['title'], mA and mA['title']))
    a_cash0, b_cash0 = st(A)['players'][0]['cash'], st(A)['players'][1]['cash']
    B.evaluate("() => document.querySelector('#bmModal [data-bm-transit=\\\"17\\\"]').click()")
    mB = wait_modal(B, want=lambda m: '통행료' in m['title']); mA = wait_modal(A, want=lambda m: '통행료' in m['title'])
    ok(mB is not None and '통행료' in mB['title'] and '애정 미션' in mB['text'] and '120만원' in mB['text'] and '유진' in mB['text'],
       '은지 창 💸 통행료 120만원 · 유진의 공룡능선 + 💞 애정 미션', mB and norm(mB['text'])[:70])
    ok(mA is not None and mA['title'] == mB['title'] and norm(mA['text']) == norm(mB['text']),
       '유진 창에도 같은 통행료·애정 미션 팝업', mA and norm(mA['text'])[:70])
    click_pick(B, 0)
    sB = wait_turn(B, 0)
    wait_until(lambda: (lambda s: s if (s['turn'] == 0 and not s['busy']) else None)(st(A)), 4000)
    sA, sB = st(A), st(B)
    ok(sA['players'] == sB['players'], '통행료 120만원 이동이 양쪽에 동일', ([p['cash'] for p in sA['players']], [p['cash'] for p in sB['players']]))
    ok(sA['players'][0]['cash'] == a_cash0 + 1200000 and sA['players'][1]['cash'] == b_cash0 - 1200000, '유진(공룡능선 주인) +120만원 · 은지 -120만원', (a_cash0, b_cash0, sA['players'][0]['cash'], sA['players'][1]['cash']))
    ok(sA['turn'] == 0 and sA['on']['myTurn'] and not sB['on']['myTurn'], '턴이 유진에게 넘어왔다 — 유진 단추 활성')
    ok(A.evaluate("() => !document.getElementById('bmRoll').disabled"), '유진 창 주사위 단추 활성')

    # 게임 중 DB 쓰기 0 확인 (톡 공유 전)
    ok(len(writes) == 0, '온라인 대전 중 Supabase DB 쓰기 0건 (Realtime Broadcast만 사용)', writes[:3])

    # 은지 그만두기 → bye
    B.click('#bmQuit')
    mB = wait_modal(B)
    ok(mB is not None and '그만두기' in mB['title'], '은지 창 그만두기 확인 팝업', mB and mB['title'])
    click_pick(B, 0)
    wait_until(lambda: st(B)['phase'] == 'setup', 3000)
    ok(st(B)['phase'] == 'setup' and not st(B)['on']['active'], '은지 창 모드 선택으로 돌아감')
    to = wait_until(lambda: (lambda t: t if t[0] and '나갔' in t[1] else None)(A.evaluate("() => { const t = document.getElementById('toast'); return [t.classList.contains('on'), t.textContent]; }")), 2500)
    ok(bool(to) and '은지' in (to[1] if to else ''), '유진 화면에 「👋 은지님이 부루마불을 나갔어요」 토스트', to)

    print('\nK. 💬 톡에 공유 — 누를 때만 DB(couple_messages) 1건')
    A.click('#bmShare')
    A.wait_for_timeout(3200)
    ok(A.evaluate("() => !!document.querySelector('#v-chat.on')"), '톡 탭으로 넘어간다')
    chat_txt = A.inner_text('#chatList')
    ok('커플 부루마불' in chat_txt, '톡에 부루마불 소식이 보인다', chat_txt[-100:])
    mm = rest('/couple_messages?select=sender,text&room_code=eq.' + code + '&order=id.desc&limit=3')
    ok(any('커플 부루마불' in (m.get('text') or '') for m in (mm or [])), '공유한 톡이 테스트 방에만 저장됐다', mm)
    msg_writes = [w for w in writes if '/couple_messages' in w['u']]
    ok(len(msg_writes) == 1, '톡에 공유할 때만 couple_messages 쓰기 1건', len(msg_writes))
    ok(all(code in urllib.parse.unquote(w['u']) or code in w['b'] for w in writes), '모든 DB 쓰기가 테스트 방에만 (톡 공유 + 읽음 표시)', [w['u'].split('/rest/v1/')[-1][:40] for w in writes])
    ok(not any(('토끼와흑곰' in r['u'] or 'couple-review' in r['u'] or '토끼와흑곰' in r['b'] or 'couple-review' in r['b']) for r in reqs),
       '게임·공유 중 다른 방 접근 0건')
    ctxA.close(); ctxB.close()

    print('\nL. 320×568 — 좁은 화면 (메뉴 · 로비 · 보드 · 카드 팝업)')
    code2 = make_room('bm320', '7744', '유진 🐻', '은지 🐰')
    ctxC, C = mk('a', 320, 568, tag='C320')
    C.goto(BASE + '?room=' + code2 + '&pin=7744&me=a')
    C.wait_for_selector('#views:not([hidden])', timeout=30000)
    C.wait_for_timeout(2200)
    C.evaluate("() => document.querySelector('#gameCard .mini-card.game').click()")
    C.wait_for_timeout(700)
    C.click('#gameSwitch button[data-gm=\"bm\"]')
    C.wait_for_timeout(500)

    print('\nL0. 100% 국내 여행지 28칸 보드 · 기존 모드(한 폰 같이 하기 · AI 짝꿍) 그대로')
    C.click('[data-bm-mode="local"]')
    wait_until(lambda: st(C)['phase'] == 'play' and st(C)['mode'] == 'local', 3000)
    cells = C.evaluate("""() => [...document.querySelectorAll('[data-bm-cell]')].map(c => ({
        i: Number(c.getAttribute('data-bm-cell')), t: c.innerText.replace(/\\s+/g, ' ').trim(), cls: c.className,
        title: c.getAttribute('title') || '' }))""")
    ok(len(cells) == 28, '보드 28칸', len(cells))
    names = ' | '.join(c['t'] for c in cells)
    titles = ' | '.join(c['title'] for c in cells)
    for want in ['해운대', '동성로', '하회마을', '진주 남강', '거제', '여수', '한옥마을', '안목해변', '영금정', '일출봉',
                 '남이섬', '동피랑', '자라섬', '남산타워', '호미곶', '독일마을', '죽녹원', '대관령', '안면도', '공룡능선', '울릉도']:
        ok(want in names, '국내 여행지 칸 「%s」' % want, names[:90])
    for want in ['서울 남산서울타워', '포항 호미곶', '남해 독일마을', '담양 죽녹원', '평창 대관령', '태안 안면도',
                 '설악산 공룡능선', '울릉도·독도', '전주 한옥마을', '춘천 남이섬', '통영 동피랑', '가평 자라섬']:
        ok(want in titles, '여행지 설명 「%s」' % want, titles[:90])
    abroad = ['후쿠오카', '오사카', '도쿄', '삿포로', '다낭', '타이베이', '파리', '뉴욕', '에펠', '시부야', '도톤보리', '일본', '프랑스', '미국', '베트남', '대만']
    hit_abroad = [w for w in abroad if w in names or w in titles]
    ok(len(hit_abroad) == 0, '해외 도시·국가 이름 0건 (100% 국내)', hit_abroad)
    flag_cells = C.evaluate("() => document.querySelectorAll('[data-bm-cell] .pic').length")
    ok(flag_cells == 22, '여행지 칸 22곳 (대표 10 · 숨은 알짜 10 · 👑 황금 2)', flag_cells)
    ok('출발' in cells[0]['t'] and '황금열쇠' in cells[3]['t'] and '황금열쇠' in cells[11]['t'], '출발(0) · 여행 황금열쇠(3·11)')
    ok('기상' in cells[7]['t'] and '비행기' not in cells[7]['t'] and '결항' not in cells[7]['t'], '7번 칸 = ⛈️ 기상 악화 (폭설·기상 악화)', cells[7]['t'])
    ok('환승' in cells[14]['t'] and 'KTX' in cells[14]['title'] and '라운지' not in cells[14]['t'], '14번 칸 = 🚄 KTX 환승역', (cells[14]['t'], cells[14]['title']))
    ok('적금' in cells[21]['t'], '21번 칸 = 💰 여행 적금', cells[21]['t'])
    ok('gold' in cells[17]['cls'] and '공룡능선' in cells[17]['t'] and '설악산' in cells[17]['title'],
       '17번 칸 = 👑 설악산 공룡능선 (국내 황금 여행지)', (cells[17]['t'], cells[17]['title']))
    ok('gold' in cells[25]['cls'] and '울릉도' in cells[25]['t'] and '독도' in cells[25]['title'],
       '25번 칸 = 👑 울릉도·독도 (국내 황금 여행지)', (cells[25]['t'], cells[25]['title']))
    ok(C.locator('.bm-tok').count() == 2 and st(C)['mode'] == 'local', '한 폰 같이 하기 모드 — 두 말 · 모드 local')
    do_roll(C, 1, 2)
    mC = wait_modal(C)
    ok(mC is not None and '여행 황금열쇠' in mC['title'], '한 폰 모드에서도 주사위 · 황금열쇠 카드', mC and mC['title'])
    click_pick(C, 0)
    sC = wait_turn(C, 1)
    ok(sC['turn'] == 1 and sC['players'][0]['pos'] == 3 and C.evaluate("() => !document.getElementById('bmRoll').disabled"),
       '한 폰 모드 — 턴이 넘어가고 단추는 계속 활성')
    do_roll(C, 1, 5)
    mC = wait_modal(C)
    ok(mC is not None and '매입' in mC['title'] and '진주 남강' in mC['title'], '한 폰 모드 — 6번 칸  진주 남강 매입 팝업', mC and mC['title'])
    click_pick(C, 1)
    wait_turn(C, 0)
    C.click('#bmQuit')
    mC = wait_modal(C)
    click_pick(C, 0)
    wait_until(lambda: st(C)['phase'] == 'setup', 3000)
    ok(st(C)['phase'] == 'setup', '한 폰 모드 그만두기 → 모드 선택')
    C.click('[data-bm-mode="ai"]')
    wait_until(lambda: st(C)['phase'] == 'play' and st(C)['mode'] == 'ai', 3000)
    sC = st(C)
    ok(sC['mode'] == 'ai' and sC['players'][1]['ai'] is True and 'AI' in sC['players'][1]['name'], 'AI 짝꿍 모드 — 내 말 vs 🤖 AI', sC['players'])
    do_roll(C, 1, 2)
    mC = wait_modal(C)
    ok(mC is not None and '여행 황금열쇠' in mC['title'], 'AI 모드 — 내 차례 카드 팝업', mC and mC['title'])
    click_pick(C, 0)
    ai_moved = [False]
    end = time.time() + 18
    while time.time() < end:
        sC = st(C)
        if any('AI' in l and '🎲' in l for l in sC['log']):
            ai_moved[0] = True
        if sC['turn'] == 0 and not sC['busy'] and modal_info(C) is None and ai_moved[0]:
            break
        time.sleep(0.2)
    sC = st(C)
    ok(ai_moved[0] and sC['turn'] == 0 and sC['mode'] == 'ai', '🤖 AI가 스스로 굴려 움직이고 내 차례로 돌아온다', (ai_moved[0], sC['turn'], sC['log'][:3]))
    C.click('#bmQuit')
    mC = wait_modal(C)
    click_pick(C, 0)
    wait_until(lambda: st(C)['phase'] == 'setup', 3000)
    ok(st(C)['phase'] == 'setup', 'AI 모드 그만두기 → 모드 선택')

    wait_until(lambda: st(C)['on']['joined'], 5000)
    lm = norm(C.inner_text('[data-bm-mode="online"]'))
    ok('상대방 대기 중' in lm or '⏳' in lm or '🟡' in lm, '혼자 들어온 320px 창 — 온라인 모드 카드에 「⏳ 상대방 대기 중」 배지', lm)
    bad, r = overflow(C)
    ok(not bad, '320px 메뉴 가로 넘침 0', r)
    C.screenshot(path=SHOTS + '/320-l-menu.png')
    C.click('[data-bm-mode="online"]')
    wait_until(lambda: st(C)['phase'] == 'lobby', 3000)
    bad, r = overflow(C)
    ok(not bad, '320px 로비 가로 넘침 0', r)
    ok('상대방 대기 중' in norm(C.inner_text('#bmBody')), '320px 로비 접속 배지 「⏳ 상대방 대기 중」', norm(C.inner_text('#bmBody'))[:80])
    C.screenshot(path=SHOTS + '/320-l-lobby.png')
    C.click('#bmOnlineStart')
    wait_until(lambda: st(C)['phase'] == 'play', 3000)
    ok(st(C)['phase'] == 'play' and st(C)['on']['myTurn'], '320px 새 게임 시작 — 내 차례')
    bad, r = overflow(C)
    ok(not bad, '320px 보드 가로 넘침 0', r)
    C.screenshot(path=SHOTS + '/320-l-board.png')
    do_roll(C, 1, 2)
    mC = wait_modal(C)
    ok(mC is not None and '여행 황금열쇠' in mC['title'], '320px에서도 주사위 · 카드 팝업', mC and mC['title'])
    card_sw = C.evaluate("() => { const c = document.querySelector('.bm-card'); return c ? [c.scrollWidth, c.clientWidth] : null; }")
    ok(card_sw and card_sw[0] <= card_sw[1] + 1, '320px 카드 팝업 가로 넘침 0', card_sw)
    C.screenshot(path=SHOTS + '/320-l-card.png')
    click_pick(C, 0)
    wait_until(lambda: st(C)['turn'] == 1 and not st(C)['busy'], 5000)
    ok(st(C)['turn'] == 1 and C.evaluate("() => document.getElementById('bmRoll').disabled"), '320px 상대 차례 — 단추 잠김')
    ok('상대방 대기 중' in norm(C.inner_text('#bmBody')), '320px 보드 아래 접속 배지 표시', norm(C.inner_text('#bmNote') if C.locator('#bmNote').count() else C.inner_text('.bm-note')))
    bad, r = overflow(C)
    ok(not bad, '320px 진행 뒤 보드 가로 넘침 0', r)
    C.screenshot(path=SHOTS + '/320-l-wait.png')
    ctxC.close()

    print('\nL2. 🧪 혼자 테스트 방(solo-) — 온라인 모드 잠금 안내 · UI 안 깨짐')
    code3 = make_room('solo-bm66', '7745', '테스터', '테스트 짝꿍')
    ctxD, D = mk('a', 390, 844, tag='D-solo')
    D.goto(BASE + '?room=' + code3 + '&pin=7745&me=a')
    D.wait_for_selector('#views:not([hidden])', timeout=30000)
    D.wait_for_timeout(2200)
    D.evaluate("() => document.querySelector('#gameCard .mini-card.game').click()")
    D.wait_for_timeout(700)
    D.click('#gameSwitch button[data-gm=\"bm\"]')
    D.wait_for_timeout(600)
    sD = st(D)
    ok(sD['on']['joined'] is False, '혼자 테스트 방에서는 온라인 채널을 열지 않는다')
    card = D.evaluate("() => { const b = document.querySelector('[data-bm-mode=\"online\"]'); return { cls: b.className, aria: b.getAttribute('aria-disabled'), txt: b.innerText.replace(/\\s+/g, ' ').trim() }; }")
    ok('off' in card['cls'] and card['aria'] == 'true' and '혼자 테스트 모드에선 한 폰·AI 대결만' in card['txt'], '온라인 모드 카드가 잠김 안내를 보여 준다', card)
    D.evaluate("() => document.querySelector('[data-bm-mode=\"online\"]').click()")
    D.wait_for_timeout(500)
    to = D.evaluate("() => { const t = document.getElementById('toast'); return [t.classList.contains('on'), t.textContent]; }")
    ok(st(D)['phase'] == 'setup' and to[0] and '혼자 테스트 모드' in to[1], ' 눌러도 로비로 들어가지 않고 안내 토스트만', (st(D)['phase'], to))
    ok(D.is_visible('[data-bm-mode="local"]') and D.is_visible('[data-bm-mode="ai"]'), '혼자 테스트 방에서도 한 폰·AI 모드는 그대로')
    bad, r = overflow(D)
    ok(not bad, '혼자 테스트 방 부루마불 메뉴 가로 넘침 0', r)
    D.screenshot(path=SHOTS + '/390-m-solo-menu.png')
    ctxD.close()
    br.close()

print('\nM. 기존 방 보존 · 테스트 방 정리 · 오류')
AFTER_MAIN = snapshot_room('토끼와흑곰')
AFTER_REVIEW = snapshot_room('couple-review')
ok(BEFORE_MAIN == AFTER_MAIN, '토끼와흑곰 방 데이터 변화 0')
ok(BEFORE_REVIEW == AFTER_REVIEW, 'couple-review 방 데이터 변화 0')
ok(len(errors) == 0, 'JS 콘솔·페이지 오류 0', errors[:5])
for c in list(created):
    wipe_room(c)
left = []
for c in list(created):
    row = rest('/couple_rooms?select=room_code&room_code=eq.' + urllib.parse.quote(c))
    if row:
        left.append(c)
created.clear()
ok(len(left) == 0, '테스트용 임시 방(%s) 깨끗이 삭제' % ', '.join(created or ['bm66…', 'bm320…']), left)

# 증거 스크린샷: 유진(왼쪽) · 은지(오른쪽) 두 폰 화면 나란히 → downloads/couple_bluemarble_online.png
try:
    from PIL import Image, ImageDraw, ImageFont
    shots = [(SHOTS + '/390-f-toll-b.png', '은지 폰 — 유진 차례 · 통행료+애정 미션'),
             (SHOTS + '/390-h-paris-b.png', '은지 폰 — 실시간 동기화 보드')]
    pa = Image.open(SHOTS + '/390-e-bought-a.png')
    pb = Image.open(SHOTS + '/390-g-max-blast-a.png')
    pc = Image.open(SHOTS + '/390-d-card-b.png')
    pd = Image.open(SHOTS + '/390-h-paris-b.png')
    W = 390 * 4 + 30 * 5
    H = 844 + 90
    canvas = Image.new('RGB', (W, H), (26, 16, 48))
    d = ImageDraw.Draw(canvas)
    font = None
    for fp in ['/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf',
               '/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf',
               '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc']:
        try:
            font = ImageFont.truetype(fp, 19)
            break
        except Exception:
            font = None
    if font is None:
        font = ImageFont.load_default()
    labels = ['유진 폰 — 진주 남강 매입 동기화', '유진 폰 — MAX RAGE 폭발 미러',
              '은지 폰 — 같은 황금열쇠 카드', '은지 폰 — 양쪽 땅·자금·로그 동일']
    for idx, (im, lb) in enumerate(zip([pa, pb, pc, pd], labels)):
        im = im.resize((390, 844))
        x = 30 + idx * (390 + 30)
        canvas.paste(im, (x, 70))
        d.text((x + 6, 22), lb, fill=(255, 240, 210), font=font)
    canvas.save(DL + '/couple_bluemarble_online.png', 'PNG')
    print('  📸', DL + '/couple_bluemarble_online.png')
except Exception as e:
    print('  (합성 실패 — 원본 복사)', e)
    import shutil
    shutil.copyfile(SHOTS + '/390-h-paris-b.png', DL + '/couple_bluemarble_online.png')
    print('  📸', DL + '/couple_bluemarble_online.png')
for a, b in [(SHOTS + '/390-b-lobby-a.png', DL + '/couple_bluemarble_online_lobby.png'),
             (SHOTS + '/390-c-start-b-waiting.png', DL + '/couple_bluemarble_online_wait.png')]:
    if os.path.exists(a):
        import shutil
        shutil.copyfile(a, b)

print('\n결과: 통과 %d · 실패 %d' % (passes[0], len(fails)))
if fails:
    print('실패 항목:')
    for f in fails:
        print('  -', f)
    raise SystemExit(1)
print('ALL PASS')
