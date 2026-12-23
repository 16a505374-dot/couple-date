# -*- coding: utf-8 -*-
"""v75 「🎲 커플 부루마불」 🏝️ 무인도 주사위 이펙트 점검 — 실브라우저(390×844) · 실제 Supabase Realtime.

  A. 혼자 테스트(solo-) 390×844 — 한 폰 같이 하기
     · 7번 칸 = 🏝️ 무인도 (기상 악화 문구 없음)
     · 3 → 7 도착: '🏝️ 무인도' 착지 팝업(2턴 · 더블이면 탈출) → skip 2
     · 무인도 차례 단추 「🏝️ 탈출 주사위 굴리기」
     · 탈출 실패(2+5): 주사위 회전(rolling · 또르르…) → 결과 폭발 문구 「🏝️ 탈출 실패 · 남은 1턴」
       → 안내 팝업 「🏝️ 무인도 — 탈출 실패」 → 남은 턴 1 · 상대 차례
     · 마지막 기회 실패(1+4): 「🏝️ 탈출 실패 · 다음 턴 출발!」 → 팝업 「다음 턴부터 출발」 → skip 0
     · 더블 탈출 성공(3+3): 결과 폭발 문구 「🏝️✨ 더블! 무인도 탈출 성공! 3 + 3 = 6」 → 7 → 13(제주) 이동
       → 더블 규칙대로 한 번 더 · 단추는 다시 「🎲 주사위 굴리기」
     · 가로 넘침 0 · JS 콘솔 오류 0
  B. 2폰 실시간 (임시 방 · me=a 유진 / me=b 은지) — 같은 bluemarble:${code} 채널
     · 유진 무인도 차례 탈출 실패 → 은지 폰에서도 주사위 회전 · 같은 결과 문구 · 같은 안내 팝업이 뜨고
       두 폰 모두 skip 1 · 은지 차례로 동기화
     · 은지 무인도 차례 더블 탈출 성공 → 유진 폰에서도 주사위 회전 · 「🏝️✨ 더블! 무인도 탈출 성공! 4 + 4 = 8」
       · 8칸 이동(7 → 15 전주) · skip 0 · 한 번 더 모두 같은 상태로 동기화
     · 게임 중 DB 쓰기 0 · 다른 방(토끼와흑곰·couple-review) 접근 0 · 테스트 방 정리 · JS 오류 0

실행: python3 test/v75-bluemarble-island-playwright.py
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
PORT = 8958
BASE = os.environ.get('CD_BASE', 'http://127.0.0.1:%d/index.html' % PORT)
SHOTS = '/workspace/tmp/v75shots'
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


def norm(s):
    return re.sub(r'\s+', ' ', (s or '')).strip()


def st(pg):
    return pg.evaluate("() => window.__bmState()")


def wait_until(fn, timeout=5000, step=60):
    end = time.time() + timeout / 1000.0
    while time.time() < end:
        v = fn()
        if v:
            return v
        time.sleep(step / 1000.0)
    return None


def modal_info(pg):
    return pg.evaluate("""() => { const m = document.getElementById('bmModal');
      if (!m || !m.classList.contains('on')) return null;
      const q = function (s) { const e = m.querySelector(s); return e ? e.innerText : ''; };
      return { title: q('h4'), text: q('.bm-mbody'),
               btns: [...m.querySelectorAll('[data-bm-pick]')].map(b => ({ i: b.getAttribute('data-bm-pick'), t: b.innerText.trim(), cls: b.className })) }; }""")


def wait_modal(pg, timeout=12000):
    end = time.time() + timeout / 1000.0
    while time.time() < end:
        m = modal_info(pg)
        if m:
            return m
        pg.wait_for_timeout(80)
    return None


def click_pick(pg, idx=0):
    pg.evaluate("(i) => { const b = document.querySelector('#bmModal [data-bm-pick=\\\"' + i + '\\\"]'); if (b) b.click(); }", idx)


def modal_closed(pg):
    return pg.evaluate("() => { const m = document.getElementById('bmModal'); return !(m && m.classList.contains('on')); }")


def wait_idle(pg, timeout=14000):
    end = time.time() + timeout / 1000.0
    s = st(pg)
    while time.time() < end:
        s = st(pg)
        if (not s['busy']) and (not s['over']) and modal_info(pg) is None:
            return s
        pg.wait_for_timeout(100)
    return s


def roll_btn(pg):
    box = pg.locator('#bmRoll').bounding_box()
    return box['x'] + box['width'] / 2.0, box['y'] + box['height'] / 2.0


def do_roll(pg, d1=None, d2=None, hold_ms=220):
    if d1 is not None:
        pg.evaluate("([a, b]) => window.__bmForceDice(a, b)", [d1, d2])
    cx, cy = roll_btn(pg)
    pg.mouse.move(cx, cy)
    pg.mouse.down()
    pg.wait_for_timeout(hold_ms)
    pg.mouse.up()


def fx_label(pg):
    return pg.evaluate("() => { const e = document.querySelector('#bmDices .bm-fx em'); return e ? e.textContent : ''; }")


def dice_rolling(pg):
    return pg.evaluate("""() => ({ r0: document.getElementById('bmDie0') ? document.getElementById('bmDie0').classList.contains('rolling') : false,
      r1: document.getElementById('bmDie1') ? document.getElementById('bmDie1').classList.contains('rolling') : false,
      box: document.getElementById('bmDices') ? document.getElementById('bmDices').classList.contains('roll') : false,
      btn: document.getElementById('bmRoll') ? document.getElementById('bmRoll').textContent : '' })""")


def btn_text(pg):
    return norm(pg.evaluate("() => { const b = document.getElementById('bmRoll'); return b ? b.textContent : ''; }"))


def dice_eyes(pg):
    return pg.evaluate("() => [0, 1].map(i => document.getElementById('bmDie' + i).getAttribute('aria-label'))")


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


def enter_solo(pg):
    pg.goto(BASE)
    pg.wait_for_selector('#btnSoloTest', timeout=30000)
    pg.wait_for_timeout(300)
    pg.click('#btnSoloTest')
    pg.wait_for_selector('#views:not([hidden])', timeout=30000)
    pg.wait_for_timeout(2400)
    pg.evaluate("() => document.querySelector('#gameCard .mini-card.game').click()")
    pg.wait_for_timeout(800)
    pg.click('#gameSwitch button[data-gm="bm"]')
    pg.wait_for_timeout(600)


def enter_bm_room(pg, code, pin, me):
    pg.goto(BASE + '?room=' + code + '&pin=' + pin + '&me=' + me)
    pg.wait_for_selector('#views:not([hidden])', timeout=30000)
    pg.wait_for_timeout(2400)
    pg.evaluate("() => document.querySelector('#gameCard .mini-card.game').click()")
    pg.wait_for_timeout(800)
    pg.click('#gameSwitch button[data-gm="bm"]')
    pg.wait_for_timeout(600)


BEFORE_MAIN = snapshot_room('토끼와흑곰')
BEFORE_REVIEW = snapshot_room('couple-review')

errors = []
writes = []
reqs = []

with sync_playwright() as p:
    br = p.chromium.launch(args=['--disable-dev-shm-usage', '--mute-audio'])

    def mk(w=390, h=844, tag=''):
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

    # ════════════════════════════════════════════════════════════════════
    print('\nA. 혼자 테스트(solo-) 390×844 — 🏝️ 무인도 주사위 이펙트')
    ctx, pg = mk(390, 844, '[A]')
    enter_solo(pg)
    code_solo = pg.evaluate("() => localStorage.getItem('cd_room')")
    created.append(code_solo)
    ok(bool(code_solo) and code_solo.startswith('solo-'), '혼자 테스트 방(solo-)으로 입장', code_solo)
    ok(pg.is_visible('#bmOv'), '부루마불 오버레이 열림')
    pg.click('[data-bm-mode="local"]')
    wait_until(lambda: st(pg)['phase'] == 'play', 4000)
    pg.wait_for_timeout(400)

    cell7 = norm(pg.evaluate("() => { const c = document.querySelector('[data-bm-cell=\\\"7\\\"]'); return c ? (c.innerText + ' ' + (c.getAttribute('title') || '')) : ''; }"))
    board_tx = norm(pg.evaluate("() => document.getElementById('bmBoard').innerText"))
    ok('무인도' in cell7 and '🏝️' in cell7, '7번 칸 = 🏝️ 무인도', cell7[:60])
    ok('기상' not in board_tx and '결항' not in board_tx, '보드판에 기상 악화·결항 문구 없음', board_tx[:80])

    print('\nA1. 3 → 7 무인도 착지 — 안내 팝업 · skip 2')
    pg.evaluate("() => window.__bmSet({ pos: [3, 0], turn: 0 })")
    pg.wait_for_timeout(250)
    do_roll(pg, 1, 3)
    m = wait_modal(pg)
    ok(m is not None and '무인도' in m['title'] and '🏝️' in m['title'], '무인도 착지 팝업 제목 「🏝️ 무인도」', m and m['title'])
    ok(m and '2턴' in m['text'] and '더블' in m['text'] and '탈출' in m['text'], '착지 팝업 — 2턴 갇힘 · 더블이면 탈출 안내', m and m['text'][:100])
    pg.screenshot(path=SHOTS + '/390-a-land-island.png')
    click_pick(pg, 0)
    s = wait_idle(pg)
    ok(s['players'][0]['pos'] == 7 and s['players'][0]['skip'] == 2 and s['turn'] == 1,
       '무인도 도착 — pos 7 · skip 2 · 상대 차례', s['players'][0])
    ok(any('무인도에 갇혔' in l for l in s['log']), '로그 — 🏝️ 무인도에 갇혔어요', s['log'][:2])

    print('\nA2. 무인도 차례 단추 「🏝️ 탈출 주사위 굴리기」')
    pg.evaluate("() => window.__bmSet({ turn: 0 })")
    pg.wait_for_timeout(300)
    bt = btn_text(pg)
    ok('탈출 주사위' in bt and '🏝️' in bt, '무인도에 갇힌 내 차례 단추 = 「🏝️ 탈출 주사위 굴리기」', bt)
    pg.screenshot(path=SHOTS + '/390-b-island-turn.png')

    print('\nA3. 탈출 실패(2+5) — 주사위 회전 → 결과 문구 → 남은 1턴 안내')
    do_roll(pg, 2, 5)
    seen_roll = wait_until(lambda: dice_rolling(pg) if dice_rolling(pg)['r0'] else None, 1400, 30)
    ok(bool(seen_roll) and seen_roll['box'] and seen_roll['r1'], '무인도 주사위가 일반 턴처럼 회전(rolling · bm-dices.roll)', seen_roll)
    ok(bool(seen_roll) and '또르르' in seen_roll['btn'], '굴리는 동안 단추 「🎲 또르르…」', seen_roll and seen_roll['btn'])
    pg.screenshot(path=SHOTS + '/390-c-island-fail-rolling.png')
    lab = wait_until(lambda: fx_label(pg) if fx_label(pg) else None, 3000, 40)
    ok(lab == '🏝️ 탈출 실패 · 남은 1턴', '결과 폭발 문구 「🏝️ 탈출 실패 · 남은 1턴」', lab)
    pg.screenshot(path=SHOTS + '/390-d-island-fail-fx.png')
    ok(dice_eyes(pg) == ['주사위 2', '주사위 5'], '주사위 눈 2 · 5 로 멈춤', dice_eyes(pg))
    m = wait_modal(pg)
    ok(m is not None and m['title'] == '🏝️ 무인도 — 탈출 실패', '안내 팝업 「🏝️ 무인도 — 탈출 실패」', m and m['title'])
    ok(m and '2 + 5' in m['text'] and '남은 1턴' in m['text'] and '더블' in m['text'], '팝업 본문 — 2 + 5 · 더블 아님 · 남은 1턴', m and m['text'][:120])
    pg.screenshot(path=SHOTS + '/390-e-island-fail-modal.png')
    click_pick(pg, 0)
    s = wait_idle(pg)
    ok(s['players'][0]['skip'] == 1 and s['players'][0]['pos'] == 7 and s['turn'] == 1, '탈출 실패 — skip 1 · 자리 그대로(7) · 상대 차례', (s['players'][0], s['turn']))
    ok(any('무인도 탈출 실패' in l and '남은 1턴' in l for l in s['log']), '로그 — 무인도 탈출 실패 (남은 1턴)', s['log'][:2])

    print('\nA4. 마지막 기회 실패(1+4) — 「다음 턴부터 출발」 안내')
    pg.evaluate("() => window.__bmSet({ turn: 0 })")
    pg.wait_for_timeout(250)
    do_roll(pg, 1, 4)
    lab = wait_until(lambda: fx_label(pg) if fx_label(pg) else None, 3000, 40)
    ok(lab == '🏝️ 탈출 실패 · 다음 턴 출발!', '결과 문구 「🏝️ 탈출 실패 · 다음 턴 출발!」', lab)
    m = wait_modal(pg)
    ok(m is not None and m['title'] == '🏝️ 무인도 — 탈출 실패' and '다음 턴부터 출발' in m['text'], '마지막 기회 팝업 — 「다음 턴부터 출발」', m and (m['title'], m['text'][-50:]))
    click_pick(pg, 0)
    s = wait_idle(pg)
    ok(s['players'][0]['skip'] == 0 and s['turn'] == 1, '마지막 기회를 보내 skip 0 · 상대 차례', (s['players'][0]['skip'], s['turn']))

    print('\nA5. 더블 탈출 성공(3+3) — 🏝️✨ 결과 문구 → 6칸 이동 → 한 번 더')
    pg.evaluate("() => window.__bmSet({ pos: [7, 0], skip: [2, 0], turn: 0 })")
    pg.wait_for_timeout(250)
    do_roll(pg, 3, 3)
    seen_roll = wait_until(lambda: dice_rolling(pg) if dice_rolling(pg)['r0'] else None, 1400, 30)
    ok(bool(seen_roll) and seen_roll['box'], '탈출 성공 굴림도 주사위 회전', seen_roll)
    lab = wait_until(lambda: fx_label(pg) if fx_label(pg) else None, 3000, 40)
    ok(lab == '🏝️✨ 더블! 무인도 탈출 성공! 3 + 3 = 6', '결과 폭발 문구 「🏝️✨ 더블! 무인도 탈출 성공! 3 + 3 = 6」', lab)
    pg.screenshot(path=SHOTS + '/390-f-island-escape-fx.png')
    m = wait_modal(pg, 14000)
    ok(m is not None and ('매입' in m['title'] or '안 사기' in ' '.join(b['t'] for b in m['btns'])) and '제주' in (m['title'] + m['text']),
       '6칸 이동한 13번(제주) 착지 팝업', m and m['title'])
    pg.screenshot(path=SHOTS + '/390-g-island-escape-land.png')
    click_pick(pg, 1)   # 안 사기
    pg.wait_for_timeout(400)
    if modal_info(pg) is not None:
        click_pick(pg, 0)
    s = wait_idle(pg, 14000)
    ok(s['players'][0]['pos'] == 13 and s['players'][0]['skip'] == 0, '무인도 탈출 — 7 → 13(제주) 이동 · skip 0', (s['players'][0]['pos'], s['players'][0]['skip']))
    ok(s['dbl'] == 1 and s['turn'] == 0, '더블 규칙대로 한 번 더(같은 사람 차례 · dbl 1)', (s['dbl'], s['turn']))
    ok(any('무인도 탈출 성공' in l for l in s['log']) and any('한 번 더 굴려요' in l for l in s['log']), '로그 — 무인도 탈출 성공 + 한 번 더', s['log'][:3])
    bt2 = btn_text(pg)
    ok(bt2 == '🎲 주사위 굴리기', '탈출 후 단추는 다시 「🎲 주사위 굴리기」', bt2)
    pg.screenshot(path=SHOTS + '/390-h-island-escaped.png')
    bad, r = overflow(pg)
    ok(not bad, '390px 무인도 화면 가로 넘침 0', r)
    ctx.close()

    # ════════════════════════════════════════════════════════════════════
    print('\nB. 2폰 실시간 — 임시 방에서 me=a 유진 / me=b 은지')
    code = make_room('bm75', '7753', '유진 🐻', '은지 🐰')
    print('  임시 방:', code)
    ctxA, A = mk(390, 844, '[A]')
    ctxB, B = mk(390, 844, '[B]')
    enter_bm_room(A, code, '7753', 'a')
    enter_bm_room(B, code, '7753', 'b')
    wait_until(lambda: st(A)['on']['joined'] and st(B)['on']['joined'], 8000)
    wait_until(lambda: st(A)['on']['peerOnline'] and st(B)['on']['peerOnline'], 8000)
    ok(st(A)['on']['peerOnline'] and st(B)['on']['peerOnline'], '두 폰이 bluemarble 채널에서 서로를 본다(Presence)')
    A.click('[data-bm-mode="online"]')
    wait_until(lambda: st(A)['phase'] == 'lobby', 4000)
    B.click('[data-bm-mode="online"]')
    wait_until(lambda: st(B)['phase'] == 'lobby', 4000)
    A.click('#bmOnlineStart')
    wait_until(lambda: st(A)['phase'] == 'play' and st(B)['phase'] == 'play' and st(B)['gid'] == st(A)['gid'], 6000)
    ok(st(A)['phase'] == 'play' and st(B)['phase'] == 'play' and st(A)['gid'] == st(B)['gid'], '두 폰이 같은 판에 들어왔다', (st(A)['gid'], st(B)['gid']))
    pg_w0 = len(writes)

    print('\nB1. 유진(me=a) 무인도 차례 탈출 실패(2+5) → 은지 폰에 주사위 회전 · 결과 문구 · 팝업 동기화')
    A.evaluate("() => window.__bmSet({ pos: [7, 0], skip: [2, 0], turn: 0 })")
    got = wait_until(lambda: st(B)['players'][0]['skip'] == 2 and st(B)['players'][0]['pos'] == 7 and st(B)['turn'] == 0, 6000)
    ok(bool(got), '은지 폰에 유진의 무인도 상태(skip 2 · pos 7 · 차례)가 동기화됐다', st(B)['players'][0])
    A.wait_for_timeout(200)
    do_roll(A, 2, 5)
    b_roll = wait_until(lambda: dice_rolling(B) if dice_rolling(B)['r0'] else None, 2000, 30)
    ok(bool(b_roll) and b_roll['box'] and b_roll['r1'], '은지 폰에서도 주사위가 회전(상대 폰 동기화)', b_roll)
    b_lab = wait_until(lambda: fx_label(B) if fx_label(B) else None, 3000, 40)
    ok(b_lab == '🏝️ 탈출 실패 · 남은 1턴', '은지 폰에도 같은 결과 문구 「🏝️ 탈출 실패 · 남은 1턴」', b_lab)
    B.screenshot(path=SHOTS + '/390-i-b-mirror-fail-fx.png')
    a_lab = wait_until(lambda: fx_label(A) if fx_label(A) else None, 3000, 40)
    ok(a_lab == '🏝️ 탈출 실패 · 남은 1턴', '유진 폰 결과 문구 동일', a_lab)
    mb = wait_modal(B)
    ok(mb is not None and mb['title'] == '🏝️ 무인도 — 탈출 실패' and '남은 1턴' in mb['text'],
       '은지 폰에도 「🏝️ 무인도 — 탈출 실패」 안내 팝업이 떴다', mb and mb['title'])
    B.screenshot(path=SHOTS + '/390-j-b-mirror-fail-modal.png')
    ma = wait_modal(A)
    ok(ma is not None and ma['title'] == '🏝️ 무인도 — 탈출 실패', '유진 폰에도 같은 안내 팝업', ma and ma['title'])
    click_pick(A, 0)
    got = wait_until(lambda: st(A)['turn'] == 1 and st(B)['turn'] == 1 and st(A)['players'][0]['skip'] == 1 and st(B)['players'][0]['skip'] == 1, 6000)
    ok(bool(got), '두 폰 모두 turn 1 · 유진 skip 1 로 동기화', (st(A)['turn'], st(A)['players'][0]['skip'], st(B)['turn'], st(B)['players'][0]['skip']))
    ok(any('무인도 탈출 실패' in l and '남은 1턴' in l for l in st(B)['log']), '은지 폰 로그에도 무인도 탈출 실패', st(B)['log'][:2])
    if modal_info(B) is not None:
        click_pick(B, 0)
    B.wait_for_timeout(300)

    print('\nB2. 은지(me=b) 무인도 차례 더블 탈출 성공(4+4) → 유진 폰에 같은 문구 · 8칸 이동 · 한 번 더')
    B.evaluate("() => window.__bmSet({ pos: [0, 7], skip: [0, 2], turn: 1 })")
    got = wait_until(lambda: st(A)['players'][1]['skip'] == 2 and st(A)['players'][1]['pos'] == 7 and st(A)['turn'] == 1, 6000)
    ok(bool(got), '유진 폰에 은지의 무인도 상태(skip 2 · pos 7 · 차례)가 동기화됐다', st(A)['players'][1])
    B.wait_for_timeout(250)
    b_btn = btn_text(B)
    ok('탈출 주사위' in b_btn, '은지 차례 탈출 단추 = 「🏝️ 탈출 주사위 굴리기」', b_btn)
    B.screenshot(path=SHOTS + '/390-o-b-island-turn.png')
    do_roll(B, 4, 4)
    a_roll = wait_until(lambda: dice_rolling(A) if dice_rolling(A)['r0'] else None, 2000, 30)
    ok(bool(a_roll) and a_roll['box'] and a_roll['r1'], '유진 폰에서도 은지의 탈출 주사위가 회전', a_roll)
    a_lab2 = wait_until(lambda: fx_label(A) if fx_label(A) else None, 3000, 40)
    ok(a_lab2 == '🏝️✨ 더블! 무인도 탈출 성공! 4 + 4 = 8', '유진 폰에 「🏝️✨ 더블! 무인도 탈출 성공! 4 + 4 = 8」', a_lab2)
    A.screenshot(path=SHOTS + '/390-k-a-mirror-escape-fx.png')
    b_lab2 = wait_until(lambda: fx_label(B) if fx_label(B) else None, 3000, 40)
    ok(b_lab2 == '🏝️✨ 더블! 무인도 탈출 성공! 4 + 4 = 8', '은지 폰에도 같은 탈출 성공 문구', b_lab2)
    mb2 = wait_modal(B, 16000)
    ok(mb2 is not None and ('매입' in mb2['title'] or '제주' in (mb2['title'] + mb2['text']) or '전주' in (mb2['title'] + mb2['text'])),
       '은지 7 → 15(전주) 이동 후 착지 팝업', mb2 and mb2['title'])
    B.screenshot(path=SHOTS + '/390-l-b-escape-land.png')
    click_pick(B, 1)   # 안 사기
    B.wait_for_timeout(400)
    if modal_info(B) is not None:
        click_pick(B, 0)
    got = wait_until(lambda: st(B)['players'][1]['pos'] == 15 and st(B)['players'][1]['skip'] == 0 and st(B)['dbl'] == 1
                     and st(A)['players'][1]['pos'] == 15 and st(A)['players'][1]['skip'] == 0 and st(A)['dbl'] == 1, 14000)
    ok(bool(got), '두 폰 모두 은지 pos 15 · skip 0 · dbl 1(한 번 더) 동기화',
       (st(A)['players'][1], st(A)['turn'], st(A)['dbl'], st(B)['players'][1], st(B)['turn'], st(B)['dbl']))
    ok(st(A)['turn'] == 1 and st(B)['turn'] == 1, '두 폰 모두 은지 차례 유지(더블 한 번 더)', (st(A)['turn'], st(B)['turn']))
    ok(any('무인도 탈출 성공' in l for l in st(A)['log']), '유진 폰 로그에도 은지의 무인도 탈출 성공', st(A)['log'][:3])
    A.screenshot(path=SHOTS + '/390-m-a-after-escape.png')
    B.screenshot(path=SHOTS + '/390-n-b-after-escape.png')
    badA, rA = overflow(A); badB, rB = overflow(B)
    ok(not badA and not badB, '390px 두 폰 가로 넘침 0', (rA, rB))

    print('\nB3. 게임 중 DB 쓰기 0 · 다른 방 접근 0')
    ok(len(writes[pg_w0:]) == 0, '무인도 주사위 주고받기 중 DB 쓰기 0건 (Realtime 브로드캐스트만)', writes[pg_w0:][:3])
    ok(not any(('토끼와흑곰' in r['u'] or 'couple-review' in r['u'] or '토끼와흑곰' in r['b'] or 'couple-review' in r['b']) for r in reqs),
       '유진님·은지님 실제 방(토끼와흑곰)·couple-review 접근 0건')
    ctxA.close(); ctxB.close()

    ok(len(errors) == 0, 'JS 콘솔 오류 0건', errors[:5])
    br.close()

print('\nC. 격리 확인')
AFTER_MAIN = snapshot_room('토끼와흑곰')
AFTER_REVIEW = snapshot_room('couple-review')
ok(BEFORE_MAIN == AFTER_MAIN, '유진님·은지님 실제 방(토끼와흑곰) 데이터 변화 0')
ok(BEFORE_REVIEW == AFTER_REVIEW, '심사용 방(couple-review) 데이터 변화 0')

print('\n검사 통과 %d · 실패 %d' % (passes[0], len(fails)))
for f in fails:
    print('  ❌', f)
print('스크린샷:', SHOTS)
raise SystemExit(1 if fails else 0)
