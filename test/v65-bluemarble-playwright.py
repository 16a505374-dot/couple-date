# -*- coding: utf-8 -*-
"""v65 「🎲 커플 부루마불 — 우리 둘 여행 보드」 점검 — 실브라우저 · 실제 Supabase.

  A. 게임 화면 입구 (390×844)
     · 흑곰팡 오버레이 전환 바 · 복권 오버레이 전환 바에 「🎲 부루마불」 단추
     · 누르면 커플 부루마불 화면이 열리고 모드 2개(같이 하기 2인 한 폰 · AI 짝꿍과 대결 1인)
  B. 보드 구성
     · 28칸: 여행 출발 · 국내 여행지 10(해운대·동성로·하회마을·진주 남강·거제·여수·한옥마을·안목해변·영금정·일출봉)
       · 근교·해외 10(남이섬·전주·동피랑·자라섬·후쿠오카·오사카·도쿄·삿포로·다낭·타이베이)
       · 황금 여행지 2(파리·뉴욕) · 여행 황금열쇠×2 · 비행기 결항 · 환승 라운지 · 여행 적금
     · 🐻/🐰 두 말이 출발 칸에 서 있고, 지갑 2개 · 주사위 2개 · 주사위 굴리기 단추
  C. 짧은 탭 — 가벼운 굴림(15~35%), MAX 배지·화면 흔들림 없음 · 말이 주사위 합만큼 이동
  D. 꾹 누르기 — 100% MAX RAGE! (게이지 100% · 단추 '🔥 MAX! 손 떼면 발사' · 보드 r3)
     → 손 떼면 🔥 MAX RAGE! 배지 + 불꽃·하트 폭발 + 보너스 +2칸(주사위 합 +2칸 이동)
  E. 칸 이벤트
     · 🗝️ 여행 황금열쇠(카드) · 🏷️ 여행지 매입(1단계 글램핑장까지 한 번에) · 🏗️ 내 여행지 증축
     · 💸 상대 여행지 통행료 + 💞 애정 미션 · 🛑 비행기 결항(2턴 쉬기) · ✈️ 환승 라운지(파리로 이동)
     · 💰 여행 적금 · 🧳 여행 출발 통과(+100만원)
  F. 🤖 AI 짝꿍 모드 — AI 차례가 되면 스스로 굴리고 턴이 돌아온다
  G. 💬 톡에 공유 — 지금 방(솔로 방) 톡에만 결과 한 줄 · 다른 방은 그대로
  H. 320×568 — 메뉴 · 보드 · 매입 팝업 가로 넘침 0 · JS 오류 0
  I. 격리 — 게임 중 다른 방(토끼와흑곰·couple-review) 접근 0 · DB 쓰기는 톡 공유 1건뿐

테스트로 만든 솔로 방은 끝나면 지운다.
"""
import atexit
import functools
import json
import os
import threading
import time
import urllib.parse
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

os.environ['LD_LIBRARY_PATH'] = ('/workspace/.local/chromelibs-root/usr/lib/x86_64-linux-gnu:'
                                 '/workspace/.local/chromelibs-root/lib/x86_64-linux-gnu')
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8937
BASE = 'http://127.0.0.1:%d/index.html' % PORT
SHOTS = '/workspace/tmp/v65shots'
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


def state(pg):
    return pg.evaluate("() => window.__bmState()")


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
        pg.wait_for_timeout(100)
    return None


def click_pick(pg, idx=0):
    pg.evaluate("(i) => { const b = document.querySelector('#bmModal [data-bm-pick=\"' + i + '\"]'); if (b) b.click(); }", idx)


def wait_idle(pg, timeout=14000):
    end = time.time() + timeout / 1000.0
    st = state(pg)
    while time.time() < end:
        st = state(pg)
        if (not st['busy']) and (not st['over']) and modal_info(pg) is None:
            return st
        pg.wait_for_timeout(110)
    return st


def roll_btn(pg):
    box = pg.locator('#bmRoll').bounding_box()
    return box['x'] + box['width'] / 2.0, box['y'] + box['height'] / 2.0


def do_roll(pg, d1=None, d2=None, hold_ms=260, max_rage=False):
    """주사위 단추를 누른다. d1·d2 를 주면 __bmForceDice 로 눈을 고정한다."""
    if d1 is not None:
        pg.evaluate("([a, b]) => window.__bmForceDice(a, b)", [d1, d2])
    cx, cy = roll_btn(pg)
    pg.mouse.move(cx, cy)
    pg.mouse.down()
    pg.wait_for_timeout(1350 if max_rage else hold_ms)
    pg.mouse.up()


def dice_for(sumv):
    pairs = {3: (1, 2), 4: (1, 3), 5: (1, 4), 6: (1, 5), 7: (1, 6), 8: (2, 6), 9: (3, 6), 10: (4, 6), 11: (5, 6)}
    return pairs[sumv]


def steps_to(st, target):
    p = st['turn']
    pos = st['players'][p]['pos']
    s = (target - pos) % 28
    if s < 2:
        s += 28
    return s


BEFORE_MAIN = snapshot_room('토끼와흑곰')
BEFORE_REVIEW = snapshot_room('couple-review')

errors = []
writes = []

