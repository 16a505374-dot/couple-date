#!/usr/bin/env python3
"""v69 「토끼와 흑곰」 실브라우저 Playwright 점검 — 실제 Supabase · 임시 테스트 방.

  A. 320×568 부루마불 메뉴·보드 — 🏆 목표 한 줄 안내(3,000만원 이상 또는 상대 파산) · 가로 넘침 0
  B. 흑곰팡(390×844) — v69 수정
     · Lv.13+ 목표 2차 증가 · 배율 상한 ×4.5 · 레벨업 대기 350ms
     · 중간 최고점 자동 저장: 레벨업(debounce 700ms) · 게임 닫기 · pagehide · visibilitychange(hidden)
     · integer 상한 2,147,483,647 가드
     · 3×3 같은 블록에서 gResolve 가 무한 루프 없이 끝나고 보드가 살아 있다
  C. 커플 부루마불(한 폰) — 🏆 보유 금액 3,000만원 돌파 즉시 승리
     · 출발 통과 지원금으로 3,000만원 돌파 → 즉시 승리 · 결과 팝업 · 로그
     · 긴급 대출 빚이 있으면 cash − debt 로 판정 (현금 3,100만·빚 330만 → 아직 승리 아님)
     · cash − debt 가 정확히 3,000만원이어도 승리
  D. 커플 부루마불(AI) — AI 가 출발 통과로 3,000만원 돌파 → AI 승리 결과 팝업
  E. 커플 부루마불(2폰 실시간) — 유진 폰 승리 시 은지 폰에도 같은 승리 화면
     (state 스냅샷 + finish/over 브로드캐스트 · 양쪽 결과 팝업 동일 · 게임 중 DB 쓰기 0)

테스트로 만든 임시 방은 끝나면 지운다. 유진·은지 실제 방(토끼와흑곰)·couple-review 는 읽기만 한다.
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
PORT = 8979
BASE = 'http://127.0.0.1:%d/index.html' % PORT
SHOTS = '/workspace/tmp/v69shots'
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
                                   'start_date': '2026-12-21', 'last_period': '', 'cycle_len': 28, 'period_len': 5},
         prefer='return=minimal')
    created.append(code)
    return code


def room_row(code):
    r = rest('/couple_rooms?select=*&room_code=eq.' + urllib.parse.quote(code))
    return r[0] if r else None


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


BEFORE_MAIN = snapshot_room('토끼와흑곰')
BEFORE_REVIEW = snapshot_room('couple-review')
errors = []
writes = []
reqs = []

with sync_playwright() as p:
    br = p.chromium.launch(args=['--disable-dev-shm-usage', '--mute-audio'])
    code = make_room('v69', '6969', '유진', '은지')
    print('임시 방:', code)

    def mk(me, w=390, h=844, tag='', pin='6969'):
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
        pg.goto(BASE + '?room=' + code + '&pin=' + pin + '&me=' + me)
        pg.wait_for_selector('#views:not([hidden])', timeout=30000)
        pg.wait_for_timeout(2200)
        return ctx, pg

    def open_game(pg):
        pg.evaluate("() => { const b = document.querySelector('#gameCard .mini-card.game'); if (b) b.click(); }")
        pg.wait_for_timeout(800)

    def open_bm(pg):
        open_game(pg)
        pg.click('#gameSwitch button[data-gm="bm"]')
        pg.wait_for_timeout(600)

    def st(pg):
        return pg.evaluate("() => window.__bmState()")

    def modal_info(pg):
        return pg.evaluate("""() => { const m = document.getElementById('bmModal');
          if (!m || !m.classList.contains('on')) return null;
          const q = function (s) { const e = m.querySelector(s); return e ? e.innerText : ''; };
          return { title: q('h4'), text: q('.bm-mbody'), html: m.innerHTML,
                   btns: [...m.querySelectorAll('[data-bm-pick]')].map(b => ({ i: b.getAttribute('data-bm-pick'), t: b.innerText.trim(), cls: b.className, dis: b.disabled })) }; }""")

    def wait_modal(pg, timeout=12000, want=None):
        end = time.time() + timeout / 1000.0
        while time.time() < end:
            m = modal_info(pg)
            if m and (want is None or want(m)):
                return m
            time.sleep(0.09)
        return None

    def click_pick(pg, idx=0):
        pg.evaluate("(i) => { const b = document.querySelector('#bmModal [data-bm-pick=\\\"' + i + '\\\"]'); if (b) b.click(); }", idx)

    def roll_box(pg):
        box = pg.locator('#bmRoll').bounding_box()
        return box['x'] + box['width'] / 2.0, box['y'] + box['height'] / 2.0

    def do_roll(pg, d1, d2, hold_ms=90):
        pg.evaluate("([a, b]) => window.__bmForceDice(a, b)", [d1, d2])
        cx, cy = roll_box(pg)
        pg.mouse.move(cx, cy)
        pg.mouse.down()
        pg.wait_for_timeout(hold_ms)
        pg.mouse.up()

    def set_bm(pg, patch):
        pg.evaluate("(p) => window.__bmSet(p)", patch)

    def wait_turn(pg, turn, timeout=14000):
        end = time.time() + timeout / 1000.0
        s = st(pg)
        while time.time() < end:
            s = st(pg)
            if (not s['busy']) and (not s['over']) and s['turn'] == turn and modal_info(pg) is None:
                return s
            time.sleep(0.09)
        return s

    def wait_idle(pg, timeout=14000):
        end = time.time() + timeout / 1000.0
        s = st(pg)
        while time.time() < end:
            s = st(pg)
            if (not s['busy']) and modal_info(pg) is None:
                return s
            time.sleep(0.09)
        return s

    def both(A, B, turn, timeout=16000):
        end = time.time() + timeout / 1000.0
        sa, sb = st(A), st(B)
        while time.time() < end:
            sa, sb = st(A), st(B)
            if (not sa['busy'] and not sb['busy'] and sa['turn'] == turn and sb['turn'] == turn
                    and sa['rev'] == sb['rev'] and sa['owners'] == sb['owners'] and sa['players'] == sb['players']
                    and modal_info(A) is None and modal_info(B) is None):
                return sa, sb
            time.sleep(0.09)
        return sa, sb

    # ══════════════════════ A. 320×568 — 🏆 목표 안내 · 가로 넘침 0 ══════════════════════
    print('\nA. 320×568 커플 부루마불 — 🏆 목표 한 줄 안내 · 가로 넘침 0')
    ctxC, C = mk('a', 320, 568, tag='C320')
    open_bm(C)
    menu_txt = norm(C.inner_text('#bmBody'))
    ok('목표: 3,000만원 이상 또는 상대 파산' in menu_txt, '「놀이 방법」에 🏆 목표: 3,000만원 이상 또는 상대 파산 안내', menu_txt[:160])
    ok('빚은 차감' in menu_txt, '긴급 대출 빚은 차감한다고 안내', menu_txt[:160])
    ov = C.evaluate("""() => { const g = id => { const e = document.getElementById(id); return e ? [e.scrollWidth, e.clientWidth] : null; };
      return { ov: g('bmOv'), body: g('bmBody') }; }""")
    ok(all(v and v[0] <= v[1] + 1 for v in ov.values()), '320px 메뉴 가로 넘침 0', ov)
    C.click('[data-bm-mode="local"]')
    wait_until(lambda: st(C)['phase'] == 'play', 3000)
    C.wait_for_timeout(400)
    goal = C.evaluate("() => { const e = document.getElementById('bmGoal'); return e ? { txt: e.innerText.trim(), sw: e.scrollWidth, cw: e.clientWidth } : null; }")
    ok(goal is not None and goal['txt'] == '🏆 목표: 3,000만원 이상 또는 상대 파산', '보드 바로 아래에 🏆 목표: 3,000만원 이상 또는 상대 파산 한 줄 표시', goal)
    ok(goal is not None and goal['sw'] <= goal['cw'] + 1, '320px 에서 목표 줄이 잘리지 않는다 (넘침 0)', goal)
    ov2 = C.evaluate("""() => { const g = id => { const e = document.getElementById(id); return e ? [e.scrollWidth, e.clientWidth] : null; };
      return { ov: g('bmOv'), body: g('bmBody'), board: g('bmBoard'), play: (function(){ const e = document.querySelector('.bm-play'); return e ? [e.scrollWidth, e.clientWidth] : null; })() }; }""")
    ok(all(v and v[0] <= v[1] + 1 for v in ov2.values()), '320px 보드 화면 가로 넘침 0 (목표 줄 포함)', ov2)
    C.screenshot(path=SHOTS + '/320-goalbar.png')
    ctxC.close()

    # ══════════════════════ B. 흑곰팡 v69 — 밸런스 · 중간 저장 · 3×3 ══════════════════════
    print('\nB. 흑곰팡 v69 — Lv.13+ 밸런스 · 중간 최고점 자동 저장 · 3×3 루프 방어')
    ctxA, A = mk('a', 390, 844, tag='A')
    open_game(A)
    ok(A.locator('#gameOv:not([hidden])').count() == 1, '흑곰팡 게임이 열린다', '')
    A.evaluate("() => document.querySelector('#gameStart .gs-btn[data-mode=\\\"moves\\\"]').click()")
    A.wait_for_timeout(900)
    ok(A.evaluate("() => !!(window.__CD && window.__CD.pangApi)"), '점검용 pangApi 노출', '')

    bal = A.evaluate("""() => { const P = window.__CD.pangApi;
      return { t12: P.target(12), t13: P.target(13), t14: P.target(14), t15: P.target(15), t16: P.target(16), t30: P.target(30),
               m12: P.mult(12), m13: P.mult(13), m14: P.mult(14), m50: P.mult(50) }; }""")
    ok(bal['t12'] == 20200 and bal['t13'] == 23200 and bal['t14'] == 27700 and bal['t15'] == 33700 and bal['t16'] == 41200,
       'Lv.13+ 목표 2차 증가 (13→23,200 · 14→27,700 · 15→33,700 · 16→41,200)', bal)
    ok(abs(bal['m12'] - 4.0) < 1e-9 and abs(bal['m13'] - 4.3) < 1e-9 and abs(bal['m14'] - 4.5) < 1e-9 and abs(bal['m50'] - 4.5) < 1e-9,
       '배율 상한 ×4.5 (Lv.12 4.0 → 13 4.3 → 14+ 4.5 고정)', bal)
    ok(bal['t30'] > bal['t16'], 'Lv.30 목표가 계속 커진다', bal['t30'])

    # 레벨업 대기 350ms · Lv.13 도달 +5회 · Lv.14 는 +0회
    lv1 = A.evaluate("""async () => { const G = window.__CD.G, P = window.__CD.pangApi;
      G.moves = 5; G.score = 20200; G.lv = 12; G.combo = 0; G.left = 60;
      const t0 = performance.now(); await P.levelCheck(); const ms = performance.now() - t0;
      return { lv: G.lv, moves: G.moves, ms: ms }; }""")
    ok(lv1['lv'] == 13 and lv1['moves'] == 10, 'Lv.12 + 20,200점 → Lv.13 · 이동 +5회 (기존과 같은 마지막 보너스)', lv1)
    ok(300 <= lv1['ms'] <= 700, '레벨업 대기가 1초에서 350ms 로 줄었다', lv1['ms'])
    A.wait_for_timeout(1200)
    row = wait_until(lambda: (room_row(code) or {}).get('score_a') == 20200 and (room_row(code) or {}).get('level_a') == 13, 5000)
    r0 = room_row(code)
    ok(bool(row), '레벨업 중간 최고점이 DB(couple_rooms)에 저장됐다 (debounce 700ms)', r0 and (r0.get('score_a'), r0.get('level_a')))

    lv2 = A.evaluate("""async () => { const G = window.__CD.G, P = window.__CD.pangApi;
      G.moves = 5; G.score = 23200; G.lv = 13; G.combo = 0;
      const t0 = performance.now(); await P.levelCheck(); const ms = performance.now() - t0;
      return { lv: G.lv, moves: G.moves, ms: ms }; }""")
    ok(lv2['lv'] == 14 and lv2['moves'] == 5, 'Lv.13 + 23,200점 → Lv.14 · 이동 보너스 0회 (3레벨마다 +5)', lv2)
    A.wait_for_timeout(1100)

    # 게임 닫기 → 즉시 저장 (점수만 증가)
    A.evaluate("""() => { const G = window.__CD.G; G.score = 25000; G.lv = 14; G.moves = 12; G.started = true; G.on = true; }""")
    A.click('#gameClose')
    A.wait_for_timeout(500)
    ok((room_row(code) or {}).get('score_a') == 25000, '게임을 닫아도 중간 최고점이 즉시 DB에 저장된다 (closeGame)', (room_row(code) or {}).get('score_a'))

    # 페이지 이탈(pagehide) → 즉시 저장
    open_game(A)
    A.evaluate("() => document.querySelector('#gameStart .gs-btn[data-mode=\\\"moves\\\"]').click()")
    A.wait_for_timeout(700)
    A.evaluate("""() => { const G = window.__CD.G; G.score = 27000; G.lv = 14;
      window.dispatchEvent(new PageTransitionEvent('pagehide')); }""")
    A.wait_for_timeout(500)
    ok((room_row(code) or {}).get('score_a') == 27000, 'pagehide(앱 이탈) 때도 중간 최고점이 저장된다', (room_row(code) or {}).get('score_a'))

    # 앱 숨김(visibilitychange hidden) → 즉시 저장 (레벨도 갱신)
    A.evaluate("""() => { const G = window.__CD.G; G.score = 28500; G.lv = 14;
      Object.defineProperty(document, 'visibilityState', { value: 'hidden', configurable: true });
      Object.defineProperty(document, 'hidden', { value: true, configurable: true });
      document.dispatchEvent(new Event('visibilitychange')); }""")
    A.wait_for_timeout(500)
    rvis = room_row(code)
    ok((rvis or {}).get('score_a') == 28500 and (rvis or {}).get('level_a') == 14, 'visibilitychange(hidden) 때도 중간 최고점이 저장된다', rvis and (rvis.get('score_a'), rvis.get('level_a')))
    A.evaluate("""() => { Object.defineProperty(document, 'visibilityState', { value: 'visible', configurable: true });
      Object.defineProperty(document, 'hidden', { value: false, configurable: true });
      document.dispatchEvent(new Event('visibilitychange')); }""")

    # 3×3 같은 블록 — 실제 브라우저에서 gResolve 가 끝나고 보드가 살아 있다
    A.evaluate("""() => { const G = window.__CD.G; G.on = true; G.started = true; G.mode = 'moves'; }""")
    r33 = A.evaluate("""async () => { const G = window.__CD.G, P = window.__CD.pangApi;
      G.score = 0; G.lv = 1; G.moves = 10; G.combo = 0; G.busy = false; G.lastSwap = -1;
      G.grid = new Array(G.N); G.spec = new Array(G.N);
      for (let i = 0; i < G.N; i++) { G.grid[i] = i % 2; G.spec[i] = null; }
      for (let r = 2; r < 5; r++) for (let c = 2; c < 5; c++) G.grid[r * 7 + c] = 3;
      const t0 = performance.now();
      await P.resolve();
      return { ms: Math.round(performance.now() - t0), resid: P.matches().length,
               blanks: G.grid.filter(x => x == null).length, specLen: G.spec.length, score: G.score, busy: G.busy }; }""")
    ok(r33['resid'] == 0 and r33['blanks'] == 0 and r33['specLen'] == 49, '3×3 같은 블록 — gResolve 가 무한 루프 없이 끝나고 보드가 정리됐다', r33)
    ok(r33['score'] > 0 and r33['score'] < 100000, '3×3 정리 점수가 정상 범위다 (폭증 없음)', r33['score'])
    ok(r33['ms'] < 15000, '3×3 gResolve 가 제한 시간 안에 돌아온다 (보드 잠김 없음)', r33['ms'])
    ok(A.evaluate("() => window.__CD.G.busy === false"), '3×3 뒤 G.busy 가 false 로 풀려 있다', '')
    A.screenshot(path=SHOTS + '/390-pang-after-3x3.png')

    # integer 상한 가드
    A.evaluate("""() => { const G = window.__CD.G; G.score = 3000000000; G.lv = 15; G.moves = 12;
      G.started = true; G.on = true; window.__CD.pangApi.saveBest(true); }""")
    A.wait_for_timeout(600)
    rbig = room_row(code)
    ok((rbig or {}).get('score_a') == 2147483647 and (rbig or {}).get('level_a') == 15, '2,147,483,647 을 넘는 점수는 integer 상한으로 잘라 저장한다', rbig and (rbig.get('score_a'), rbig.get('level_a')))
    A.click('#gameClose')
    A.wait_for_timeout(500)

    # ══════════════════════ C. 한 폰 부루마불 — 3,000만원 승리 ══════════════════════
    print('\nC. 커플 부루마불(한 폰) — 🏆 보유 금액 3,000만원 돌파 즉시 승리')
    writes.clear()
    open_bm(A)
    ok(A.locator('#bmOv:not([hidden])').count() == 1, '부루마불 오버레이가 열린다', '')
    A.click('[data-bm-mode="local"]')
    wait_until(lambda: st(A)['phase'] == 'play' and st(A)['mode'] == 'local', 3000)
    ok('🏆 목표: 3,000만원 이상 또는 상대 파산' in norm(A.inner_text('#bmGoal')), '보드 아래 목표 줄 표시', norm(A.inner_text('#bmGoal')))

    # C1. 출발 통과 지원금으로 3,000만원 돌파 → 즉시 승리
    set_bm(A, {'cash': [29000000, 10000000], 'pos': [27, 0], 'debt': [0, 0], 'loans': [0, 0], 'turn': 0})
    A.wait_for_timeout(250)
    do_roll(A, 1, 1)   # 27 → 0(출발 통과 +150만 → 3,050만) → 즉시 승리
    s = wait_until(lambda: (lambda x: x if x['over'] else None)(st(A)), 9000)
    s = st(A)
    ok(s['over'] is True and s['winner'] == 0 and s['kind'] == 'cash', '출발 통과로 3,050만원 → 즉시 승리 (winner 0 · kind cash)', (s['over'], s['winner'], s['kind'], s['netCash']))
    ok('보유 금액 3,000만 원 돌파!' in s['reason'] and '유진' in s['reason'] and '승리' in s['reason'],
       '승리 사유가 「🏆 보유 금액 3,000만 원 돌파! 유진 승리!」 형식이다', s['reason'])
    ok(s['players'][0]['cash'] == 30500000 and s['netCash'][0] >= 30000000, '유진 현금 3,050만원 · 보유 금액 3,000만원 이상', (s['players'][0]['cash'], s['netCash']))
    ok(any('3,000만 원 돌파' in l for l in s['log']), '게임 로그에 승리 줄이 남는다', s['log'][:3])
    m = wait_modal(A, 5000)
    mtxt = norm(m['text']) if m else ''
    ok(m is not None and '3,000만 원' in m['title'] and '승리' in m['title'] and '유진' in m['title'], '결과 팝업 제목: 🏆 보유 금액 3,000만 원 돌파! 유진 승리!', m and m['title'])
    ok('보유 금액 3,000만 원' in mtxt and '하트 코인' in mtxt and '최종 순자산' in mtxt, '결과 팝업 본문에 3,000만 원 돌파 · 하트 코인 · 최종 순자산', mtxt[:120])
    A.screenshot(path=SHOTS + '/390-local-cash-win.png')
    click_pick(A, 2)   # 그만두기
    wait_until(lambda: st(A)['phase'] == 'setup', 3000)

    # C2. 긴급 대출 빚이 있으면 cash − debt 로 판정 — 현금 3,100만 · 빚 330만(2,770만) → 승리 아님
    A.click('[data-bm-mode="local"]')
    wait_until(lambda: st(A)['phase'] == 'play' and st(A)['mode'] == 'local', 3000)
    set_bm(A, {'cash': [31000000, 10000000], 'pos': [25, 0], 'debt': [3300000, 0], 'loans': [1, 0], 'turn': 0})
    A.wait_for_timeout(250)
    do_roll(A, 1, 1)   # 25 → 27 자라섬 매입 팝업
    m = wait_modal(A, want=lambda x: '매입' in x['title'])
    ok(m is not None and '자라섬' in m['title'], '25 → 27 자라섬 매입 팝업', m and m['title'])
    click_pick(A, 1)   # 안 사기
    s = wait_turn(A, 1)
    ok(s['over'] is False and s['netCash'][0] == 27700000, '현금 3,100만·빚 330만(cash−debt 2,770만)은 아직 승리가 아니다', (s['over'], s['netCash'][0]))

    # C3. cash − debt 가 정확히 3,000만원이어도 승리 (출발 통과 자동 상환으로 빚 330→180만 · 현금 3,180만)
    set_bm(A, {'cash': [31800000, 10000000], 'pos': [27, 0], 'debt': [3300000, 0], 'loans': [1, 0], 'turn': 0})
    A.wait_for_timeout(250)
    do_roll(A, 1, 1)   # 27 → 0 통과: 지원금 150만으로 빚 상환(빚 180만) → cash 3,180만 − debt 180만 = 3,000만
    s = wait_until(lambda: (lambda x: x if x['over'] else None)(st(A)), 9000)
    s = st(A)
    ok(s['over'] is True and s['winner'] == 0 and s['kind'] == 'cash' and s['netCash'][0] == 30000000,
       'cash − debt 가 정확히 3,000만원이어도 승리 (현금 3,180만 · 빚 180만)', (s['over'], s['winner'], s['netCash'][0], s['players'][0]))
    m = wait_modal(A, 5000)
    ok(m is not None and '3,000만 원' in m['title'], '정확히 3,000만원 승리도 결과 팝업이 뜬다', m and m['title'])
    click_pick(A, 2)
    wait_until(lambda: st(A)['phase'] == 'setup', 3000)

    # ══════════════════════ D. AI 짝꿍 모드 — AI 도 3,000만원 돌파 승리 ══════════════════════
    print('\nD. 🤖 AI 짝꿍 모드 — AI 가 출발 통과로 3,000만원 돌파')
    A.click('[data-bm-mode="ai"]')
    wait_until(lambda: st(A)['phase'] == 'play' and st(A)['mode'] == 'ai', 3000)
    s0 = st(A)
    ok(s0['players'][1]['ai'] is True, 'AI 모드 — 1번 자리가 AI', s0['players'])
    set_bm(A, {'cash': [1000000, 29000000], 'pos': [0, 27], 'debt': [0, 0], 'loans': [0, 0], 'turn': 0})
    A.wait_for_timeout(250)
    do_roll(A, 1, 3)   # 내 차례: 0 → 4 하회마을 매입 팝업
    m = wait_modal(A, want=lambda x: '매입' in x['title'])
    ok(m is not None and '하회마을' in m['title'], 'AI 모드 내 차례 — 하회마을 매입 팝업', m and m['title'])
    click_pick(A, 1)   # 안 사기 → AI 차례
    s = wait_until(lambda: (lambda x: x if x['over'] else None)(st(A)), 14000)
    s = st(A)
    ai_name = s['players'][1]['name']
    ok(s['over'] is True and s['winner'] == 1 and s['kind'] == 'cash', 'AI 가 출발 통과로 3,000만원 돌파 → AI 승리', (s['over'], s['winner'], s['kind'], s['netCash']))
    ok('보유 금액 3,000만 원 돌파!' in s['reason'] and ai_name in s['reason'], 'AI 승리 사유에 이름이 들어간다', s['reason'])
    m = wait_modal(A, 6000)
    ok(m is not None and '3,000만 원' in m['title'] and ai_name in m['title'], 'AI 승리 결과 팝업', m and m['title'])
    A.screenshot(path=SHOTS + '/390-ai-cash-win.png')
    click_pick(A, 2)
    wait_until(lambda: st(A)['phase'] == 'setup', 3000)

    # ══════════════════════ E. 2폰 실시간 대전 — 양쪽 같은 승리 화면 ══════════════════════
    print('\nE. 📱 2폰 실시간 대전 — 3,000만원 돌파 승리가 양쪽 폰에 똑같이 뜬다 (finish/over 포함)')
    writes.clear()
    ctxB, B = mk('b', 390, 844, tag='B')
    open_bm(B)
    A.click('[data-bm-mode="online"]'); B.click('[data-bm-mode="online"]')
    A.wait_for_timeout(2500)
    sA, sB = st(A), st(B)
    ok(sA['on']['joined'] and sB['on']['joined'] and sA['on']['peerOnline'] and sB['on']['peerOnline'],
       '두 폰 모두 bluemarble 채널 접속 · 상대 접속 감지', (sA['on'], sB['on']))
    A.click('#bmOnlineStart')
    A.wait_for_timeout(1200)
    both(A, B, 0)
    ok(st(A)['phase'] == 'play' and st(A)['gid'] == st(B)['gid'] != '', '새 게임 시작 → 두 폰 같은 판(gid) · 유진(0) 차례', (st(A)['gid'], st(B)['gid']))

    set_bm(A, {'cash': [29000000, 10000000], 'pos': [27, 0], 'debt': [0, 0], 'loans': [0, 0], 'turn': 0})
    got = wait_until(lambda: st(B)['players'][0]['cash'] == 29000000 and st(B)['players'][0]['pos'] == 27, 5000)
    ok(bool(got), '2폰 — 유진 현금 2,900만·위치 27 동기화', (st(A)['players'][0], st(B)['players'][0]))

    do_roll(A, 1, 2)   # 유진 27 → 0 통과(+150만 → 3,050만) → 즉시 승리
    ok(bool(wait_until(lambda: st(A)['over'] and st(B)['over'], 10000)), '두 폰 모두 승리(over) 상태로 동기화된다', (st(A)['over'], st(B)['over']))
    sA, sB = st(A), st(B)
    ok(sA['winner'] == 0 and sB['winner'] == 0 and sA['kind'] == 'cash' and sB['kind'] == 'cash', '양쪽 winner 0 · kind cash', (sA['winner'], sB['winner'], sA['kind'], sB['kind']))
    ok(sA['reason'] == sB['reason'] and '보유 금액 3,000만 원 돌파!' in sA['reason'] and '유진' in sA['reason'],
       '양쪽 폰 승리 사유가 같다 (🏆 보유 금액 3,000만 원 돌파! 유진 승리!)', (sA['reason'], sB['reason']))
    ok(sA['players'] == sB['players'] and sA['netCash'][0] == 30500000, '양쪽 폰 지갑·순보유금액 동일 (유진 3,050만)', (sA['players'], sB['players']))
    mA = wait_modal(A, 6000); mB = wait_modal(B, 6000)
    ok(mA is not None and mB is not None and norm(mA['title']) == norm(mB['title']) and '3,000만 원' in mA['title'] and '유진' in mA['title'],
       '두 폰 모두 같은 승리 결과 팝업 제목', (mA and mA['title'], mB and mB['title']))
    ok(mA and mB and norm(mA['text']) == norm(mB['text']) and '보유 금액 3,000만 원' in norm(mA['text']) and '하트 코인' in norm(mA['text']),
       '두 폰 결과 팝업 본문도 같다 (보유 금액 3,000만 원 · 하트 코인)', (norm(mA['text'])[:60] if mA else None, norm(mB['text'])[:60] if mB else None))
    ok(sB['on']['finishRx'] >= 1, '은지 폰이 finish / over 브로드캐스트를 받았다', sB['on']['finishRx'])
    ok(any('3,000만 원 돌파' in l for l in sB['log']), '은지 폰 로그에도 승리 줄이 동기화됐다', sB['log'][:3])
    A.screenshot(path=SHOTS + '/390-online-win-a.png')
    B.screenshot(path=SHOTS + '/390-online-win-b.png')
    ok(not [w for w in writes], '부루마불 2폰 대전 중 Supabase DB 쓰기 0건 (Realtime Broadcast 만 사용)', [w['u'][-60:] for w in writes[:3]])

    ctxA.close(); ctxB.close()

    # ══════════════════════ F. 실제 방 무변경 · 정리 · 오류 ══════════════════════
    print('\nF. 실제 방 무변경 · 정리 · 오류')
    ok(snapshot_room('토끼와흑곰') == BEFORE_MAIN, '토끼와흑곰 실제 방 데이터 무변경', '')
    ok(snapshot_room('couple-review') == BEFORE_REVIEW, 'couple-review 방 데이터 무변경', '')
    ok(len(errors) == 0, 'JS 콘솔·페이지 오류 0건', errors[:3])

    br.close()

wipe_room(code)
left = rest('/couple_rooms?select=room_code&room_code=eq.' + urllib.parse.quote(code))
ok(not left, '테스트로 만든 임시 방(%s)을 지웠다' % code, left)

print('\n================ v69 결과: 통과 %d · 실패 %d ================' % (passes[0], len(fails)))
if fails:
    print('실패 목록:')
    for f in fails:
        print(' -', f)
    raise SystemExit(1)
print('OK  v69 흑곰팡 수정 + 부루마불 3,000만원 승리 점검 통과')