with sync_playwright() as p:
    br = p.chromium.launch(args=['--disable-dev-shm-usage', '--mute-audio'])

    # ── 솔로 방 하나 만들고 바로 입장 (URL 세션) ──
    code = 'solo-bm%06d' % (int(time.time()) % 1000000)
    pin = '7741'
    rest('/couple_rooms', 'POST', {'room_code': code, 'pin': pin, 'nick_a': '테스터', 'nick_b': '테스트 짝꿍',
                                   'start_date': '2026-12-20', 'last_period': '', 'cycle_len': 28, 'period_len': 5},
         prefer='return=minimal')
    created.append(code)
    URL = BASE + '?room=' + code + '&pin=' + pin + '&me=a'

    ctx = br.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                         is_mobile=True, has_touch=True, service_workers='block')
    pg = ctx.new_page()
    reqs = []

    def _on_req(r):
        u = r.url
        if 'supabase.co/rest/v1' in u or 'supabase.co/functions/v1' in u:
            reqs.append({'m': r.method, 'u': u, 'b': r.post_data or ''})
            if r.method in ('POST', 'PATCH', 'PUT', 'DELETE'):
                writes.append({'m': r.method, 'u': u, 'b': r.post_data or ''})
    pg.on('request', _on_req)
    pg.on('console', lambda m: errors.append('console: ' + m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    pg.goto(URL)
    pg.wait_for_selector('#views:not([hidden])', timeout=30000)
    pg.wait_for_timeout(2600)

    print('A. 게임 화면 입구 — 흑곰팡·복권 전환 바의 「🎲 부루마불」 (390×844)')
    pg.evaluate("() => document.querySelector('#gameCard .mini-card.game').click()")
    pg.wait_for_timeout(800)
    ok(pg.is_visible('#gameOv'), '홈 게임 카드 → 흑곰팡 화면이 열린다')
    ok(pg.is_visible('#gameSwitch button[data-gm="bm"]'), '흑곰팡 전환 바에 「🎲 부루마불」 단추가 있다')
    ok('부루마불' in pg.inner_text('#gameSwitch button[data-gm="bm"]'), '단추 이름이 「부루마불」', pg.inner_text('#gameSwitch button[data-gm="bm"]'))
    pg.screenshot(path=SHOTS + '/390-a-game-switch.png')
    pg.click('#gameSwitch button[data-gm="bm"]')
    pg.wait_for_timeout(600)
    ok(pg.is_visible('#bmOv'), '「🎲 부루마불」을 누르면 커플 부루마불 화면이 열린다')
    ok(pg.is_hidden('#gameOv'), '흑곰팡 화면은 뒤로 물러난다')
    menu_txt = pg.inner_text('#bmBody')
    ok('커플 부루마불' in menu_txt and '우리 둘 여행 보드' in menu_txt, '메뉴에 제목 · 여행 보드 안내', menu_txt[:60])
    ok(pg.is_visible('[data-bm-mode="local"]') and '같이 하기' in pg.inner_text('[data-bm-mode="local"]'), '「같이 하기 (2인 한 폰)」 모드 단추')
    ok(pg.is_visible('[data-bm-mode="ai"]') and 'AI 짝꿍' in pg.inner_text('[data-bm-mode="ai"]'), '「AI 짝꿍과 대결 (1인)」 모드 단추')
    ok('여행자금' in menu_txt and 'MAX RAGE' in menu_txt, '놀이 방법에 여행자금 · MAX RAGE 안내')
    d = pg.evaluate("() => ({doc: document.documentElement.scrollWidth - innerWidth, app: document.getElementById('app').scrollWidth - document.getElementById('app').clientWidth, body: document.getElementById('bmBody').scrollWidth - document.getElementById('bmBody').clientWidth})")
    ok(d['doc'] <= 1 and d['app'] <= 1 and d['body'] <= 1, '메뉴 화면 가로 넘침 0', d)
    pg.screenshot(path=SHOTS + '/390-b-menu.png')

    print('\nB. 보드 구성 — 여행 테마 28칸 · 두 말 · 지갑 · 주사위')
    pg.click('[data-bm-mode="local"]')
    pg.wait_for_timeout(700)
    cells = pg.evaluate("""() => [...document.querySelectorAll('[data-bm-cell]')].map(c => ({
        i: Number(c.getAttribute('data-bm-cell')), t: c.innerText.replace(/\\s+/g, ' ').trim(), cls: c.className,
        r: c.style.gridRow, col: c.style.gridColumn }))""")
    ok(len(cells) == 28, '보드 칸이 28개', len(cells))
    names = ' | '.join(c['t'] for c in cells)
    for want in ['해운대', '동성로', '하회마을', '진주 남강', '거제', '여수', '안목해변', '일출봉',
                 '후쿠오카', '오사카', '도쿄', '삿포로', '다낭', '타이베이', '파리', '뉴욕', '남이섬', '자라섬']:
        ok(want in names, '여행지 칸 「%s」' % want, names[:80])
    ok('출발' in cells[0]['t'] and '황금열쇠' in cells[3]['t'] and '황금열쇠' in cells[11]['t'], '출발(0) · 여행 황금열쇠(3·11)')
    ok('결항' in cells[7]['t'] and '환승' in cells[14]['t'] and '적금' in cells[21]['t'], '비행기 결항(7) · 환승 라운지(14) · 여행 적금(21)')
    ok('금' in cells[17]['t'] or '파리' in cells[17]['t'], '파리 = 황금 여행지(17)', cells[17]['t'])
    ok('gold' in cells[17]['cls'] and 'gold' in cells[25]['cls'] and 'corner' in cells[0]['cls'] and 'corner' in cells[7]['cls'], '황금 여행지·모서리 칸 클래스')
    ok(pg.locator('.bm-tok').count() == 2, '말(토큰) 2개', pg.locator('.bm-tok').count())
    tok_txt = pg.evaluate("() => [...document.querySelectorAll('.bm-tok')].map(t => t.textContent)")
    ok(tok_txt == ['🐰', '🐻'], '🐰·🐻 말이 세워졌다', tok_txt)
    ok(pg.locator('#bmRoll').is_enabled(), '주사위 굴리기 단추가 눌러진다')
    st = state(pg)
    ok(st['phase'] == 'play' and st['mode'] == 'local' and len(st['players']) == 2 and not st['over'], '같이 하기(2인) 상태')
    ok(st['players'][0]['name'] == '테스터' and st['players'][1]['name'] == '테스트 짝꿍', '방의 두 사람 이름으로 말이 만들어진다', [st['players'][0]['name'], st['players'][1]['name']])
    ok(st['players'][0]['cash'] == 10000000 and st['players'][1]['cash'] == 10000000, '시작 여행자금 1,000만원')
    ok(tok_txt.count('🐰') == 1 and pg.evaluate("() => document.querySelectorAll('.bm-wal').length") == 2, '지갑 2개')
    pg.screenshot(path=SHOTS + '/390-c-board-start.png')

    print('\nC. 짧은 탭 — 가벼운 굴림 (15~35%) · MAX 없음 · 말 이동')
    pg.evaluate("() => window.__bmForceDice(1, 2)")
    cx, cy = roll_btn(pg)
    pg.mouse.move(cx, cy)
    pg.mouse.down()
    pg.wait_for_timeout(70)
    mid = pg.evaluate("() => ({ rage: window.__bmState().rage, charging: document.getElementById('bmRollBox').classList.contains('charging'), btn: document.getElementById('bmRoll').textContent })")
    ok(mid['charging'] and mid['rage']['on'] and 0.02 <= mid['rage']['p'] < 0.15, '누르는 동안 게이지가 차오른다(아직 MAX 전)', mid)
    pg.mouse.up()
    pg.wait_for_timeout(40)
    light = pg.evaluate("() => ({ light: !!document.querySelector('.bm-rage-fx.light'), full: !!document.querySelector('.bm-rage-fx.full'), badge: !!document.querySelector('.rf-badge'), p: window.__bmState().rage.p, shake: document.querySelector('.bm-shell').classList.contains('bm-screen-shake') })")
    ok(light['light'] and not light['full'] and not light['badge'], '짧은 탭 → 가벼운 링·스파크만 (MAX 배지·풀 폭발 없음)', light)
    ok(0.15 <= light['p'] <= 0.35, '짧은 탭 충전 15~35%', round(light['p'], 3))
    ok(not light['shake'], '짧은 탭에는 화면 흔들림 없음')
    m = wait_modal(pg)
    ok(m is not None and '여행 황금열쇠' in m['title'], '주사위 3 → 칸 3 「여행 황금열쇠」 카드가 떴다', m and m['title'])
    before_cash = state(pg)['players'][0]['cash']
    ok(m and len(m['text']) > 6 and m['btns'] and m['btns'][0]['cls'].find('main') >= 0 and '확인' in m['btns'][0]['t'], '카드 내용과 확인 단추', m and m['text'][:40])
    click_pick(pg, 0)
    st = wait_idle(pg)
    ok(st['players'][0]['pos'] == 3, '🐰 말이 3칸(여행 황금열쇠)으로 이동', st['players'][0]['pos'])
    ok(st['players'][0]['cash'] != before_cash, '황금열쇠 금액이 반영됐다 (%s → %s)' % (before_cash, st['players'][0]['cash']))
    ok(st['turn'] == 1, '더블이 아니므로 짝꿍 차례', st['turn'])
    ok(any('여행 황금열쇠' in l for l in st['log']), '로그에 여행 황금열쇠', st['log'][:3])

    print('\nD. 꾹 누르기 — 🔥 MAX RAGE! 100% · 불꽃·하트 폭발 · 보너스 +2칸')
    st = state(pg)
    p1_before = st['players'][1]
    pg.evaluate("() => window.__bmForceDice(1, 2)")   # 1+2=3, +MAX 보너스 2 = 5칸 → 0 → 5 (거제)
    cx, cy = roll_btn(pg)
    pg.mouse.move(cx, cy)
    pg.mouse.down()
    pg.wait_for_timeout(600)
    half = pg.evaluate("() => ({ p: window.__bmState().rage.p, btn: document.getElementById('bmRoll').textContent, cls: document.getElementById('bmBoard').className })")
    ok(0.4 <= half['p'] < 1 and '레이지' in half['btn'], '꾹 누르면 게이지가 계속 차오른다', half)
    ok('raging' in half['cls'], '보드가 레이지로 달아오른다', half['cls'])
    pg.wait_for_timeout(800)       # 총 1400ms > 1100ms
    mx = pg.evaluate("""() => { const b = document.getElementById('bmRoll'); const m = document.getElementById('bmRageMax');
      return { p: window.__bmState().rage.p, maxed: window.__bmState().rage.maxed, btn: b.textContent,
               maxVis: getComputedStyle(m).opacity, fill: document.getElementById('bmRageFill').style.width,
               boxMax: document.getElementById('bmRollBox').classList.contains('max'),
               r3: document.getElementById('bmBoard').classList.contains('r3'),
               fx: !!document.querySelector('.bm-rage-fx'), shake: document.querySelector('.bm-shell').classList.contains('bm-screen-shake') }; }""")
    ok(mx['p'] >= 0.999 and mx['maxed'], '게이지 100% 도달', mx['p'])
    ok('MAX' in mx['btn'] and '손 떼면' in mx['btn'], "단추가 「🔥 MAX! 손 떼면 발사」로 바뀐다", mx['btn'])
    ok(float(mx['maxVis']) > 0.9 and mx['boxMax'] and mx['r3'], '🔥 MAX RAGE! 배지가 보이고 보드가 최대 레이지(r3)', mx)
    ok(mx['fill'] == '100%' and not mx['fx'] and not mx['shake'], '손 떼기 전에는 아직 폭발하지 않는다 (게이지 100%)', mx)
    pg.screenshot(path=SHOTS + '/390-d-max-charged.png')
    pg.mouse.up()
    pg.wait_for_timeout(50)
    blast = pg.evaluate("""() => { const fx = document.querySelector('.bm-rage-fx'); const bd = fx ? fx.querySelector('.rf-badge') : null; const bn = fx ? fx.querySelector('.rf-bonus') : null;
      return { full: !!(fx && fx.classList.contains('full')), badge: bd ? bd.textContent : '', bonus: bn ? bn.textContent : '',
               hearts: fx ? fx.querySelectorAll('.rf-sp.hr').length : 0, flames: fx ? fx.querySelectorAll('.rf-sp.fl').length : 0,
               shake: document.querySelector('.bm-shell').classList.contains('bm-screen-shake'), impact: document.getElementById('bmBoard').classList.contains('impact') }; }""")
    ok(blast['full'], '손을 떼면 풀 폭발(bm-rage-fx.full)이 터진다', blast)
    ok(blast['badge'] == '🔥 MAX RAGE!', '「🔥 MAX RAGE!」 배지', blast['badge'])
    ok('+2' in blast['bonus'], '보너스 +2칸 안내', blast['bonus'])
    ok(blast['hearts'] > 0 and blast['flames'] > 0, '불꽃(🔥)·하트(💖)가 함께 터진다', blast)
    ok(blast['impact'] and blast['shake'], '보드 임팩트 · 화면 흔들림')
    pg.screenshot(path=SHOTS + '/390-d-max-blast.png')
    m = wait_modal(pg)
    ok(m is not None and '매입' in m['title'] and '거제' in m['title'], '1+2 + 🔥보너스 2 = 5칸 → 거제 매입 팝업', m and m['title'])
    st0 = state(pg)
    ok(st0['players'][1]['pos'] == 5, '보너스 포함 5칸 이동 (0 → 5)', st0['players'][1]['pos'])
    ok(any('MAX 보너스 +2' in l for l in st0['log']), '로그에 「🔥 MAX 보너스 +2」', st0['log'][:3])
    ok(m and '바람의언덕' in m['text'] and '글램핑장' in m['text'] and '리조트' in m['text'], '매입 팝업에 여행지 설명·숙소 3단계', m and m['text'][:60])
    ok(m and len(m['btns']) == 2 and '안 사기' in m['btns'][1]['t'], '「안 사기」 선택지')
    click_pick(pg, 1)
    st = wait_idle(pg)
    ok(st['turn'] == 0 and st['owners'] == {}, '안 사기 → 주인이 없고 🐰 차례로 돌아온다', (st['turn'], st['owners']))

    print('\nE. 칸 이벤트 — 매입·증축·통행료(+애정 미션)·결항·환승·적금·출발')
    # E1. 🐰 pos3 → 칸7 비행기 결항 (1+3=4)
    st = state(pg)
    s = steps_to(st, 7)
    ok(s == 4, '🐰 3 → 7 (4칸)', s)
    d1, d2 = dice_for(s)
    do_roll(pg, d1, d2)
    m = wait_modal(pg)
    ok(m is not None and '비행기 결항' in m['title'] and '2턴' in m['text'], '🛑 비행기 결항 팝업', m and m['title'])
    click_pick(pg, 0)
    st = wait_idle(pg)
    ok(st['players'][0]['pos'] == 7 and st['players'][0]['skip'] == 2 and st['turn'] == 1, '🐰 pos 7 · 2턴 쉬기(skip=2)', st['players'][0])

    # E2. 🐻 pos5 → 칸8 여수 (1+2=3) → 1단계 글램핑장까지 한 번에 매입
    st = state(pg)
    ok(steps_to(st, 8) == 3, '🐻 5 → 8 (3칸)')
    do_roll(pg, 1, 2)
    m = wait_modal(pg)
    ok(m is not None and '매입' in m['title'] and '여수' in m['title'], '🏷️ 여수 매입 팝업', m and m['title'])
    pg.evaluate("() => { const s = document.querySelector('#bmModal [data-bm-lv=\"1\"]'); if (s) s.click(); }")
    pg.wait_for_timeout(200)
    m2 = modal_info(pg)
    ok(m2 and '🏕️' in m2['btns'][0]['t'] and '건설' in m2['btns'][0]['t'] and '159.5만' in m2['btns'][0]['t'], '1단계 글램핑장 선택 → 땅값+건설비 합계(159.5만원)', m2 and m2['btns'][0]['t'])
    ok(m2 and '159.5만원' in m2['text'] and '22만원' in m2['text'] and '33만원' in m2['text'], '합계·통행료 미리보기(통행료 1.5배: 22만 → 33만)', m2 and m2['text'].replace('\n', ' ')[-90:])
    pg.screenshot(path=SHOTS + '/390-e-buy-modal.png')
    click_pick(pg, 0)
    st = wait_idle(pg)
    ok(st['owners'].get('8') == {'p': 1, 'lv': 1}, '🐻 여수(8) 주인 · 글램핑장(1단계)', st['owners'].get('8'))
    ok(st['players'][1]['cash'] == 10000000 - 1595000, '🐻 지갑 1,595,000원 차감', st['players'][1]['cash'])
    ok(st['turn'] == 0, '🐰 차례')
    own_dom = pg.evaluate("() => { const c = document.querySelector('[data-bm-cell=\"8\"]'); return { own: c.getAttribute('data-own'), cls: c.className, txt: c.innerText.replace(/\\s+/g,' ') }; }")
    ok(own_dom['own'] == '1' and 'own' in own_dom['cls'] and '🏕️' in own_dom['txt'], '보드 칸에 주인 색 테두리·글램핑장 배지', own_dom)

    # E3. 🐰 결항 1턴 소비
    do_roll(pg)
    st = wait_idle(pg)
    ok(st['players'][0]['skip'] == 1 and st['players'][0]['pos'] == 7 and st['turn'] == 1, '🐰 결항 1턴째 — 쉬어가고 🐻 차례', st['players'][0])

    # E4. 🐻 pos8 → 칸11 황금열쇠 (1+2=3)
    st = state(pg)
    ok(steps_to(st, 11) == 3, '🐻 8 → 11 (3칸)')
    do_roll(pg, 1, 2)
    m = wait_modal(pg)
    ok(m is not None and '여행 황금열쇠' in m['title'], '🗝️ 여행 황금열쇠(11)', m and m['title'])
    click_pick(pg, 0)
    st = wait_idle(pg)
    ok(st['players'][1]['pos'] == 11 and st['turn'] == 0, '🐻 pos 11 · 🐰 차례')

    # E5. 🐰 결항 2턴째
    do_roll(pg)
    st = wait_idle(pg)
    ok(st['players'][0]['skip'] == 0 and st['turn'] == 1, '🐰 결항 2턴째 — 이제 다 쉬었다', st['players'][0])

    # E6. 🐻 pos11 → 칸14 환승 라운지 (1+2=3) → 파리(17)로 이동 → 황금 여행지 팝업
    st = state(pg)
    ok(steps_to(st, 14) == 3, '🐻 11 → 14 (3칸)')
    do_roll(pg, 1, 2)
    m = wait_modal(pg)
    ok(m is not None and '환승 라운지' in m['title'], '✈️ 환승 라운지 팝업', m and m['title'])
    chips = pg.evaluate("() => [...document.querySelectorAll('#bmModal [data-bm-transit]')].map(b => b.getAttribute('data-bm-transit'))")
    ok(len(chips) == 22 and '17' in chips and '25' in chips, '여행지 22곳 중 골라 이동(파리·뉴욕 포함)', len(chips))
    pg.screenshot(path=SHOTS + '/390-e-transit.png')
    pg.evaluate("() => document.querySelector('#bmModal [data-bm-transit=\"17\"]').click()")
    m = wait_modal(pg)
    ok(m is not None and '파리' in m['title'] and '황금 여행지' in m['text'], '파리(17) → 👑 황금 여행지 매입 팝업', m and m['title'])
    ok(m and '파리 에펠탑' in m['text'] and '320만' in m['text'], '황금 여행지 설명·매입가 320만원', m and m['text'].replace('\n', ' ')[:70])
    click_pick(pg, 1)
    st = wait_idle(pg)
    ok(st['players'][1]['pos'] == 17 and st['turn'] == 0, '🐻 파리 도착 · 🐰 차례', st['players'][1]['pos'])

    # E7. 🐰 pos7 → 칸10 강릉 (1+2=3) → 바로 매입(0단계)
    st = state(pg)
    ok(steps_to(st, 10) == 3, '🐰 7 → 10 (3칸)')
    do_roll(pg, 1, 2)
    m = wait_modal(pg)
    ok(m is not None and '매입' in m['title'] and '안목해변' in m['title'], '🏷️ 강릉 안목해변 매입 팝업', m and m['title'])
    click_pick(pg, 0)
    st = wait_idle(pg)
    ok(st['owners'].get('10') == {'p': 0, 'lv': 0}, '🐰 강릉(10) 주인', st['owners'].get('10'))
    p0_after_buy = st['players'][0]['cash']

    # E8. 🐻 pos17 → 칸0 출발 통과 (5+6=11)
    st = state(pg)
    ok(steps_to(st, 0) == 11, '🐻 17 → 0 (11칸 · 출발 통과)')
    p1_cash0 = st['players'][1]['cash']
    do_roll(pg, 5, 6)
    st = wait_idle(pg)
    ok(st['players'][1]['pos'] == 0, '🐻 출발 칸에 도착', st['players'][1]['pos'])
    ok(st['players'][1]['cash'] == p1_cash0 + 1000000, '🧳 출발 통과 여행자금 +100만원', (p1_cash0, st['players'][1]['cash']))
    ok(any('여행 출발 통과' in l for l in st['log']), '로그에 출발 통과', st['log'][:2])

    # E9. 🐰 pos10 → 칸21 여행 적금 (5+6=11)
    st = state(pg)
    ok(steps_to(st, 21) == 11, '🐰 10 → 21 (11칸)')
    p0_cash0 = st['players'][0]['cash']
    do_roll(pg, 5, 6)
    m = wait_modal(pg)
    ok(m is not None and '여행 적금' in m['title'], '💰 여행 적금 카드', m and m['title'])
    click_pick(pg, 0)
    st = wait_idle(pg)
    ok(st['players'][0]['pos'] == 21 and st['players'][0]['cash'] != p0_cash0, '🐰 적금 금액 반영', (p0_cash0, st['players'][0]['cash']))

    # E10. 🐻 pos0 → 칸10 통행료 (4+6=10) — 🐰 땅 · 💞 애정 미션
    st = state(pg)
    ok(steps_to(st, 10) == 10, '🐻 0 → 10 (10칸)')
    p1_cash0, p0_cash0 = st['players'][1]['cash'], st['players'][0]['cash']
    do_roll(pg, 4, 6)
    m = wait_modal(pg)
    ok(m is not None and '통행료' in m['title'] and '💞 애정 미션' in m['text'], '💸 통행료 팝업에 💞 애정 미션', m and m['text'].replace('\n', ' ')[:90])
    ok(m and '21만원' in m['text'] and '테스터' in m['text'], '강릉 통행료 21만원 · 주인 이름', m and m['text'].replace('\n', ' ')[:90])
    pg.screenshot(path=SHOTS + '/390-e-toll.png')
    click_pick(pg, 0)
    st = wait_idle(pg)
    ok(st['players'][1]['cash'] == p1_cash0 - 210000, '🐻 통행료 21만원 지불', st['players'][1]['cash'])
    ok(st['players'][0]['cash'] == p0_cash0 + 210000, '🐰 통행료 21만원 수령', st['players'][0]['cash'])
    ok(any('애정 미션' in l for l in st['log']), '로그에 애정 미션 기록', st['log'][:3])

    # E11. 🐰 pos21 → 칸0 출발 통과 (1+6=7)
    st = state(pg)
    ok(steps_to(st, 0) == 7, '🐰 21 → 0 (7칸 · 출발 통과)')
    p0_cash0 = st['players'][0]['cash']
    do_roll(pg, 1, 6)
    st = wait_idle(pg)
    ok(st['players'][0]['pos'] == 0 and st['players'][0]['cash'] == p0_cash0 + 1000000, '🐰 출발 통과 +100만원', st['players'][0])

    # E12. 🐻 pos10 → 칸13 제주 (1+2=3) → 매입
    st = state(pg)
    ok(steps_to(st, 13) == 3, '🐻 10 → 13 (3칸)')
    do_roll(pg, 1, 2)
    m = wait_modal(pg)
    ok(m is not None and '매입' in m['title'] and '일출봉' in m['title'], '🏷️ 제주 성산일출봉 매입 팝업', m and m['title'])
    click_pick(pg, 0)
    st = wait_idle(pg)
    ok(st['owners'].get('13') == {'p': 1, 'lv': 0}, '🐻 제주(13) 주인', st['owners'].get('13'))

    # E13. 🐰 pos0 → 칸10 내 여행지 증축 (4+6=10)
    st = state(pg)
    ok(steps_to(st, 10) == 10, '🐰 0 → 10 (10칸)')
    p0_cash0 = st['players'][0]['cash']
    do_roll(pg, 4, 6)
    m = wait_modal(pg)
    ok(m is not None and '증축' in m['title'] and '이미 내 여행지' in m['text'], '🏗️ 내 여행지 증축 팝업', m and m['title'])
    pg.evaluate("() => { const s = document.querySelector('#bmModal [data-bm-lv=\"2\"]'); if (s) s.click(); }")
    pg.wait_for_timeout(200)
    m2 = modal_info(pg)
    ok(m2 and '여행 숙소' in m2['btns'][0]['t'] and '120.8만' in m2['btns'][0]['t'], '2단계 여행 숙소까지 한 번에 (건설비 120.8만원)', m2 and m2['btns'][0]['t'])
    pg.screenshot(path=SHOTS + '/390-e-upgrade.png')
    click_pick(pg, 0)
    st = wait_idle(pg)
    ok(st['owners'].get('10') == {'p': 0, 'lv': 2}, '🐰 강릉(10) 여행 숙소(2단계)', st['owners'].get('10'))
    ok(st['players'][0]['cash'] == p0_cash0 - 1207500, '건설비 1,207,500원 차감', (p0_cash0, st['players'][0]['cash']))
    ok(st['players'][0]['pos'] == 10 and st['turn'] == 1, '🐰 차례 끝 · 🐻 차례')
    pg.wait_for_timeout(500)
    pg.screenshot(path=SHOTS + '/390-f-board-mid.png')

    print('\nF. 🤖 AI 짝꿍 모드 — 1인 대결 · AI가 스스로 굴린다')
    pg.click('#bmQuit')
    m = wait_modal(pg)
    ok(m is not None and '그만두기' in m['title'], '그만두기 확인 팝업', m and m['title'])
    click_pick(pg, 0)
    pg.wait_for_timeout(500)
    ok(pg.is_visible('[data-bm-mode="ai"]'), '그만두면 모드 선택으로 돌아온다')
    pg.click('[data-bm-mode="ai"]')
    pg.wait_for_timeout(700)
    st = state(pg)
    ok(st['mode'] == 'ai' and st['players'][1]['ai'] is True and st['players'][0]['ai'] is False, 'AI 모드 — 내 말(0) vs 🤖 AI(1)', st['players'])
    ok('AI' in st['players'][1]['name'] and st['players'][1]['em'] == '🤖', 'AI 이름표', st['players'][1])
    ok('AI 짝꿍과 대결 중' in pg.inner_text('#bmBody'), '화면에 AI 대결 안내')
    do_roll(pg, 1, 2)                     # 🐰(나) 0 → 3 황금열쇠
    m = wait_modal(pg)
    ok(m is not None and '여행 황금열쇠' in m['title'], 'AI 모드에서도 내 차례 카드 팝업', m and m['title'])
    click_pick(pg, 0)
    st = wait_idle(pg)
    ok(st['turn'] == 1 or st['players'][1]['pos'] > 0 or st['players'][1]['cash'] != 10000000, '턴이 AI에게 넘어간다', (st['turn'], st['players'][1]))
    end = time.time() + 16
    ai_moved = False
    while time.time() < end:
        st = state(pg)
        lg = ' '.join(st['log'])
        if ai_moved is False and (st['players'][1]['pos'] != 0 or any(('테스트 짝꿍 AI' in l or 'AI' in l) and '🎲' in l for l in st['log'])):
            ai_moved = True
        if st['turn'] == 0 and not st['busy'] and modal_info(pg) is None:
            break
        pg.wait_for_timeout(200)
    st = wait_idle(pg)
    ok(ai_moved, '🤖 AI가 스스로 주사위를 굴려 움직였다', st['log'][:3])
    ok(st['turn'] == 0 and st['phase'] == 'play', 'AI 턴이 끝나고 내 차례로 돌아온다', (st['turn'], st['players'][1]))
    pg.screenshot(path=SHOTS + '/390-g-ai-mode.png')

    print('\nG. 💬 톡에 공유 — 지금 방(솔로 방)에만')
    pg.click('#bmShare')
    pg.wait_for_timeout(3200)
    ok(pg.evaluate("() => !!document.querySelector('#v-chat.on')"), '톡 탭으로 넘어간다')
    chat_txt = pg.inner_text('#chatList')
    ok('커플 부루마불' in chat_txt, '톡에 부루마불 소식이 보인다', chat_txt[-120:])
    mm = rest('/couple_messages?select=sender,text&room_code=eq.' + code + '&order=id.desc&limit=3')
    ok(any('커플 부루마불' in (m.get('text') or '') for m in (mm or [])), '보낸 톡이 내 솔로 방에만 저장됐다', mm)
    other_writes = [w for w in writes if code not in urllib.parse.unquote(w['u']) and code not in w['b']]
    ok(len(other_writes) == 0, '다른 방(토끼와흑곰·couple-review 등)으로 나간 쓰기 0건', other_writes[:3])
    msg_writes = [w for w in writes if '/couple_messages' in w['u']]
    ok(len(msg_writes) == 1, '게임 중 couple_messages 쓰기는 「톡에 공유」 1건뿐', len(msg_writes))
    ok(all(code in urllib.parse.unquote(w['u']) or code in w['b'] for w in writes), '모든 DB 쓰기가 내 솔로 방에만', [w['u'][-60:] for w in writes][:3])
    ok(not any(('토끼와흑곰' in r['u'] or 'couple-review' in r['u'] or '토끼와흑곰' in r['b'] or 'couple-review' in r['b']) for r in reqs), '게임·공유 중 다른 방 접근 0건')

    # 복권 화면에서도 부루마불로 바로
    pg.evaluate("() => document.querySelector('#gameCard .mini-card.game').click()")
    pg.wait_for_timeout(700)
    pg.click('#gameSwitch button[data-gm="lot"]')
    pg.wait_for_timeout(700)
    ok(pg.is_visible('#lotOv') and pg.is_visible('#lotSwitch button[data-gm="bm"]'), '복권·상점 화면에도 「🎲 부루마불」 단추')
    pg.click('#lotSwitch button[data-gm="bm"]')
    pg.wait_for_timeout(600)
    ok(pg.is_visible('#bmOv') and pg.is_hidden('#lotOv'), '복권 화면에서도 부루마불이 열린다')
    pg.click('#bmClose')
    pg.wait_for_timeout(600)
    ok(pg.is_hidden('#bmOv') and pg.is_visible('#lotOv'), '닫으면 들어왔던 복권 화면으로 돌아간다')
    pg.click('#lotClose')
    pg.wait_for_timeout(400)
    ctx.close()

    print('\nH. 320×568 — 좁은 화면')
    ctx2 = br.new_context(viewport={'width': 320, 'height': 568}, device_scale_factor=2,
                          is_mobile=True, has_touch=True, service_workers='block')
    pg2 = ctx2.new_page()
    pg2.on('console', lambda m: errors.append('console(320): ' + m.text) if m.type == 'error' else None)
    pg2.on('pageerror', lambda e: errors.append('pageerror(320): ' + str(e)))
    pg2.goto(URL)
    pg2.wait_for_selector('#views:not([hidden])', timeout=30000)
    pg2.wait_for_timeout(2400)
    pg2.evaluate("() => document.querySelector('#gameCard .mini-card.game').click()")
    pg2.wait_for_timeout(700)
    sw = pg2.evaluate("() => [...document.querySelectorAll('#gameSwitch button')].map(b => ({ t: b.innerText.trim(), sw: b.scrollWidth, cw: b.clientWidth }))")
    ok(all(b['sw'] <= b['cw'] + 1 for b in sw), '320px 전환 바 단추 3개 + 코인 잘림 없음', sw)
    pg2.click('#gameSwitch button[data-gm="bm"]')
    pg2.wait_for_timeout(500)
    pg2.screenshot(path=SHOTS + '/320-h-menu.png')

    def ov(pgx, tag):
        r = pgx.evaluate("""() => { const g = id => { const e = document.getElementById(id); return e ? [e.scrollWidth, e.clientWidth] : null; };
          return { doc: document.documentElement.scrollWidth - innerWidth, app: document.getElementById('app').scrollWidth - document.getElementById('app').clientWidth,
                   bmOv: g('bmOv'), bmBody: g('bmBody'), board: g('bmBoard') }; }""")
        bad = (r['doc'] > 1 or r['app'] > 1)
        for k in ('bmOv', 'bmBody', 'board'):
            if r[k] and r[k][0] > r[k][1] + 1:
                bad = True
        ok(not bad, '%s 가로 넘침 0 (320px)' % tag, r)
        return r

    ov(pg2, '메뉴')
    pg2.click('[data-bm-mode="local"]')
    pg2.wait_for_timeout(600)
    ov(pg2, '보드')
    pg2.screenshot(path=SHOTS + '/320-h-board.png')
    do_roll(pg2, 1, 2)
    m = wait_modal(pg2)
    ok(m is not None and '여행 황금열쇠' in m['title'], '320px에서도 주사위 · 카드 팝업', m and m['title'])
    card_sw = pg2.evaluate("() => { const c = document.querySelector('.bm-card'); return c ? [c.scrollWidth, c.clientWidth] : null; }")
    ok(card_sw and card_sw[0] <= card_sw[1] + 1, '320px 카드 팝업 가로 넘침 0', card_sw)
    pg2.screenshot(path=SHOTS + '/320-h-card.png')
    click_pick(pg2, 0)
    wait_idle(pg2)
    do_roll(pg2, 1, 2)                 # 🐻 0 → 3
    m = wait_modal(pg2)
    click_pick(pg2, 0)
    wait_idle(pg2)
    do_roll(pg2, 1, 1, max_rage=True)  # 🐰 3 → (1+1+2)=4+3=7? 실제: 3+4=7 결항
    m = wait_modal(pg2)
    ok(m is not None and ('비행기 결항' in m['title'] or '매입' in m['title']), '320px MAX RAGE 뒤 팝업', m and m['title'])
    if m:
        pg2.screenshot(path=SHOTS + '/320-h-modal.png')
        click_pick(pg2, 0 if '비행기 결항' in m['title'] else 1)
        wait_idle(pg2)
    ov(pg2, '보드(진행 뒤)')
    pg2.screenshot(path=SHOTS + '/320-h-board2.png')
    ctx2.close()
    br.close()

print('\nI. 기존 방 보존 · 오류')
AFTER_MAIN = snapshot_room('토끼와흑곰')
AFTER_REVIEW = snapshot_room('couple-review')
ok(BEFORE_MAIN == AFTER_MAIN, '토끼와흑곰 방 데이터 변화 0')
ok(BEFORE_REVIEW == AFTER_REVIEW, 'couple-review 방 데이터 변화 0')
ok(len(errors) == 0, 'JS 콘솔 오류 0', errors[:5])

# 증거 스크린샷 복사
import shutil
pairs = [(SHOTS + '/390-f-board-mid.png', DL + '/couple_bluemarble_1.png'),
         (SHOTS + '/390-d-max-blast.png', DL + '/couple_bluemarble_2.png'),
         (SHOTS + '/390-b-menu.png', DL + '/couple_bluemarble_menu.png'),
         (SHOTS + '/390-e-upgrade.png', DL + '/couple_bluemarble_buy.png')]
for a, b in pairs:
    if os.path.exists(a):
        shutil.copyfile(a, b)
        print('  📸', b)
    else:
        print('  (스크린샷 없음)', a)

print('\n결과: 통과 %d · 실패 %d' % (passes[0], len(fails)))
if fails:
    print('실패 항목:')
    for f in fails:
        print('  -', f)
    raise SystemExit(1)
print('ALL PASS')
