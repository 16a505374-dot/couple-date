# -*- coding: utf-8 -*-
"""v68 「토끼와 흑곰」 커플 부루마불 — 땅값 30% 인하(시작 1,000만 유지) · 🚄 KTX 환승역 🗺️ 지도 보기(보드 직접 탭) +
      v67 기능 회귀(소리·BGM · 내 땅/통행료 · 💞 애정 미션 카드 · 매각/긴급 대출 · 🏝️ 특수 관광지 · KTX 보유자금) — 실브라우저 Playwright 점검.

  A. 320×568 한 폰(local): 🎵 BGM · 🔊 효과음 버튼 / BGM 재생·닫기 정지·재입장 재시작 / 백그라운드 복귀
  B. 보드: 28칸 · 100% 국내 · 땅값 30% 인하된 라인별 단조 증가 가격표 · 🏝️ 특수 관광지 2곳(17 울릉도·독도 195만 · 25 설악산 공룡능선 265만) · 통행료 자동 연동(20% / 35%)
  C. 내 땅: 증축 차액만 결제 · 최고 단계(리조트·특수 관광지)는 팝업 없이 완성 안내 · 통행료·애정 미션 0
  D. 특수 관광지: 땅만 매입 · 2곳 보유 시 통행료 ×2 · 내 관광지 재방문 중복 매입 0
  E. 💞 애정 미션: 상대 땅에서만 발생 · 보드 아래 고정 카드 · '✓ 다 했어요' 완료 체크
  F. 매각·긴급 대출: 자금 부족 구제 모달 · 매각 · 대출 · 출발 통과 자동 상환 · 다 쓴 뒤에만 파산
  G. 🚄 KTX 환승역: 보유 자금 표시 · 빈 땅/내 땅(증축 차액)/상대 땅(통행료) 상태 표시 · 🗺️ 지도 보기(팝업 접힘·보드 직접 탭 환승·📋 목록 보기 복귀)
  H. AI 짝꿍 모드: 내 땅 증축 · AI 자동 진행
  I. 390×844 2폰 실시간 대전(유진 me=a · 은지 me=b): 내 땅 증축 미러 · 통행료+미션 미러 · 미션 완료 동기화 ·
     매각·대출 동기화 · MAX RAGE 미러 · 새로고침 이어하기 · 게임 중 DB 쓰기 0
  J. 가로 넘침 0 · JS 콘솔 오류 0 · 테스트 방 정리 · 유진·은지 실제 방(토끼와흑곰) 무변경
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
PORT = 8968
BASE = os.environ.get('CD_BASE', 'http://127.0.0.1:%d/index.html' % PORT)
SHOTS = '/workspace/tmp/v68shots'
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
      return { title: q('h4'), text: q('.bm-mbody'), html: m.innerHTML,
               btns: [...m.querySelectorAll('[data-bm-pick]')].map(b => ({ i: b.getAttribute('data-bm-pick'), t: b.innerText.trim(), cls: b.className, dis: b.disabled })),
               lvs: [...m.querySelectorAll('[data-bm-lv]')].map(b => b.getAttribute('data-bm-lv')),
               sells: [...m.querySelectorAll('[data-bm-sell]')].map(b => ({ i: b.getAttribute('data-bm-sell'), t: b.innerText.replace(/\\s+/g, ' ').trim() })),
               loan: m.querySelector('[data-bm-loan]') ? m.querySelector('[data-bm-loan]').innerText.replace(/\\s+/g, ' ').trim() : null,
               transit: [...m.querySelectorAll('[data-bm-transit]')].map(b => ({ i: b.getAttribute('data-bm-transit'), t: b.innerText.replace(/\\s+/g, ' ').trim(), off: b.classList.contains('off') })),
               card: (function () { const c = m.querySelector('.bm-card'); return c ? [c.scrollWidth, c.clientWidth] : null; })() }; }""")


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


def lv_click(pg, k):
    pg.evaluate("(k) => { const b = document.querySelector('#bmModal [data-bm-lv=\\\"' + k + '\\\"]'); if (b) b.click(); }", k)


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
                and modal_info(A) is None and modal_info(B) is None
                and (sa['mission'] is None) == (sb['mission'] is None) and sa['log'][:3] == sb['log'][:3]):
            return sa, sb
        time.sleep(0.09)
    return sa, sb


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


def set_bm(pg, patch):
    pg.evaluate("(p) => window.__bmSet(p)", patch)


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


def card_ok(pg):
    c = pg.evaluate("() => { const c = document.querySelector('#bmModal .bm-card'); return c ? [c.scrollWidth, c.clientWidth] : null; }")
    return (c is None) or (c[0] <= c[1] + 1), c


def snd(pg):
    return pg.evaluate("""() => { const s = window.__CD.snd; return {
      state: s.ctx ? s.ctx.state : null, sfxOn: s.sfxOn, bgmOn: s.bgmOn,
      playing: !!s.playing, bmPlaying: !!s.bmPlaying, bmTimer: !!s.bmTimer, timer: !!s.timer, kick: !!s.kickPending,
      osc: window.__oscN || 0,
      bgmBtn: (document.getElementById('bmBgm') || {}).textContent || '',
      sndBtn: (document.getElementById('bmSnd') || {}).textContent || '' }; }""")


def mission_card(pg):
    return pg.evaluate("""() => { const e = document.getElementById('bmMissionCard');
      if (!e) return null; return { text: e.innerText.replace(/\\s+/g, ' ').trim(), cls: e.className,
        mid: e.getAttribute('data-mid') || '', done: !!e.querySelector('.mc-done.on') }; }""")


def toast_txt(pg):
    return pg.evaluate("() => { const t = document.getElementById('toast'); return [t.classList.contains('on'), t.textContent || '']; }")


def cell_info(pg, i):
    return pg.evaluate("""(i) => { const c = document.querySelector('[data-bm-cell=\\"' + i + '\\"]');
      return c ? { own: c.getAttribute('data-own'), cls: c.className, txt: c.innerText.replace(/\\s+/g, ' ').trim(), title: c.getAttribute('title') || '',
        pr: (c.querySelector('.pr') || {}).innerText || '' } : null; }""", i)


BEFORE_MAIN = snapshot_room('토끼와흑곰')
BEFORE_REVIEW = snapshot_room('couple-review')

errors = []
writes = []
reqs = []

with sync_playwright() as p:
    br = p.chromium.launch(args=['--disable-dev-shm-usage', '--mute-audio'])

    code = make_room('bm68', '7743', '유진 🐻', '은지 🐰')
    code2 = make_room('bm68s', '7744', '유진 🐻', '은지 🐰')
    print('임시 방:', code, '/', code2)

    def mk(me, w=390, h=844, tag='', room=None, pin='7743'):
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
        pg.goto(BASE + '?room=' + (room or code) + '&pin=' + pin + '&me=' + me)
        pg.wait_for_selector('#views:not([hidden])', timeout=30000)
        pg.wait_for_timeout(2200)
        pg.evaluate("() => document.querySelector('#gameCard .mini-card.game').click()")
        pg.wait_for_timeout(700)
        # oscillator 계수기
        pg.evaluate("""() => { const AC = window.AudioContext || window.webkitAudioContext; if (!AC || AC.prototype.__oscPatched) return;
          const orig = AC.prototype.createOscillator; window.__oscN = 0; AC.prototype.__oscPatched = true;
          AC.prototype.createOscillator = function () { window.__oscN++; return orig.apply(this, arguments); }; }""")
        pg.click('#gameSwitch button[data-gm="bm"]')
        pg.wait_for_timeout(500)
        return ctx, pg

    def enter_bm(pg, me, room=None, pin='7743'):
        pg.goto(BASE + '?room=' + (room or code) + '&pin=' + pin + '&me=' + me)
        pg.wait_for_selector('#views:not([hidden])', timeout=30000)
        pg.wait_for_timeout(2200)
        pg.evaluate("() => document.querySelector('#gameCard .mini-card.game').click()")
        pg.wait_for_timeout(700)
        pg.click('#gameSwitch button[data-gm="bm"]')
        pg.wait_for_timeout(500)

    # ══════════════════════ A. 320×568 한 폰 — 소리·BGM·보드 ══════════════════════
    ctxC, C = mk('a', 320, 568, tag='C320', room=code2, pin='7744')

    print('\nA. 🎵 BGM · 🔊 효과음 — 버튼 · 재생 · 닫기 정지 · 재입장 재시작 · 백그라운드 복귀 (320×568)')
    top = C.evaluate("() => [...document.querySelectorAll('#bmOv .gt-snd .snd-btn')].map(b => b.id + ':' + b.textContent.trim())")
    ok(top == ['bmBgm:🎵 BGM', 'bmSnd:🔊 효과음'], '부루마불 상단 바에 🎵 BGM · 🔊 효과음 두 버튼', top)
    bad, r = overflow(C)
    ok(not bad, '320px 메뉴 상단 바 가로 넘침 0 (BGM 버튼 포함)', r)
    s0 = snd(C)
    ok(s0['state'] == 'running' and s0['bmPlaying'] and s0['bmTimer'], '부루마불을 열면 BGM 루프가 돌고 AudioContext 가 running', s0)

    C.click('[data-bm-mode="local"]')
    wait_until(lambda: st(C)['phase'] == 'play' and st(C)['mode'] == 'local', 3000)
    s1 = snd(C)
    ok(s1['bmPlaying'] and s1['bgmOn'], '한 폰 같이 하기 시작 — BGM 계속 재생', s1)
    bad, r = overflow(C)
    ok(not bad, '320px 보드+미션 카드 가로 넘침 0', r)

    print('\nB. 보드 — 28칸 · 100% 국내 · 라인별 점진 가격 · 🏝️ 특수 관광지 2곳')
    cells = C.evaluate("""() => [...document.querySelectorAll('[data-bm-cell]')].map(c => ({
        i: Number(c.getAttribute('data-bm-cell')), t: c.innerText.replace(/\\s+/g, ' ').trim(), cls: c.className,
        pr: (c.querySelector('.pr') || {}).innerText || '', title: c.getAttribute('title') || '' }))""")
    ok(len(cells) == 28, '보드 28칸', len(cells))
    names = ' | '.join(c['t'] for c in cells)
    titles = ' | '.join(c['title'] for c in cells)
    for want in ['해운대', '동성로', '하회마을', '진주 남강', '거제', '여수', '한옥마을', '안목해변', '영금정', '일출봉',
                 '남이섬', '동피랑', '자라섬', '남산타워', '호미곶', '독일마을', '죽녹원', '대관령', '안면도', '울릉도', '공룡능선']:
        ok(want in names, '국내 여행지 칸 「%s」' % want, names[:80])
    abroad = ['후쿠오카', '오사카', '도쿄', '삿포로', '다낭', '타이베이', '파리', '뉴욕', '에펠', '시부야', '일본', '프랑스', '미국', '베트남', '대만']
    ok(not [w for w in abroad if w in names or w in titles], '해외 도시·국가 이름 0건 (100% 국내)', '')
    ok(C.evaluate("() => document.querySelectorAll('[data-bm-cell] .pic').length") == 22, '여행지 칸 22곳 (일반 20 + 특수 관광지 2)')

    # 가격표 — 셀의 .pr 글씨('40만' 등)를 숫자(만원)로 읽어 라인별로 검사 (v68: 땅값 30% 인하)
    def to_man(txt):
        m = re.search(r'([\d.]+)만', (txt or '').replace(' ', ''))
        return float(m.group(1)) if m else None
    price = {c['i']: to_man(c['pr']) for c in cells}
    line1 = [price[1], price[2], price[4], price[5], price[6]]
    line2 = [price[8], price[9], price[10], price[12], price[13]]
    line3 = [price[15], price[16], price[18], price[19], price[20]]
    line4 = [price[22], price[23], price[24], price[26], price[27]]
    ok(line1 == [40, 55, 65, 70, 85], '1라인(1·2·4·5·6) 40→55→65→70→85만원 (10%·5만 단위)', line1)
    ok(line2 == [100, 105, 110, 125, 135], '2라인(8·9·10·12·13) 100→105→110→125→135만원', line2)
    ok(line3 == [145, 155, 170, 175, 180], '3라인 일반(15·16·18·19·20) 145→155→170→175→180만원', line3)
    ok(line4 == [190, 195, 210, 280, 295], '4라인 일반(22·23·24·26·27) 190→195→210→280→295만원', line4)
    ok(price[17] == 195, '3라인 🏝️ 특수 관광지 17 울릉도·독도 195만원 (앞 155·뒤 170보다 높은 잭팟)', price[17])
    ok(price[25] == 265, '4라인 🏝️ 특수 관광지 25 설악산 공룡능선 265만원 (210과 280 사이)', price[25])
    normal_seq = [price[i] for i in (1, 2, 4, 5, 6, 8, 9, 10, 12, 13, 15, 16, 18, 19, 20, 22, 23, 24, 26, 27)]
    ok(all(normal_seq[k] < normal_seq[k + 1] for k in range(len(normal_seq) - 1)), '일반 여행지 20곳 매입가 보드 순서대로 엄격한 단조 증가 (1라인→4라인)', normal_seq)
    ok(price[27] == 295 and price[1] == 40 and price[27] > price[1] * 7, '출발 직후 40만 → 마지막 칸 295만 (7배 넘는 점진 상승)', (price[1], price[27]))
    ok(all(v % 5 == 0 for v in normal_seq + [price[17], price[25]]), '모든 땅값이 5만원 단위로 깔끔', normal_seq + [price[17], price[25]])
    # v67 대비 약 30% 인하 — 모든 22곳이 기존가의 66~74% 범위
    old_p = {1: 60, 2: 80, 4: 90, 5: 100, 6: 120, 8: 140, 9: 150, 10: 160, 12: 180, 13: 190,
             15: 210, 16: 220, 17: 280, 18: 240, 19: 250, 20: 260, 22: 270, 23: 280, 24: 300, 25: 380, 26: 400, 27: 420}
    ratios30 = {i: round(price[i] / old_p[i], 3) for i in old_p}
    ok(all(0.66 <= r <= 0.74 for r in ratios30.values()), '22곳 모두 v67 가격의 약 30% 인하 (66~74%)', ratios30)
    ok('🏝️' in cells[17]['t'] and '🏝️' in cells[25]['t'] and '울릉도' in cells[17]['t'] and '공룡능선' in cells[25]['t'],
       '17·25번 칸에 🏝️ 배지 (울릉도·독도 / 설악산 공룡능선)', (cells[17]['t'], cells[25]['t']))
    ok('특수 관광지' in cells[17]['title'] and '증축 불가' in cells[17]['title'] and '보유 수 비례' in cells[17]['title'],
       '특수 관광지 칸 설명: 증축 불가 · 보유 수 비례 통행료', cells[17]['title'])
    ok(to_man('195만') == price[17] and '195만' in cells[17]['pr'], '17번 칸 가격 표기 195만', cells[17]['pr'])
    # 통행료 비율 — 셀 title 의 기본 통행료가 매입가의 20% (특수 관광지 35%)
    def toll_of_title(t):
        m = re.search(r'통행료\s*([\d.]+)만원', t or '')
        return float(m.group(1)) if m else None
    ratios = [(i, toll_of_title(cells[i]['title']), price[i]) for i in (1, 6, 13, 20, 27)]
    ok(all(abs(t / pr - 0.2) < 0.001 for _, t, pr in ratios), '일반 여행지 기본 통행료 = 새 매입가의 20% (40→8, 85→17, 135→27, 180→36, 295→59만)', ratios)
    ok(toll_of_title(cells[17]['title']) == 68.3 and toll_of_title(cells[25]['title']) == 92.8,
       '특수 관광지 단독 통행료 68.3만(울릉도 195만×35%=68.25만) · 92.8만(설악산 265만×35%=92.75만) — 새 땅값에 자동 연동', (toll_of_title(cells[17]['title']), toll_of_title(cells[25]['title'])))
    mc = mission_card(C)
    ok(mc and '💞 애정 미션' in mc['text'] and '빈' not in mc['text'], '보드 아래 💞 애정 미션 전용 카드 자리 (아직 미션 없음 안내)', mc)

    print('\nB2. 소리 — 주사위 효과음 · 닫으면 BGM 정지 · 다시 열면 재시작 · 🔊/🎵 토글 · 백그라운드 복귀')
    o0 = snd(C)['osc']
    do_roll(C, 1, 2)
    m = wait_modal(C, want=lambda x: '여행 황금열쇠' in x['title'])
    ok(m is not None, '주사위 1+2=3 → 🗝️ 여행 황금열쇠 카드', m and m['title'])
    ok(snd(C)['osc'] > o0 + 4, '주사위·카드 효과음 오실레이터가 새로 만들어졌다 (소리 재생)', (o0, snd(C)['osc']))
    click_pick(C, 0)
    s = wait_turn(C, 1)
    ok(s['turn'] == 1 and s['players'][0]['pos'] == 3 and s['players'][0]['cash'] != 10000000, '유진 3칸 · 황금열쇠로 여행자금 증가 → 은지 차례', (s['turn'], s['players'][0]))

    # 닫기 → BGM 정지
    C.evaluate("() => document.getElementById('bmClose').click()")
    C.wait_for_timeout(450)
    s2 = snd(C)
    ok(s2['bmPlaying'] is False and s2['bmTimer'] is False, '부루마불을 닫으면 BGM 루프가 멈춘다 (bmPlaying=false)', s2)
    ok(C.evaluate("() => !document.getElementById('gameOv').hidden && document.getElementById('bmOv').hidden"), '닫으면 게임 화면으로 돌아간다')
    # 다시 열기 → BGM 재시작 · 소리 유지
    C.click('#gameSwitch button[data-gm="bm"]')
    C.wait_for_timeout(500)
    s3 = snd(C)
    ok(s3['state'] == 'running' and s3['bmPlaying'] and s3['bmTimer'], '다시 열면 AudioContext running + 부루마불 BGM 재시작', s3)
    o1 = snd(C)['osc']
    do_roll(C, 1, 2)
    m = wait_modal(C)
    ok(m is not None and snd(C)['osc'] > o1 + 4, '다시 열어도 주사위 효과음이 정상 재생 (재입장 소리 버그 수정)', (o1, snd(C)['osc'], m and m['title']))
    ok(st(C)['phase'] == 'play' and st(C)['players'][0]['pos'] == 3, '재입장해도 진행 중이던 판 그대로 (pos 3)', st(C)['players'][0]['pos'])

    # 🎵 BGM 토글 OFF: 효과음·BGM 설정 저장
    C.evaluate("() => document.getElementById('bmBgm').click()")
    C.wait_for_timeout(150)
    s4 = snd(C)
    pref = C.evaluate("() => JSON.parse(localStorage.getItem('cd_snd_v42') || '{}')")
    ok(s4['bgmOn'] is False and s4['bmPlaying'] is False and s4['bgmBtn'] == '🔇 BGM' and pref.get('bgm') is False,
       '🎵 BGM 누르면 OFF — 🔇 BGM · 루프 정지 · 설정 저장', (s4['bgmOn'], s4['bmPlaying'], s4['bgmBtn'], pref))
    # BGM OFF 상태로 닫았다 다시 열기 → 꺼진 상태 유지
    C.evaluate("() => { const m = document.getElementById('bmModal'); if (m.classList.contains('on')) { const b = m.querySelector('[data-bm-pick]'); if (b) b.click(); } }")
    C.wait_for_timeout(500)
    C.evaluate("() => document.getElementById('bmClose').click()")
    C.wait_for_timeout(350)
    C.click('#gameSwitch button[data-gm="bm"]')
    C.wait_for_timeout(500)
    s5 = snd(C)
    ok(s5['bmPlaying'] is False and s5['bgmOn'] is False and s5['bgmBtn'] == '🔇 BGM', 'BGM 을 끈 채로 닫았다 다시 열면 꺼진 상태 유지', s5)
    C.evaluate("() => document.getElementById('bmBgm').click()")
    C.wait_for_timeout(200)
    s6 = snd(C)
    pref = C.evaluate("() => JSON.parse(localStorage.getItem('cd_snd_v42') || '{}')")
    ok(s6['bgmOn'] is True and s6['bmPlaying'] is True and s6['bgmBtn'] == '🎵 BGM' and pref.get('bgm') is True,
       '다시 🎵 BGM 누르면 ON — BGM 재시작 · 설정 저장', (s6['bgmOn'], s6['bmPlaying'], pref))

    # 🔊 효과음 토글 OFF → (BGM 도 잠깐 끄고) 주사위 굴려도 소리 0, 설정 유지 → ON 복귀
    if modal_info(C):
        click_pick(C, 0)
        C.wait_for_timeout(500)
    # 효과음만의 발생을 세기 위해 BGM 은 잠깐 OFF
    C.evaluate("() => document.getElementById('bmBgm').click()")
    C.wait_for_timeout(200)
    ok(snd(C)['bmPlaying'] is False and snd(C)['bgmOn'] is False, '효과음 단독 점검을 위해 BGM 잠깐 OFF', snd(C))
    while modal_info(C):
        click_pick(C, 0); C.wait_for_timeout(500)
    wait_turn(C, 0)
    C.evaluate("() => document.getElementById('bmSnd').click()")
    C.wait_for_timeout(150)
    s7 = snd(C)
    ok(s7['sfxOn'] is False and s7['sndBtn'] == '🔈 효과음', '🔊 효과음 누르면 OFF — 🔈 효과음', s7)
    o2 = snd(C)['osc']
    C.evaluate("() => window.__bmForceDice(1, 2)")
    cx, cy = roll_box(C)
    C.mouse.move(cx, cy); C.mouse.down(); C.wait_for_timeout(80); C.mouse.up()
    m = wait_modal(C, timeout=6000)
    ok(m is not None and snd(C)['osc'] == o2, '효과음 OFF 상태에서는 주사위를 굴려도 오실레이터 0개 (조용)', (o2, snd(C)['osc'], m and m['title']))
    C.evaluate("() => document.getElementById('bmSnd').click()")
    C.wait_for_timeout(200)
    ok(snd(C)['sfxOn'] is True and snd(C)['osc'] > o2, '🔊 효과음 다시 ON — 버튼 소리 재생 · 설정 복귀', snd(C))
    C.evaluate("() => document.getElementById('bmBgm').click()")
    C.wait_for_timeout(200)
    ok(snd(C)['bgmOn'] is True and snd(C)['bmPlaying'] is True, '🎵 BGM 다시 ON — 재생 재개', snd(C))

    # 백그라운드 흉내: pagehide → AudioContext suspended → pageshow(제스처 전) → 첫 터치에서 복구 + BGM 재시작
    if modal_info(C):
        click_pick(C, 0); C.wait_for_timeout(600)
    C.evaluate("() => window.dispatchEvent(new Event('pagehide'))")
    C.wait_for_timeout(120)
    sb0 = snd(C)
    ok(sb0['bmPlaying'] is False and sb0['kick'] is True, '앱을 나가면(pagehide) BGM 정지 + 복귀 대기 표시', sb0)
    C.evaluate("() => window.__CD.snd.ctx.suspend()")
    C.wait_for_timeout(150)
    ok(snd(C)['state'] == 'suspended', '백그라운드에서 AudioContext 가 잠긴 상태 재현(suspended)', snd(C)['state'])
    C.evaluate("() => window.dispatchEvent(new Event('pageshow'))")
    C.wait_for_timeout(200)
    # 첫 터치(주사위)에서 깨워진다
    if modal_info(C):
        click_pick(C, 0); C.wait_for_timeout(600)
    o3 = snd(C)['osc']
    C.evaluate("() => window.__bmForceDice(1, 2)")
    cx, cy = roll_box(C)
    C.mouse.move(cx, cy); C.mouse.down(); C.wait_for_timeout(90); C.mouse.up()
    m = wait_modal(C, timeout=7000)
    C.wait_for_timeout(300)
    sb1 = snd(C)
    ok(sb1['state'] == 'running', '돌아와 첫 터치에서 AudioContext 가 다시 running (iOS 복귀 복구)', sb1['state'])
    ok(sb1['bmPlaying'] is True and sb1['kick'] is False, '돌아오면 부루마불 BGM 도 다시 재생', sb1)
    ok(m is not None and sb1['osc'] > o3 + 4, '돌아온 뒤에도 주사위 효과음 재생', (o3, sb1['osc'], m and m['title']))
    if modal_info(C):
        click_pick(C, 0)
    C.wait_for_timeout(600)

    # ══════════════════════ C. 내 땅 — 증축 차액 · 최고 단계 완성 안내 ══════════════════════
    print('\nC. 내 땅(증축) · 최고 단계 리조트 — 통행료·애정 미션·중복 매입 0 (한 폰 320px)')
    C.click('#bmQuit'); m = wait_modal(C); click_pick(C, 0)
    wait_until(lambda: st(C)['phase'] == 'setup', 3000)
    C.click('[data-bm-mode="local"]'); C.wait_for_timeout(400)
    # p0(유진) 거제(5) 매입 lv0: 2+3=5
    do_roll(C, 2, 3); m = wait_modal(C)
    ok(m is not None and '매입' in m['title'] and '거제' in m['title'], '빈 땅 거제(5) → 🏷️ 매입 팝업', m and m['title'])
    ok('땅값 70만원' in m['text'] and '70만' in m['btns'][0]['t'] and '안 사기' in m['btns'][1]['t'], '매입 팝업: 땅값 70만원(100만→70만 30% 인하) · 「안 사기」', [b['t'] for b in m['btns']])
    click_pick(C, 0); s = wait_turn(C, 1)
    ok(s['owners'].get('5') == {'p': 0, 'lv': 0} and s['players'][0]['cash'] == 9300000, '유진 거제 인수(lv0) · 930만원 (1,000만−70만)', (s['owners'].get('5'), s['players'][0]['cash']))
    # 은지 1+2=3 황금열쇠
    do_roll(C, 1, 2); m = wait_modal(C); click_pick(C, 0); wait_turn(C, 0)
    # 유진 pos5 → 4+5=9 → 14 KTX → 내 거제(5) → 증축 팝업
    do_roll(C, 4, 5); m = wait_modal(C, want=lambda x: 'KTX' in x['title'])
    ok(m is not None and 'KTX 환승역' in m['title'], '14번 칸 🚄 KTX 환승역 팝업', m and m['title'])
    C.evaluate("() => document.querySelector('#bmModal [data-bm-transit=\"5\"]').click()")
    m = wait_modal(C, want=lambda x: '증축' in x['title'])
    ok(m is not None and '내 땅 증축' in m['title'] and '거제' in m['title'], '내 땅 도착 → 🏗️ 내 땅 증축 팝업 (매입 팝업 아님)', m and m['title'])
    txt = norm(m['text'])
    ok('이미 내 여행지' in txt and '땅값은 이미 냈어요' in txt and '증축 차액' in txt and '다시 사는 게 아니라' in txt,
       '증축 안내: 이미 내 여행지 · 땅값은 이미 냈어요 · 증축 차액만', txt[:110])
    ok('땅값 70만' not in txt and '인수 완료' not in txt and '매입가' not in txt, '증축 팝업에 매입 문구(땅값·인수 완료·매입가) 없음', txt[:110])
    ok('내 땅' in txt and '보유 중' in txt, '사다리 0단계 = 🚩 내 땅 · 보유 중 (인수 아님)', txt[-120:])
    ok('통행료' not in m['title'] and '통행료 내기' not in m['btns'][0]['t'], '내 땅에는 「통행료 내기」 버튼 없음', [b['t'] for b in m['btns']])
    ok(m['btns'][0]['t'] == '🏕️ 글램핑장 증축 +31.5만원' and m['btns'][1]['t'] == '나중에', '증축 차액만: 🏕️ 글램핑장 증축 +31.5만원 (70만×45%) · 나중에', [b['t'] for b in m['btns']])
    ok(m['lvs'] == ['1', '2', '3'], '증축 선택 가능 단계 1·2·3', m['lvs'])
    ok(card_ok(C)[0], '320px 증축 팝업 가로 넘침 0', card_ok(C)[1])
    C.screenshot(path=SHOTS + '/320-own-upgrade.png')
    cash0 = st(C)['players'][0]['cash']
    click_pick(C, 0)
    s = wait_turn(C, 1)
    delta = cash0 - s['players'][0]['cash']
    ok(s['owners'].get('5') == {'p': 0, 'lv': 1} and delta == 315000, '증축 결제는 차액 31.5만원만 (땅값 70만 재결제 0)', (s['owners'].get('5'), delta))
    ok(any('증축' in l and '차액 31.5만원' in l for l in s['log'][:3]) and not any('통행료' in l and '→' in l for l in s['log'][:4]),
       '로그: 글램핑장 증축! (차액 31.5만원) — 통행료 지불 로그 없음', s['log'][:3])

    # 리조트(최고 단계) 완성: 유진 pos 5 → 4+5=9 → 14 KTX → 내 거제(lv1) → lv3
    set_bm(C, {'turn': 0})
    do_roll(C, 4, 5); m = wait_modal(C, want=lambda x: 'KTX' in x['title'])
    C.evaluate("() => document.querySelector('#bmModal [data-bm-transit=\"5\"]').click()")
    m = wait_modal(C, want=lambda x: '증축' in x['title'])
    ok(m and '증축' in m['title'] and m['lvs'] == ['2', '3'] and '지금 단계' in norm(m['text']), 'lv1 내 땅 → 다음 단계 2·3만 선택 가능', m and m['lvs'])
    lv_click(C, 3); C.wait_for_timeout(200)
    m = modal_info(C)
    ok('리조트 증축까지 +119만원' in m['btns'][0]['t'] and '증축 차액 119만원' in norm(m['text']), 'lv1→lv3 한 번에: 증축 차액 119만원 (70만×(70%+100%))', (m['btns'][0]['t'], norm(m['text'])[-60:]))
    cash1 = st(C)['players'][0]['cash']
    click_pick(C, 0); s = wait_turn(C, 1)
    ok(s['owners'].get('5') == {'p': 0, 'lv': 3} and cash1 - s['players'][0]['cash'] == 1190000, '리조트(3단계) 완성 · 차액 119만원만 결제', (s['owners'].get('5'), cash1 - s['players'][0]['cash']))
    ok('🏨' in cell_info(C, 5)['pr'], '보드 5번 칸 배지 🏨', cell_info(C, 5)['pr'])

    # 내 리조트(lv3)에 다시 도착 → 팝업 없이 완성 토스트·로그만 · 통행료 0 · 미션 없음
    set_bm(C, {'turn': 0})
    mid_before = st(C)['mission']
    cash_u = st(C)['players'][0]['cash']; cash_o = st(C)['players'][1]['cash']
    t0 = time.time()
    do_roll(C, 4, 5); m = wait_modal(C, want=lambda x: 'KTX' in x['title'])
    C.evaluate("() => document.querySelector('#bmModal [data-bm-transit=\"5\"]').click()")
    # 팝업이 뜨지 않고 다음 턴(은지)으로 넘어가야 한다
    s = wait_until(lambda: (lambda q: q if (q['turn'] == 1 and not q['busy'] and modal_info(C) is None) else None)(st(C)), 6000)
    ok(bool(s), 'lv3 내 리조트 도착 → 매입/증축 팝업 없이 바로 다음 턴(은지)', (st(C)['turn'], modal_info(C)))
    ok(modal_info(C) is None, '최고 단계 내 땅에서는 팝업 0', modal_info(C))
    ok(st(C)['players'][0]['cash'] == cash_u and st(C)['players'][1]['cash'] == cash_o, '최고 단계 내 땅: 통행료 내고 받음 0 (현금 변화 없음)', (cash_u, cash_o, st(C)['players'][0]['cash'], st(C)['players'][1]['cash']))
    ok(st(C)['mission'] == mid_before, '최고 단계 내 땅: 애정 미션 새로 뜨지 않음', st(C)['mission'])
    tt = toast_txt(C)
    ok('내 최고급 리조트' in tt[1] and '완성' in tt[1], '토스트 「🏨 내 최고급 리조트! (완성)」', tt)
    ok(any('내 최고급 리조트' in l and '완성' in l for l in st(C)['log']), '로그에도 내 최고급 리조트 완성', st(C)['log'][:2])
    ok(not any(l.startswith('💸') for l in st(C)['log'][:6]), '내 땅에서 통행료 지불·수령 로그(💸) 0', st(C)['log'][:6])

    # ══════════════════════ D. 🏝️ 특수 관광지 ══════════════════════
    print('\nD. 🏝️ 특수 관광지 — 땅만 매입(증축 불가) · 2곳 보유 시 통행료 ×2 · 내 관광지 재방문 안내')
    # 유진 pos 9, 은지 pos 0, turn 1(은지) → 은지 1+2=3 황금열쇠 후 유진 차례
    set_bm(C, {'pos': [9, 0], 'cash': [6000000, 9000000]})
    do_roll(C, 1, 2); m = wait_modal(C, want=lambda x: '황금열쇠' in x['title']); click_pick(C, 0); s = wait_turn(C, 0)
    ok(s['turn'] == 0, '은지 차례 마무리 → 유진 차례', s['turn'])
    # 유진 2+3=5 → 14 KTX → 17 울릉도·독도(특수 관광지) → 매입 모달
    do_roll(C, 2, 3); m = wait_modal(C, want=lambda x: 'KTX' in x['title'])
    ch = {x['i']: x['t'] for x in m['transit']}
    ok('🏝️' in ch.get('17', '') and '매입 195만원' in ch.get('17', '') and '🏝️' in ch.get('25', ''), 'KTX 칩: 🏝️ 울릉도·독도 💰 매입 195만원 (280→195만)', ch.get('17'))
    C.evaluate("() => document.querySelector('#bmModal [data-bm-transit=\"17\"]').click()")
    m = wait_modal(C, want=lambda x: '울릉도' in x['title'] or '특수 관광지' in x['text'])
    txt = norm(m['text']) if m else ''
    ok(m is not None and '🏝️' in m['title'] and '특수 관광지' in txt and '땅만 매입' in txt and '증축 없이' in txt,
       '특수 관광지 매입 팝업: 🏝️ 울릉도·독도 — 건물 증축 없이 땅만 매입', (m and m['title'], txt[:90]))
    ok('2곳 보유하면 통행료 2배' in txt and '68.3만원' in txt and '매입하기 · 195만원' in m['btns'][0]['t'],
       '특수 관광지 안내: 단독 통행료 68.3만원(195만×35%) · 2곳 보유 시 2배 · 매입 195만원', (txt[-80:], [b['t'] for b in m['btns']]))
    ok(card_ok(C)[0], '320px 특수 관광지 팝업 가로 넘침 0', card_ok(C)[1])
    C.screenshot(path=SHOTS + '/320-gold-buy.png')
    c_u = st(C)['players'][0]['cash']
    click_pick(C, 0); s = wait_turn(C, 1)
    ok(s['owners'].get('17') == {'p': 0, 'lv': 0} and c_u - s['players'][0]['cash'] == 1950000, '🏝️ 매입 — 195만원 · lv0 고정(증축 없음)', (s['owners'].get('17'), c_u - s['players'][0]['cash']))
    ok(any('특수 관광지 매입' in l and '증축 불가' in l for l in s['log'][:2]), '로그: 특수 관광지 매입 (증축 불가)', s['log'][:2])
    ci = cell_info(C, 17)
    ok(ci['own'] == '0' and '🏝️' in ci['pr'] and '특수 관광지' in ci['title'] and '통행료 68.3만원' in ci['title'], '17번 칸 유진 소유 · 🏝️ 배지 · 통행료 68.3만원', ci)

    # 은지도 울릉도(17)에 들어가면 통행료 68.3만원 — __bmSet pos [9,12] (은지 차례 유지) → 은지 2+3=5 → 17
    set_bm(C, {'pos': [9, 12]})
    do_roll(C, 2, 3); m = wait_modal(C, want=lambda x: '통행료' in x['title'])
    ok(m is not None and '통행료' in m['title'] and '특수 관광지' in norm(m['text']) and '68.3만원' in norm(m['text']) and '애정 미션' in norm(m['text']),
       '은지가 유진의 🏝️ 울릉도·독도에 도착 → 통행료 68.3만원 + 💞 애정 미션', norm(m['text'])[:100] if m else None)
    cu, co = st(C)['players'][0]['cash'], st(C)['players'][1]['cash']
    click_pick(C, 0); s = wait_turn(C, 0)
    ok(s['players'][1]['cash'] == co - 682500 and s['players'][0]['cash'] == cu + 682500, '통행료 68.3만원(682,500): 은지 -68.25만 · 유진 +68.25만 (1곳 보유 ×1)', (co, s['players'][1]['cash'], cu, s['players'][0]['cash']))

    # 유진이 두 번째 특수 관광지 25 설악산 공룡능선도 보유 → 통행료 ×2 (68.25만 → 136.5만)
    set_bm(C, {'owners': {'5': {'p': 0, 'lv': 3}, '17': {'p': 0, 'lv': 0}, '25': {'p': 0, 'lv': 0}}})
    ci17 = cell_info(C, 17); ci25 = cell_info(C, 25)
    ok('🏝️×2' in ci17['pr'] and '136.5만원' in ci17['title'] and '×2' in ci17['title'], '특수 관광지 2곳 보유 → 17번 칸 배지 🏝️×2 · 통행료 136.5만원(68.25만×2)', (ci17['pr'], ci17['title']))
    ok('🏝️' in ci25['pr'] and '통행료 185.5만원' in ci25['title'] and '×2' in ci25['title'], '25번 설악산 공룡능선: 92.75만→185.5만원(×2)', (ci25['pr'], ci25['title']))
    ok(st(C)['owners'].get('25') == {'p': 0, 'lv': 0}, '25번 칸 유진 소유', st(C)['owners'].get('25'))
    # 은지 pos 12 → 2+3=5 → 17 (유진의 2배 관광지): 통행료 136.5만원
    set_bm(C, {'pos': [9, 12], 'cash': [5000000, 5000000], 'turn': 1})
    do_roll(C, 2, 3); m = wait_modal(C, want=lambda x: '통행료' in x['title'])
    ok(m is not None and '136.5만원' in norm(m['text']) and '×2' in norm(m['text']), '은지가 2배 관광지(17)에 도착 → 통행료 136.5만원 (×2)', norm(m['text'])[:100] if m else None)
    click_pick(C, 0); s = wait_turn(C, 0)
    ok(s['players'][1]['cash'] == 5000000 - 1365000 and s['players'][0]['cash'] == 5000000 + 1365000, '×2 통행료 136.5만원(1,365,000)이 실제로 오간다', (s['players'][0]['cash'], s['players'][1]['cash']))

    # 내 특수 관광지 재방문 — '이미 보유한 내 관광지!' 안내만 · 매입/증축/통행료 0
    set_bm(C, {'pos': [12, 0], 'turn': 0})
    cu, co = st(C)['players'][0]['cash'], st(C)['players'][1]['cash']
    mid0 = st(C)['mission']
    do_roll(C, 2, 3); s = wait_until(lambda: (lambda q: q if (q['turn'] == 1 and not q['busy'] and modal_info(C) is None) else None)(st(C)), 6000)
    ok(bool(s), '내 🏝️ 관광지(17) 재도착 → 팝업 없이 다음 턴', (st(C)['turn'], modal_info(C)))
    tt = toast_txt(C)
    ok('이미 보유한 내 관광지' in tt[1] and '증축 불가' in tt[1], '토스트 「🏝️ 이미 보유한 내 관광지! (증축 불가)」', tt)
    ok(any('이미 보유한 내 관광지' in l for l in st(C)['log']), '로그에도 이미 보유한 내 관광지 안내', st(C)['log'][:2])
    ok(st(C)['players'][0]['cash'] == cu and st(C)['players'][1]['cash'] == co and st(C)['owners'].get('17') == {'p': 0, 'lv': 0}, '내 관광지 재방문: 중복 매입·통행료·통행료 수령 0', (cu, co, st(C)['owners'].get('17')))
    ok(st(C)['mission'] == mid0, '내 관광지 재방문: 애정 미션 없음', st(C)['mission'])

    # ══════════════════════ E. 💞 애정 미션 카드 ══════════════════════
    print('\nE. 💞 애정 미션 — 상대 땅에서만 · 보드 아래 고정 카드 · 완료 체크 · 다음 미션까지 유지')
    set_bm(C, {'owners': {'5': {'p': 0, 'lv': 0}, '13': {'p': 1, 'lv': 0}}, 'pos': [9, 0], 'cash': [8000000, 8000000], 'turn': 0})
    # 유진(0): 2+3=5 → 14 KTX → 은지의 제주(13) → 통행료 + 미션
    do_roll(C, 2, 3); m = wait_modal(C, want=lambda x: 'KTX' in x['title'])
    C.evaluate("() => document.querySelector('#bmModal [data-bm-transit=\"13\"]').click()")
    m = wait_modal(C, want=lambda x: '통행료' in x['title'])
    mt = m['text'].split('💞 애정 미션')[-1].strip().split('\n')[0].strip() if m else ''
    ok(m is not None and '통행료' in m['title'] and '애정 미션' in norm(m['text']) and '은지의 여행지' in norm(m['text']),
       '은지 땅 제주(13) 도착 → 통행료 + 💞 애정 미션 팝업', norm(m['text'])[:90] if m else None)
    ok('통행료 27만원' in norm(m['text']), '제주(lv0) 통행료 27만원 (135만×20%)', norm(m['text'])[:60])
    click_pick(C, 0); s = wait_turn(C, 1)
    mis = s['mission']
    ok(mis is not None and mis['from'] == 0 and mis['to'] == 1 and mis['place'] == '일출봉' and mis['done'] is False,
       '미션 상태 저장: 유진→은지 · 일출봉 · 미완료', mis)
    mc = mission_card(C)
    ok(mc is not None and '💞 애정 미션' in mc['text'] and mt in mc['text'], '보드 아래 카드에 미션 문구가 그대로 남아 있다 (팝업이 사라져도 유지)', (mt, mc and mc['text']))
    ok('유진' in mc['text'] and '은지' in mc['text'] and '→' in mc['text'] and '일출봉' in mc['text'],
       '카드에 누구 → 누구 · 어느 여행지 표시', mc['text'][:50])
    ok(mc['mid'] != '' and mc['cls'].find('empty') < 0, '미션 카드 활성(data-mid) · empty 아님', (mc['mid'], mc['cls']))
    bad, r = overflow(C)
    ok(not bad, '320px 미션 카드 가로 넘침 0', r)
    C.screenshot(path=SHOTS + '/320-mission-card.png')
    # 완료 체크
    C.evaluate("() => document.getElementById('bmMissionDone').click()")
    C.wait_for_timeout(250)
    mc2 = mission_card(C)
    s = st(C)
    ok(s['mission']['done'] is True and mc2['done'] and '✓ 완료!' in mc2['text'] and 'done' in mc2['cls'],
       '「✓ 다 했어요」 → 완료 ✓ 표시 · 상태 done', (s['mission'], mc2))
    # 다음 상대 땅(은지 차례에 유진 땅 5로) → 새 미션으로 교체
    old_mid = mc2['mid']
    set_bm(C, {'pos': [0, 0]})   # 은지 pos 0 → 1+4=5 → 유진의 거제(5)
    do_roll(C, 1, 4); m = wait_modal(C, want=lambda x: '통행료' in x['title'])
    click_pick(C, 0); s = wait_turn(C, 0)
    mis2 = s['mission']
    mc3 = mission_card(C)
    ok(mis2 is not None and mis2['from'] == 1 and mis2['to'] == 0 and mis2['mid'] != old_mid and mis2['done'] is False and mc3['mid'] == mis2['mid'],
       '다음 상대 땅(거제) → 새 미션으로 교체 (은지→유진 · 새 mid · 미완료)', (mis2, mc3['mid'] != old_mid))
    ok('은지' in mc3['text'] and '거제' in mc3['text'], '카드: 은지 → 유진 · 거제', mc3['text'][:50])
    # 미션은 다음 상대 땅 도착까지 계속 유지 (유진이 다른 칸(황금열쇠)을 지나도 그대로)
    do_roll(C, 1, 2)   # 유진 pos 0 → 3 황금열쇠
    m = wait_modal(C, timeout=8000)
    ok(m is not None and '황금열쇠' in m['title'], '유진 0 → 3 황금열쇠', m and m['title'])
    click_pick(C, 0); wait_turn(C, 1)
    mc4 = mission_card(C)
    ok(mc4['mid'] == mis2['mid'] and mc4['text'] == mc3['text'] and st(C)['mission']['mid'] == mis2['mid'],
       '다른 칸을 지나 턴이 바뀌어도 미션 카드는 그대로 유지', mc4['text'][:40])

    # ══════════════════════ F. 매각 · 긴급 대출 ══════════════════════
    print('\nF. 💸 자금 부족 구제 — 매각 · 긴급 대출 · 출발 통과 자동 상환 · 마지막에만 파산 (한 폰)')
    C.click('#bmQuit'); m = wait_modal(C); click_pick(C, 0)
    wait_until(lambda: st(C)['phase'] == 'setup', 3000)
    C.click('[data-bm-mode="local"]'); C.wait_for_timeout(400)
    # F1. 대출로 버티기: 유진 cash 30만, 은지의 제주(13, lv2) 통행료 56.7만(27만×2.1) > 30만
    set_bm(C, {'owners': {'6': {'p': 0, 'lv': 1}, '10': {'p': 0, 'lv': 2}, '13': {'p': 1, 'lv': 2}},
               'cash': [300000, 8000000], 'pos': [10, 0], 'debt': [0, 0], 'loans': [0, 0], 'turn': 0})
    do_roll(C, 1, 2)   # 유진 10 → 13 (은지 제주 lv2)
    m = wait_modal(C, want=lambda x: '통행료' in x['title'])
    ok(m is not None and '통행료 56.7만원' in norm(m['text']) and '애정 미션' in norm(m['text']), '은지 제주(lv2) 도착 → 통행료 56.7만원 + 애정 미션 팝업', norm(m['text'])[:70] if m else None)
    click_pick(C, 0)   # 통행료 내기 → 현금 부족 → 구제 모달
    m = wait_modal(C, want=lambda x: '부족' in x['title'])
    ok(m is not None and '💸 여행 자금이 부족해요!' in m['title'], '현금 < 통행료 → 바로 파산하지 않고 「💸 여행 자금이 부족해요!」 구제 모달', m and m['title'])
    txt = norm(m['text'])
    ok('통행료 56.7만원' in txt and '30만원' in txt and '부족액 26.7만원' in txt, '모달: 필요 56.7만 · 보유 30만 · 부족 26.7만', txt[:110])
    ok(m['loan'] is not None and '긴급 대출 +300만원' in m['loan'] and '남은 기회 2/2' in m['loan'] and '갚을 돈 +330만원' in m['loan'],
       '💳 커플 긴급 대출 버튼: +300만원 · 남은 기회 2/2 · 갚을 돈 330만원', m['loan'])
    ok(len(m['sells']) == 2 and any('진주 남강' in s['t'] and '+86.3만원' in s['t'] for s in m['sells'])
       and any('안목해변' in s['t'] and '+165.6만원' in s['t'] for s in m['sells']),
       '🏠 매각 목록: 진주 남강 +86.3만원(85만+45% 38.25만=123.25만의 70% → 86.275만) · 안목해변 +165.6만원(110만+115% 126.5만=236.5만의 70% → 165.55만)', m['sells'])
    ok(len(m['btns']) == 1 and m['btns'][0]['dis'] and '아직 26.7만원 부족해요' in m['btns'][0]['t'], '아직 부족 → 통행료 버튼 잠김 「아직 26.7만원 부족해요」', (m['btns'], m['btns'][0]['dis'] if m['btns'] else None))
    ok(card_ok(C)[0], '320px 구제 모달 가로 넘침 0', card_ok(C)[1])
    C.screenshot(path=SHOTS + '/320-rescue.png')
    # 대출 받기
    C.evaluate("() => document.querySelector('#bmModal [data-bm-loan]').click()")
    C.wait_for_timeout(300)
    m = modal_info(C); s = st(C)
    ok(s['players'][0]['cash'] == 3300000 and s['players'][0]['debt'] == 3300000 and s['players'][0]['loans'] == 1,
       '긴급 대출 +300만원: 현금 330만 · 빚 330만 · 대출 1회', (s['players'][0]['cash'], s['players'][0]['debt'], s['players'][0]['loans']))
    ok(m['btns'][0]['dis'] is False and '통행료 내기 · 56.7만원' in m['btns'][0]['t'], '현금이 채워지면 「✅ 통행료 내기 · 56.7만원」 버튼 활성', m['btns'])
    ok('지금 빚 330만원' in norm(m['text']) and '남은 기회 1/2' in (m['loan'] or ''), '모달에 빚 330만 · 남은 대출 기회 1/2 표시', norm(m['text'])[:120])
    # 통행료 내기 → 게임 계속
    click_pick(C, 0)
    s = wait_turn(C, 1)
    ok(s['players'][0]['cash'] == 2733000 and s['players'][1]['cash'] == 8567000, '통행료 지불 완료 후 게임 계속 — 유진 273.3만 · 은지 856.7만', (s['players'][0]['cash'], s['players'][1]['cash']))
    ok(not s['over'] and s['turn'] == 1, '파산 아님 · 은지 차례로 계속 진행', (s['over'], s['turn']))
    ok(any('긴급 여행 대출' in l for l in s['log']) and any('통행료' in l and '→' in l for l in s['log']), '로그: 긴급 여행 대출 + 통행료 지불', s['log'][:4])
    wd = C.evaluate("() => [...document.querySelectorAll('.bm-wdebt')].map(e => e.innerText)")
    ok(any('330만' in x for x in wd), '지갑 칸에 💳 빚 표시(-330만)', wd)

    # F2. 매각으로 버티기: 은지 차례 — 은지 cash 10만, 유진의 안목해변(10, lv3) 통행료 66만(22만×3)
    set_bm(C, {'owners': {'6': {'p': 1, 'lv': 0}, '10': {'p': 0, 'lv': 3}, '13': {'p': 1, 'lv': 2}}, 'cash': [3000000, 100000], 'pos': [10, 7], 'turn': 1})
    C.wait_for_timeout(200)
    # 은지 차례(turn 1) 유지 확인 — 이전 턴 넘김으로 turn=1
    ok(st(C)['turn'] == 1, 'F2 시작 — 은지 차례', st(C)['turn'])
    do_roll(C, 1, 2)   # 은지 7 → 10 (유진의 안목해변 lv3: 22만×3 = 66만)
    m = wait_modal(C, want=lambda x: '통행료' in x['title'])
    ok(m is not None and '통행료 66만원' in norm(m['text']), '은지가 유진 안목해변(lv3)에 도착 → 통행료 66만원 팝업', norm(m['text'])[:60] if m else None)
    click_pick(C, 0)
    m = wait_modal(C, want=lambda x: '부족' in x['title'])
    ok(m is not None and '통행료 66만원' in norm(m['text']) and '10만원' in norm(m['text']) and '부족액 56만원' in norm(m['text']),
       '은지 통행료 66만 > 현금 10만 → 부족액 56만 구제 모달', norm(m['text'])[:100] if m else None)
    sells = m['sells']
    ok(len(sells) == 2 and any('진주 남강' in s['t'] and '+59.5만원' in s['t'] for s in sells) and any('일출봉' in s['t'] and '+203.2만원' in s['t'] for s in sells),
       '은지 매각 목록: 진주 남강 +59.5만원(85만×70%) · 제주 일출봉 +203.2만원(135만+115% 155.25만=290.25만의 70% → 203.175만)', sells)
    # 진주 남강 매각 → 10만 + 59.5만 = 69.5만 → 통행료 66만을 낼 수 있다 (버튼 활성)
    C.evaluate("() => { const s = [...document.querySelectorAll('#bmModal [data-bm-sell]')].find(b => b.innerText.includes('진주')); if (s) s.click(); }")
    C.wait_for_timeout(300)
    m = modal_info(C); s = st(C)
    ok('6' not in s['owners'] and s['players'][1]['cash'] == 695000 and m['btns'][0]['dis'] is False and '통행료 내기 · 66만원' in m['btns'][0]['t'],
       '진주 남강 매각 → 빈 땅 · 현금 69.5만 · 통행료 66만 버튼 활성', (list(s['owners'].keys()), s['players'][1]['cash'], m['btns'][0]['t']))
    ok('진주 남강' not in ' '.join(x['t'] for x in m['sells']), '판 땅은 매각 목록에서 사라진다', [x['t'] for x in m['sells']])
    # 일출봉(제주)도 매각 → 69.5만 + 203.175만 = 272.675만
    C.evaluate("() => { const s = [...document.querySelectorAll('#bmModal [data-bm-sell]')].find(b => b.innerText.includes('일출봉')); if (s) s.click(); }")
    C.wait_for_timeout(300)
    m = modal_info(C); s = st(C)
    ok('13' not in s['owners'] and s['players'][1]['cash'] == 695000 + 2031750, '제주 일출봉 매각 (+203.2만) → 현금 272.675만', (list(s['owners'].keys()), s['players'][1]['cash']))
    ok(m['btns'][0]['dis'] is False and '통행료 내기 · 66만원' in m['btns'][0]['t'], '매각으로 채워지면 통행료 버튼 활성', m['btns'])
    click_pick(C, 0); s = wait_turn(C, 0)
    ok(s['players'][1]['cash'] == 2726750 - 660000 and s['players'][0]['cash'] == 3000000 + 660000 and s['owners'].get('10') == {'p': 0, 'lv': 3},
       '매각으로 버티기 성공 — 은지 206.675만 · 유진 366만 · 게임 계속', (s['players'][1]['cash'], s['players'][0]['cash']))
    ok(any('매각' in l and '진주 남강' in l for l in s['log']) and any('매각' in l and '일출봉' in l for l in s['log']) and any('통행료' in l and '→' in l for l in s['log']),
       '로그: 진주 남강 매각 · 일출봉 매각 · 통행료 지불', [norm(l) for l in s['log'][:5]])
    c6 = cell_info(C, 6); c13 = cell_info(C, 13)
    ok(c6['own'] is None and c13['own'] is None and 'own' not in c6['cls'], '판 땅은 보드에서 빈 땅(주인 없음)으로 돌아간다', (c6['cls'], c13['cls']))

    # F3. 출발 통과 자동 상환 — 유진 빚 330만, pos 27 → 1+2=3 → 출발 통과하며 지원금 150만 자동 상환
    set_bm(C, {'owners': {'10': {'p': 0, 'lv': 1}}, 'cash': [1000000, 5000000], 'pos': [27, 0], 'debt': [3300000, 0], 'loans': [1, 0], 'turn': 0})
    do_roll(C, 1, 2)   # 27 → 0(통과) → 2 동성로(55만)
    m = wait_modal(C, timeout=8000)
    if m and '안 사기' in ' '.join(b['t'] for b in m['btns']):
        click_pick(C, 1)
    s = wait_turn(C, 1)
    p0 = s['players'][0]
    ok(p0['debt'] == 1800000 and p0['cash'] == 1000000 and p0['pos'] == 2, '출발 통과: 지원금 150만원이 빚에서 자동 상환 (빚 330→180만 · 현금은 그대로)', (p0['debt'], p0['cash'], p0['pos']))
    ok(any('자동 상환' in l and '150만원' in l and '남은 빚 180만원' in l for l in s['log']), '로그: 긴급 대출 150만원 자동 상환 (남은 빚 180만원)', [norm(l) for l in s['log'][:4]])

    # F4. 다 써도 모자랄 때만 파산 — 은지 땅 0 · 대출 2/2 다 씀 · 현금 0.5만, 유진 안목해변(lv1) 통행료 33만(22만×1.5)
    set_bm(C, {'owners': {'10': {'p': 0, 'lv': 1}}, 'cash': [8000000, 5000], 'pos': [10, 7], 'debt': [1800000, 6600000], 'loans': [1, 2], 'turn': 1})
    C.wait_for_timeout(200)
    ok(st(C)['turn'] == 1, 'F4 — 은지 차례', st(C)['turn'])
    do_roll(C, 1, 2)   # 은지 7 → 10 (유진 안목해변 lv1: 22만×1.5 = 33만)
    m = wait_modal(C, want=lambda x: '통행료' in x['title'])
    ok(m is not None and '통행료 33만원' in norm(m['text']), '은지가 유진 안목해변(lv1)에 도착 → 통행료 33만원 팝업', norm(m['text'])[:60] if m else None)
    click_pick(C, 0)
    m = wait_modal(C, want=lambda x: '부족' in x['title'])
    txt = norm(m['text']) if m else ''
    ok(m is not None and '대출 한도를 모두 썼어요' in txt and '팔 수 있는 땅이 없어요' in txt and m['loan'] is None,
       '매각할 땅 0 · 대출 2/2 소진 → 빈 목록 안내', txt[-110:])
    ok(len(m['btns']) == 1 and m['btns'][0]['dis'] is False and '파산하기' in m['btns'][0]['t'], '이때만 「🏳️ 파산하기 (더 모을 수 없어요)」 버튼', m['btns'])
    C.screenshot(path=SHOTS + '/320-rescue-bankrupt.png')
    click_pick(C, 0)
    C.wait_for_timeout(900)
    s = st(C)
    ok(s['over'] is True and s['winner'] == 0 and s['players'][1]['cash'] == 0, '파산 처리 — 은지 여행자금 소진 · 유진 우승', (s['over'], s['winner'], s['players'][1]['cash']))
    rm = wait_modal(C, timeout=4000)
    ok(rm is not None and '우승' in rm['title'] and '유진' in rm['title'], '🏆 결과 팝업 (유진 우승)', rm and rm['title'])
    click_pick(C, 2)   # 그만두기
    wait_until(lambda: st(C)['phase'] == 'setup', 3000)

    # ══════════════════════ G. KTX 환승역 — 보유 자금·상태 표시 ══════════════════════
    print('\nG. 🚄 KTX 환승역 — 💰 내 보유 자금 + 빈 땅/내 땅(증축 차액)/상대 땅(통행료) + 🗺️ 지도 보기(보드 직접 탭 환승)')
    C.click('[data-bm-mode="local"]'); C.wait_for_timeout(400)
    set_bm(C, {'owners': {'5': {'p': 0, 'lv': 0}, '6': {'p': 1, 'lv': 0}, '17': {'p': 0, 'lv': 0}, '26': {'p': 1, 'lv': 3}, '25': {'p': 1, 'lv': 0}},
               'cash': [8500000, 8000000], 'pos': [12, 0], 'debt': [0, 0], 'loans': [0, 0], 'turn': 0})
    do_roll(C, 1, 1)   # 유진 12 + 2 = 14 KTX
    m = wait_modal(C, want=lambda x: 'KTX' in x['title'])
    ok(m is not None and 'KTX 환승역' in m['title'], '유진 12 → 14 KTX 환승역', m and m['title'])
    txt = norm(m['text'])
    ok('💰 내 보유 자금' in txt and '850만원' in txt and 'bm-trcash' in m['html'], 'KTX 팝업 상단에 💰 내 보유 자금 850만원 크게 표시', txt[:60])
    ch = {x['i']: x for x in m['transit']}
    ok(len(ch) == 22, '환승 후보 여행지 22곳', len(ch))
    ok('💰 매입 40만원' in ch['1']['t'] and not ch['1']['off'], '빈 땅(해운대) → 💰 매입 40만원 (60→40만, 살 수 있음)', ch['1']['t'])
    ok('🏗️ 증축 +31.5만원' in ch['5']['t'] and '글램핑장' in ch['5']['t'], '내 땅(거제 lv0) → 🏗️ 증축 +31.5만원 · 글램핑장 (70만×45% 증축 차액)', ch['5']['t'])
    ok('🏝️' in ch['17']['t'] and '내 관광지' in ch['17']['t'] and '이미 보유' in ch['17']['t'], '내 특수 관광지(울릉도) → 🏝️ 내 관광지 · 이미 보유', ch['17']['t'])
    ok('💸' in ch['26']['t'] and '통행료' in ch['26']['t'] and '168만원' in ch['26']['t'], '상대 땅(통영 lv3 리조트) → 💸 토끼 통행료 168만원 (56만×3)', ch['26']['t'])
    ok('💸' in ch['6']['t'] and '통행료 17만원' in ch['6']['t'], '상대 땅(진주 lv0) → 💸 토끼 통행료 17만원 (85만×20%)', ch['6']['t'])
    ok('통행료 92.8만원' in ch['25']['t'] or '통행료 185.5만원' in ch['25']['t'], '상대 특수 관광지(25) → 통행료 표시 (92.75만)', ch['25']['t'])
    ok('💰 매입 210만원' in ch['24']['t'], '24번 안면도(빈 땅 210만) → 💰 매입 210만원 (300→210만)', ch['24']['t'])
    ok(card_ok(C)[0], '320px KTX 환승 팝업 가로 넘침 0 (보유 자금·상태 칩 포함)', card_ok(C)[1])
    C.screenshot(path=SHOTS + '/320-transit-cash.png')

    # ── G2. 🗺️ 지도 보기 — 팝업이 아래 컴팩트 바로 접히고, 보드에서 가고 싶은 칸을 직접 탭해 환승 ──
    tog0 = C.evaluate("() => { const b = document.querySelector('#bmModal [data-bm-trmap]'); return b ? { v: b.getAttribute('data-bm-trmap'), t: b.innerText.trim() } : null; }")
    ok(tog0 == {'v': 'map', 't': '🗺️ 지도 보기'}, 'KTX 팝업 상단(보유 자금 옆)에 「🗺️ 지도 보기」 토글 버튼', tog0)
    ok(C.evaluate("() => !document.getElementById('bmModal').classList.contains('bm-mapmode') && !document.getElementById('bmBoard').classList.contains('bm-picking')"),
       '목록 보기 상태 — 지도 모드 아님 (보드 pickable 0)', '')
    C.evaluate("() => document.querySelector('#bmModal [data-bm-trmap=\"map\"]').click()")
    C.wait_for_timeout(250)
    mp = modal_info(C)
    ok(mp is not None and 'KTX' in mp['title'] and '지도' in mp['title'], '「🗺️ 지도 보기」 누르면 KTX 팝업 제목이 지도 선택 모드로 바뀐다', mp and mp['title'])
    ok('850만원' in norm(mp['text']) and '보드에서' in norm(mp['text']) and '탭' in norm(mp['text']), '지도 모드 컴팩트 바에도 💰 보유 자금 850만원 · 보드 탭 안내', norm(mp['text'])[:90])
    ok(len(mp['transit']) == 0 and 'bm-chips' not in mp['html'], '지도 모드에서는 목록 칩(22개)이 숨는다', len(mp['transit']))
    tog1 = C.evaluate("() => { const b = document.querySelector('#bmModal [data-bm-trmap]'); return b ? { v: b.getAttribute('data-bm-trmap'), t: b.innerText.trim() } : null; }")
    ok(tog1 == {'v': 'list', 't': '📋 목록 보기'}, '지도 모드에서 토글은 「📋 목록 보기」(원래 환승 목록으로 돌아가기)', tog1)
    mcls = C.evaluate("() => document.getElementById('bmModal').className")
    bcls = C.evaluate("() => document.getElementById('bmBoard').className")
    picks = C.evaluate("() => [...document.querySelectorAll('#bmBoard .bm-cell.pickable')].map(c => Number(c.getAttribute('data-bm-cell')))")
    ok('on' in mcls and 'bm-mapmode' in mcls, '팝업이 아래 컴팩트 바로 접힌다 (#bmModal.bm-mapmode)', mcls)
    ok('bm-picking' in bcls, '보드가 지도 선택 모드 (#bmBoard.bm-picking)', bcls)
    ok(sorted(picks) == [1, 2, 4, 5, 6, 8, 9, 10, 12, 13, 15, 16, 17, 18, 19, 20, 22, 23, 24, 25, 26, 27],
       '보드에서 탭할 수 있는 여행지 칸 = 일반 20 + 🏝️ 특수 관광지 2 = 22곳 (출발·황금열쇠·기상·KTX·적금 칸 제외)', picks)
    ok(not any(i in picks for i in (0, 3, 7, 11, 14, 21)), '출발(0)·황금열쇠(3·11)·기상(7)·KTX(14)·적금(21) 칸은 탭 대상 아님', picks)
    lay = C.evaluate("""() => { const m = document.getElementById('bmModal'), c = m.querySelector('.bm-card'), b = document.getElementById('bmBoard');
      const cr = c.getBoundingClientRect(), br = b.getBoundingClientRect(), bb = document.getElementById('bmBody');
      const hit = []; [1, 5, 13, 17, 22, 25, 27].forEach(i => { const e = document.querySelector('[data-bm-cell="' + i + '"]'); const r = e.getBoundingClientRect();
        const el = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); hit.push(!!(el && (el === e || e.contains(el)))); });
      return { modalPE: getComputedStyle(m).pointerEvents, cardPE: getComputedStyle(c).pointerEvents,
        before: getComputedStyle(m, '::before').display,
        card: [Math.round(cr.top), Math.round(cr.bottom), Math.round(cr.left), Math.round(cr.right)], vh: innerHeight, vw: innerWidth,
        board: [Math.round(br.top), Math.round(br.bottom), Math.round(br.left), Math.round(br.right)],
        scrollTop: bb ? Math.round(bb.scrollTop) : null, hit: hit }; }""")
    ok(lay['modalPE'] == 'none' and lay['cardPE'] == 'auto' and lay['before'] == 'none',
       '지도 모드 — 팝업 바깥(어두운 막)은 클릭을 보드로 통과(pointer-events:none), 컴팩트 바만 조작 가능', lay)
    ok(all(lay['hit']), '보드 위 여행지 칸 7곳이 실제로 화면에 보이고 elementFromPoint 로 그 칸이 잡힌다 (팝업에 가리지 않음)', lay['hit'])
    ok(lay['card'][1] <= lay['vh'] and lay['card'][0] >= 0 and lay['card'][2] >= 0 and lay['card'][3] <= lay['vw'],
       '320×568 화면 안에 컴팩트 바가 들어온다 (화면 밖 넘침 0)', lay['card'])
    ok(lay['board'][1] <= lay['card'][0] + 1, '보드 아래끝이 컴팩트 바 위에 있어 보드 전체가 가려지지 않는다', (lay['board'], lay['card']))
    ok(lay['scrollTop'] == 0, '지도 모드를 열면 보드가 맨 위로 스크롤되어 바로 보인다 (bmBody.scrollTop=0)', lay['scrollTop'])
    bad, r = overflow(C)
    ok(not bad, '320px 지도 모드 가로 넘침 0 (모달·보드 포함)', r)
    ok(card_ok(C)[0], '320px 지도 모드 컴팩트 바 가로 넘침 0', card_ok(C)[1])
    C.screenshot(path=SHOTS + '/320-transit-map.png')

    # 📋 목록 보기로 복귀 → 다시 22개 칩 · 지도 모드 해제
    C.evaluate("() => document.querySelector('#bmModal [data-bm-trmap=\"list\"]').click()")
    C.wait_for_timeout(250)
    back = modal_info(C)
    ok(back is not None and back['title'] == '🚄 KTX 환승역' and len(back['transit']) == 22, '「📋 목록 보기」 누르면 원래 KTX 환승 목록(22칩)으로 복귀', back and (back['title'], len(back['transit'])))
    ok(C.evaluate("() => !document.getElementById('bmModal').classList.contains('bm-mapmode') && !document.getElementById('bmBoard').classList.contains('bm-picking') && document.querySelectorAll('#bmBoard .bm-cell.pickable').length === 0"),
       '목록 복귀 시 bm-mapmode · bm-picking · pickable 모두 꺼진다', '')
    ok('어디든 골라 바로 이동해요' in norm(back['text']), '목록 복귀 시 안내 문구도 원래대로', norm(back['text'])[:60])

    # 🗺️ 다시 지도 보기 → 보드 22번(담양 죽녹원 190만) 칸을 진짜 탭(마우스 클릭)해서 환승 → 매입 팝업
    C.evaluate("() => document.querySelector('#bmModal [data-bm-trmap=\"map\"]').click()")
    C.wait_for_timeout(250)
    cbox = C.locator('[data-bm-cell="22"]').bounding_box()
    ok(cbox is not None and cbox['width'] > 10, '지도 모드에서 22번 담양 칸의 화면 좌표를 잡는다', cbox)
    C.mouse.click(cbox['x'] + cbox['width'] / 2.0, cbox['y'] + cbox['height'] / 2.0)
    m = wait_modal(C, want=lambda x: '죽녹원' in x['title'])
    ok(m is not None and '매입' in m['title'] and '죽녹원' in m['title'], '보드 22번 칸을 직접 탭 → 🗺️ 지도가 닫히고 담양 죽녹원 매입 팝업', m and m['title'])
    ok('땅값 190만원' in norm(m['text']) and '190만' in m['btns'][0]['t'], '탭 환승으로 도착한 죽녹원 — 땅값 190만원(270→190만)', (norm(m['text'])[:60], m['btns'][0]['t']))
    ok(C.evaluate("() => !document.getElementById('bmModal').classList.contains('bm-mapmode') && !document.getElementById('bmBoard').classList.contains('bm-picking') && document.querySelectorAll('#bmBoard .bm-cell.pickable').length === 0"),
       '탭 환승 후 지도 모드가 깨끗이 정리된다 (bm-mapmode · bm-picking · pickable 0)', '')
    click_pick(C, 1)   # 안 사기
    s = wait_turn(C, 1)
    ok(s['players'][0]['pos'] == 22 and '22' not in s['owners'], '탭 환승 결과: 유진 22번 칸 도착 · 안 사기 → 빈 땅 유지 · 은지 차례', (s['players'][0]['pos'], list(s['owners'].keys())))
    ok(any('🚄' in l and '죽녹원' in l and '이동' in l for l in s['log']), '로그: 🚄 유진 죽녹원으로 이동', s['log'][:3])

    # 잔액 부족 상태에서 다시 KTX: 현금 50만 → 빈 땅 55만 이상은 🔒 잔액부족 · 매입
    set_bm(C, {'pos': [9, 0], 'cash': [500000, 8000000], 'turn': 0})
    do_roll(C, 2, 3)   # 유진 9 + 5 = 14 KTX
    m = wait_modal(C, want=lambda x: 'KTX' in x['title'])
    txt = norm(m['text']) if m else ''
    ch2 = {x['i']: x for x in m['transit']} if m else {}
    ok('50만원' in txt, '현금 50만원으로 다시 KTX → 💰 내 보유 자금 50만원', txt[:40])
    ok('🔒 잔액부족 · 매입 295만원' in ch2.get('27', {}).get('t', '') and ch2['27']['off'] is True, '현금보다 비싼 빈 땅(자라섬 295만) → 🔒 잔액부족 · off 표시', ch2.get('27'))
    ok('🔒 잔액부족 · 매입 55만원' in ch2.get('2', {}).get('t', '') and ch2['2']['off'] is True, '현금 50만 < 동성로 55만 → 🔒 잔액부족 · off', ch2.get('2'))
    ok('🏗️ 증축 +31.5만원' in ch2.get('5', {}).get('t', '') and ch2['5']['off'] is False, '내 땅 거제 → 현금으로 가능한 증축 차액 31.5만원', ch2.get('5'))
    # 지도 모드에서도 같은 규칙 — 잔액 부족한 빈 땅(2번 동성로)도 탭하면 이동은 되고 잔액 부족 안내가 뜬다
    C.evaluate("() => document.querySelector('#bmModal [data-bm-trmap=\"map\"]').click()")
    C.wait_for_timeout(250)
    ok(C.evaluate("() => { const c = document.querySelector('[data-bm-cell=\"2\"]'); return c.classList.contains('pickable') && getComputedStyle(c).pointerEvents !== 'none'; }"),
       '지도 모드 — 잔액 부족한 빈 땅(2번)도 탭은 가능(잠금 표시는 목록 칩의 규칙, 지도에서는 이동 후 잔액 부족 안내)', '')
    C.screenshot(path=SHOTS + '/320-transit-map-broke.png')
    C.evaluate("() => document.querySelector('#bmModal [data-bm-trmap=\"list\"]').click()")
    C.wait_for_timeout(200)
    click_pick(C, 0); C.wait_for_timeout(900)   # 환승 취소

    # ══════════════════════ I (part 1). 2폰 실시간 대전 ══════════════════════
    print('\nI. 390×844 2폰 실시간 대전 — 내 땅 증축 · 통행료+미션 · 미션 완료 · 매각·대출 동기화 · MAX RAGE')
    ctxA, A = mk('a', tag='A')
    ctxB, B = mk('b', tag='B')
    A.click('[data-bm-mode="online"]'); B.click('[data-bm-mode="online"]')
    A.wait_for_timeout(2500)
    sA, sB = st(A), st(B)
    ok(sA['on']['joined'] and sB['on']['joined'] and sA['on']['peerOnline'] and sB['on']['peerOnline'],
       '두 폰 모두 bluemarble 채널 접속 · 🟢 상대 접속 감지', (sA['on'], sB['on']))
    A.click('#bmOnlineStart'); A.wait_for_timeout(1200)
    both(A, B, 0)
    ok(st(A)['phase'] == 'play' and st(A)['gid'] == st(B)['gid'] != '', '새 게임 시작 → 두 폰 같은 판(gid) · 유진(0) 차례', (st(A)['gid'], st(B)['gid']))
    ok(snd(A)['bmPlaying'] and snd(B)['bmPlaying'], '두 폰 모두 부루마불 BGM 재생', (snd(A)['bmPlaying'], snd(B)['bmPlaying']))

    # A: 2+3=5 거제 매입 lv0 (70만)
    do_roll(A, 2, 3); mA = wait_modal(A); mB = wait_modal(B)
    ok(mA and '매입' in mA['title'] and '거제' in mA['title'] and mB and '거제' in mB['title'] and '고르는 중' in norm(mB['text']),
       '유진 거제 매입 팝업 → 은지 화면에 읽기 전용 미러', (mA and mA['title'], mB and mB['title']))
    click_pick(A, 0)
    both(A, B, 1)
    ok(st(A)['owners'].get('5') == {'p': 0, 'lv': 0} and st(B)['owners'].get('5') == {'p': 0, 'lv': 0} and st(A)['players'][0]['cash'] == 9300000,
       '유진 거제 인수 · 930만 (1,000만−70만) — 양쪽 동기화', (st(A)['owners'], st(B)['players'][0]['cash']))

    # B: 2+3=5 → 유진의 거제(lv0) → 통행료 14만 + 💞 애정 미션 (첫 미션 동기화)
    do_roll(B, 2, 3); mB = wait_modal(B, want=lambda x: '통행료' in x['title']); mA = wait_modal(A, want=lambda x: '통행료' in x['title'])
    ok(mB is not None and '통행료 14만원' in norm(mB['text']) and '유진' in norm(mB['text']) and '애정 미션' in norm(mB['text']),
       '은지가 유진의 거제(lv0)에 도착 → 통행료 14만원 (70만×20%) + 💞 애정 미션', norm(mB['text'])[:80] if mB else None)
    ok(mA is not None and norm(mA['text']) == norm(mB['text']) and len(mA['btns']) == 1, '유진 화면에도 같은 통행료+미션 팝업(읽기 전용)', mA and norm(mA['text'])[:60])
    click_pick(B, 0)
    both(A, B, 0)
    sA, sB = st(A), st(B)
    ok(sA['players'][0]['cash'] == 9440000 and sB['players'][0]['cash'] == 9440000 and sA['players'][1]['cash'] == 9860000 and sB['players'][1]['cash'] == 9860000,
       '통행료 14만: 유진 930→944만 · 은지 1000→986만 — 양쪽 동일', (sA['players'][0]['cash'], sA['players'][1]['cash']))
    ok(sA['mission'] and sB['mission'] and sA['mission']['mid'] == sB['mission']['mid'] and sA['mission']['from'] == 1 and sA['mission']['to'] == 0
       and sA['mission']['place'] == '거제' and sA['mission']['text'] == sB['mission']['text'],
       '💞 애정 미션(은지→유진 · 거제) 양쪽 동기화', (sA['mission'], sB['mission']))
    mcA, mcB = mission_card(A), mission_card(B)
    ok(mcA and mcB and mcA['text'] == mcB['text'] and sA['mission']['text'] in mcA['text'] and '은지' in mcA['text'] and '유진' in mcA['text'] and '→' in mcA['text'],
       '유진·은지 두 폰 보드 아래 카드에 같은 미션 문구·경로 고정 표시', (mcA and mcA['text'][:50], mcB and mcB['text'][:50]))
    A.screenshot(path=SHOTS + '/390-online-mission-a.png')
    B.screenshot(path=SHOTS + '/390-online-mission-b.png')
    # 은지가 '✓ 다 했어요' → 유진 카드도 완료 동기화
    B.wait_for_timeout(150)
    B.evaluate("() => document.getElementById('bmMissionDone').click()")
    got = wait_until(lambda: st(A)['mission'] and st(A)['mission']['done'] is True, 3000)
    ok(bool(got) and mission_card(B)['done'] and mission_card(A)['done'] and '✓ 완료!' in mission_card(A)['text'],
       '은지 폰에서 「✓ 다 했어요」 → 유진 폰 미션 카드도 ✓ 완료! 로 동기화', (st(A)['mission'] and st(A)['mission']['done'], mission_card(A)))

    # A: 4+5=9 → 14 KTX (보유 자금 944만원 · 칩 상태) → 🗺️ 지도 보기로 보드에서 거제(5) 직접 탭 → 내 땅 증축 미러
    do_roll(A, 4, 5); mA = wait_modal(A, want=lambda x: 'KTX' in x['title']); mB = wait_modal(B, want=lambda x: 'KTX' in x['title'])
    tA = norm(mA['text']) if mA else ''
    ok('💰 내 보유 자금' in tA and '944만원' in tA and '내 땅은 증축 차액' in tA, '2폰에서도 KTX 팝업에 💰 내 보유 자금 944만원', tA[:80])
    ok(mB is not None and 'KTX 환승역' in mB['title'] and '보유 자금 944만원' in norm(mB['text']), '은지 화면 미러에도 보유 자금 944만원', mB and norm(mB['text'])[:80])
    chA = {x['i']: x['t'] for x in mA['transit']}
    ok('🏗️ 증축 +31.5만원' in chA.get('5', '') and '💰 매입 85만원' in chA.get('6', '') and '💰 매입 40만원' in chA.get('1', ''),
       'KTX 칩: 내 땅 5 🏗️ 증축 +31.5만원 · 빈 땅 6 💰 매입 85만원 · 빈 땅 1 💰 매입 40만원', (chA.get('5'), chA.get('6'), chA.get('1')))
    # 2폰에서 🗺️ 지도 보기 — 유진 폰만 보드가 탭 대상이 되고, 은지 폰은 같은 팝업의 읽기 전용 미러
    A.evaluate("() => document.querySelector('#bmModal [data-bm-trmap=\"map\"]').click()")
    A.wait_for_timeout(300)
    ok('bm-mapmode' in A.evaluate("() => document.getElementById('bmModal').className") and 'bm-picking' in A.evaluate("() => document.getElementById('bmBoard').className")
       and A.evaluate("() => document.querySelectorAll('#bmBoard .bm-cell.pickable').length") == 22,
       '2폰 — 유진 폰 KTX 팝업이 🗺️ 지도 모드로 접히고 보드 22칸이 탭 대상', '')
    mBm = wait_until(lambda: (lambda m: m if m and '지도에서' in norm(m['text']) else None)(modal_info(B)), 4000)
    ok(mBm is not None and '유진' in norm(mBm['text']) and '보유 자금 944만원' in norm(mBm['text']) and len(mBm['btns']) == 1,
       '은지 폰 미러도 「유진님이 🗺️ 보드 지도에서 이동할 여행지를 고르는 중」으로 바뀐다', mBm and norm(mBm['text'])[:80])
    ok(B.evaluate("() => !document.getElementById('bmModal').classList.contains('bm-mapmode') && !document.getElementById('bmBoard').classList.contains('bm-picking') && document.querySelectorAll('#bmBoard .bm-cell.pickable').length === 0"),
       '은지 폰은 지도 모드가 아니라 읽기 전용 미러 그대로 (보드 탭 대상 없음)', '')
    A.screenshot(path=SHOTS + '/390-online-transit-map-a.png')
    B.screenshot(path=SHOTS + '/390-online-transit-map-b.png')
    box5 = A.locator('[data-bm-cell="5"]').bounding_box()
    A.mouse.click(box5['x'] + box5['width'] / 2.0, box5['y'] + box5['height'] / 2.0)   # 보드 5번 거제 직접 탭
    mA = wait_modal(A, want=lambda x: '증축' in x['title'])
    mB = wait_until(lambda: (lambda m: m if m and '증축' in m['title'] else None)(modal_info(B)), 4000)
    ok(mA is not None and '내 땅 증축' in mA['title'] and '이미 내 여행지' in norm(mA['text']) and '땅값은 이미 냈어요' in norm(mA['text']),
       '유진 내 거제(5) → 🏗️ 내 땅 증축 팝업 (매입 아님)', mA and mA['title'])
    ok(mB is not None and '내 땅을 증축' in norm(mB['text']) and '유진' in norm(mB['text']) and len(mB['btns']) == 1,
       '은지 화면에 「유진님이 내 땅을 증축할 단계를 고르는 중」 읽기 전용 미러', mB and norm(mB['text'])[:80])
    ok(mA['btns'][0]['t'] == '🏕️ 글램핑장 증축 +31.5만원' and '통행료' not in mA['btns'][0]['t'], '증축 버튼: 글램핑장 증축 +31.5만원 (차액만)', mA['btns'])
    click_pick(A, 0)
    both(A, B, 1)
    ok(st(A)['owners'].get('5') == {'p': 0, 'lv': 1} and st(B)['owners'].get('5') == {'p': 0, 'lv': 1} and st(A)['players'][0]['cash'] == 9125000 and st(B)['players'][0]['cash'] == 9125000,
       '증축 결과 양쪽 동기화: 5번 유진 lv1 · 유진 912.5만 (차액 31.5만만)', (st(B)['owners'].get('5'), st(B)['players'][0]['cash']))
    ok(st(A)['log'][:4] == st(B)['log'][:4] and '증축' in st(B)['log'][0], '양쪽 로그 동일 — 거제 글램핑장 증축', st(B)['log'][:2])

    # B: 1+2=3 → 8 여수(100만) 매입 lv0
    do_roll(B, 1, 2); mB = wait_modal(B); wait_modal(A)
    ok(mB and '여수' in mB['title'] and '매입' in mB['title'], '은지 8 여수 밤바다 매입 팝업', mB and mB['title'])
    click_pick(B, 0); both(A, B, 0)
    ok(st(A)['owners'].get('8') == {'p': 1, 'lv': 0} and st(B)['owners'].get('8') == {'p': 1, 'lv': 0} and st(B)['players'][1]['cash'] == 8860000,
       '은지 여수 인수 · 886만 (986만−100만) — 양쪽 동기화', (st(A)['owners'].get('8'), st(B)['players'][1]['cash']))
    old_mid = st(A)['mission']['mid']   # 거제 미션 mid

    # A: 4+5=9 → 14 KTX → 은지의 여수(8) → 통행료 20만 + 💞 애정 미션 → 미션 교체·완료 동기화
    do_roll(A, 4, 5); mA = wait_modal(A, want=lambda x: 'KTX' in x['title']); wait_modal(B, want=lambda x: 'KTX' in x['title'])
    A.evaluate("() => document.querySelector('#bmModal [data-bm-transit=\"8\"]').click()")
    mA = wait_modal(A, want=lambda x: '통행료' in x['title'])
    mB = wait_until(lambda: (lambda m: m if m and '통행료' in m['title'] else None)(modal_info(B)), 4000)
    ok(mA is not None and '통행료 20만원' in norm(mA['text']) and '은지' in norm(mA['text']) and '애정 미션' in norm(mA['text']),
       '유진이 은지의 여수(8)에 도착 → 통행료 20만원 (100만×20%) + 💞 애정 미션', norm(mA['text'])[:90] if mA else None)
    ok(mB is not None and norm(mB['text']) == norm(mA['text']) and len(mB['btns']) == 1, '은지 화면에도 같은 통행료+미션 팝업(읽기 전용)', mB and norm(mB['text'])[:60])
    click_pick(A, 0)
    both(A, B, 1)
    sA, sB = st(A), st(B)
    ok(sA['players'][0]['cash'] == 8925000 and sB['players'][0]['cash'] == 8925000 and sA['players'][1]['cash'] == 9060000 and sB['players'][1]['cash'] == 9060000,
       '통행료 20만: 유진 912.5→892.5만 · 은지 886→906만 — 양쪽 동일', (sA['players'][0]['cash'], sA['players'][1]['cash']))
    ok(sA['mission'] and sB['mission'] and sA['mission']['mid'] == sB['mission']['mid'] and sA['mission']['mid'] != old_mid
       and sA['mission']['from'] == 0 and sA['mission']['to'] == 1 and sA['mission']['place'] == '여수' and sA['mission']['done'] is False,
       '새 💞 애정 미션(유진→은지 · 여수 · 미완료) 양쪽 동기화', (sA['mission'], sB['mission']))
    mcA, mcB = mission_card(A), mission_card(B)
    ok(mcA and mcB and mcA['text'] == mcB['text'] and sA['mission']['text'] in mcA['text'] and '여수' in mcA['text'] and mcA['done'] is False,
       '미션 카드가 새 미션으로 교체되어 두 폰에 동일 표시', (mcA and mcA['text'][:50], mcB and mcB['text'][:50]))
    B.evaluate("() => document.getElementById('bmMissionDone').click()")
    got = wait_until(lambda: st(A)['mission'] and st(A)['mission']['done'] is True, 3000)
    ok(bool(got) and mission_card(B)['done'] and mission_card(A)['done'], '새 미션도 은지 완료 체크 → 유진 카드 ✓ 완료 동기화', st(A)['mission'])

    # B: 2+6=8 → 8+8=16 전주 한옥마을(155만) 매입 lv0
    do_roll(B, 2, 6); mB = wait_modal(B); wait_modal(A)
    ok(mB and '한옥마을' in mB['title'] and '전주' in norm(mB['text']), '은지 16 전주 한옥마을 매입 팝업', (mB and mB['title'], mB and norm(mB['text'])[:40]))
    click_pick(B, 0); both(A, B, 0)
    ok(st(A)['owners'].get('16') == {'p': 1, 'lv': 0} and st(A)['players'][1]['cash'] == 7510000, '은지 전주 한옥마을 인수 · 751만 (906만−155만) — 동기화', (st(A)['owners'].get('16'), st(A)['players'][1]['cash']))

    # A: 🔥 MAX RAGE 꾹 누르기 (1+2 + 보너스 2 = 5칸: pos 8 → 13 제주 일출봉) — 미러 확인
    do_roll(A, 1, 2, max_rage=True)
    fx = wait_until(lambda: A.evaluate("() => { const f = document.querySelector('.bm-rage-fx.full'); return f ? f.innerText.replace(/\\s+/g,' ') : null; }"), 4000, 30)
    ok(bool(fx) and 'MAX RAGE' in fx and '+2' in fx, '🔥 꾹 눌러 MAX RAGE! 폭발 연출 + 보너스 +2칸', fx)
    fxB = wait_until(lambda: B.evaluate("() => { const f = document.querySelector('.bm-rage-fx.full'); return f ? f.innerText.replace(/\\s+/g,' ') : null; }"), 4000, 30)
    ok(bool(fxB) and 'MAX RAGE' in fxB, '은지 폰에도 같은 🔥 MAX RAGE 폭발 미러', fxB)
    mA = wait_modal(A, want=lambda x: '매입' in x['title'])
    wait_modal(B)
    ok(mA is not None and '일출봉' in mA['title'] and '제주' in norm(mA['text']), '보너스 포함 5칸 → 13 제주 성산일출봉 매입 팝업', mA and mA['title'])
    ok('MAX 보너스 +2' in ' '.join(st(A)['log']) and 'MAX 보너스 +2' in ' '.join(st(B)['log']), '양쪽 로그에 MAX 보너스 +2', st(A)['log'][:2])
    ok(st(A)['players'][0]['pos'] == 13 and st(B)['players'][0]['pos'] == 13, '유진 말 13번 칸 — 양쪽 동일', st(B)['players'][0]['pos'])
    click_pick(A, 1); both(A, B, 1)
    ok('13' not in st(A)['owners'] and '13' not in st(B)['owners'] and st(A)['players'][0]['cash'] == 8925000, '안 사기 → 13번 빈 땅 · 현금 그대로', (list(st(A)['owners'].keys()), st(A)['players'][0]['cash']))

    # B: pos 16 → 1+2=3 → 19 포항 호미곶(175만) → 안 사기 → A 차례
    do_roll(B, 1, 2); mB = wait_modal(B); wait_modal(A)
    ok(mB and '호미곶' in mB['title'] and '포항' in norm(mB['text']), '은지 19 포항 호미곶 매입 팝업', (mB and mB['title'], mB and norm(mB['text'])[:30]))
    click_pick(B, 1); both(A, B, 0)
    ok('19' not in st(A)['owners'], '안 사기 → 19번 빈 땅 유지', list(st(A)['owners'].keys()))

    # I2. 2폰에서 자금 부족 → 긴급 대출 → 통행료 지불 (양쪽 동기화)
    b_cash0 = st(B)['players'][1]['cash']
    set_bm(A, {'owners': {'4': {'p': 1, 'lv': 3}}, 'cash': [100000, None], 'pos': [1, 19], 'debt': [0, 0], 'loans': [0, 0], 'turn': 0})
    both(A, B, 0)
    ok(st(B)['owners'].get('4') == {'p': 1, 'lv': 3} and st(B)['players'][0]['cash'] == 100000, '세팅(은지 안동 하회마을 lv3 · 유진 10만) 양쪽 동기화', (st(B)['owners'], st(B)['players'][0]['cash']))
    do_roll(A, 1, 2)   # 유진 1 + 3 = 4 (은지 하회마을 lv3: 13만×3=39만)
    mA = wait_modal(A, want=lambda x: '통행료' in x['title'])
    mB = wait_modal(B, want=lambda x: '통행료' in x['title'])
    ok(mA is not None and '통행료 39만원' in norm(mA['text']) and mB is not None and len(mB['btns']) == 1,
       '유진이 은지 하회마을(lv3)에 도착 → 통행료 39만원(13만×3) 팝업(양쪽 미러)', (mA and norm(mA['text'])[:50], mB and mB['title']))
    click_pick(A, 0)   # 통행료 내기 → 현금 10만 부족 → 구제 모달
    mA = wait_modal(A, want=lambda x: '부족' in x['title'])
    mB = wait_until(lambda: (lambda m: m if m and '부족' in m['title'] else None)(modal_info(B)), 5000)
    ok(mA is not None and '통행료 39만원' in norm(mA['text']) and '10만원' in norm(mA['text']) and '부족액 29만원' in norm(mA['text']),
       '유진 통행료 39만 > 현금 10만 → 구제 모달 (부족 29만)', norm(mA['text'])[:90] if mA else None)
    ok(mB is not None and '유진' in norm(mB['text']) and '마련하려고' in norm(mB['text']) and len(mB['btns']) == 1,
       '은지 폰에도 「유진님이 통행료를 마련하려고…」 안내 미러', mB and norm(mB['text'])[:80])
    ok(len(mA['sells']) == 0 and '팔 수 있는 땅이 없어요' in norm(mA['text']) and '긴급 대출 +300만원' in (mA['loan'] or ''), '유진: 팔 땅 0 · 긴급 대출 가능', (mA['sells'], mA['loan']))
    # 유진 대출 받기 → 양쪽 동기화
    A.evaluate("() => document.querySelector('#bmModal [data-bm-loan]').click()")
    wait_until(lambda: st(B)['players'][0]['debt'] == 3300000, 4000)
    sB = st(B); sA = st(A)
    ok(sA['players'][0]['cash'] == 3100000 and sA['players'][0]['debt'] == 3300000 and sA['players'][0]['loans'] == 1
       and sB['players'][0]['cash'] == 3100000 and sB['players'][0]['debt'] == 3300000 and sB['players'][0]['loans'] == 1,
       '긴급 대출 결과(현금 310만 · 빚 330만 · loans 1) 은지 폰에도 즉시 동기화', (sA['players'][0], sB['players'][0]))
    ok(wait_until(lambda: (lambda m: m if m and '310만원' in norm(m['text']) else None)(modal_info(B)), 3000),
       '은지 폰 미러에도 지금 여행자금 310만원으로 갱신', modal_info(B) and norm(modal_info(B)['text'])[:80])
    ok('지금 빚 330만원' in norm(modal_info(A)['text']) and '통행료 내기 · 39만원' in modal_info(A)['btns'][0]['t'], '유진 폰 모달: 빚 330만 · 통행료 내기 버튼 활성', modal_info(A)['btns'])
    click_pick(A, 0)
    both(A, B, 1)
    sA, sB = st(A), st(B)
    ok(sA['players'][0]['cash'] == 2710000 and sB['players'][0]['cash'] == 2710000 and sA['players'][1]['cash'] == b_cash0 + 390000 and sB['players'][1]['cash'] == b_cash0 + 390000,
       '통행료 39만 지불 후 양쪽 지갑 동일: 유진 271만(310만−39만) · 은지 +39만', (sA['players'][0]['cash'], sA['players'][1]['cash'], b_cash0))
    ok(sA['log'][:3] == sB['log'][:3] and '통행료' in sB['log'][0], '양쪽 로그 동일 — 통행료 지불', sB['log'][:3])
    ok(any('330만' in x for x in A.evaluate("() => [...document.querySelectorAll('.bm-wdebt')].map(e => e.innerText)"))
       and any('330만' in x for x in B.evaluate("() => [...document.querySelectorAll('.bm-wdebt')].map(e => e.innerText)")), '양쪽 지갑에 💳 빚 표시', '')
    ok(st(B)['mission'] and st(A)['mission']['mid'] == st(B)['mission']['mid'] and st(B)['mission']['place'] == '하회마을',
       '이번 통행료로 새 미션(하회마을)도 양쪽 동기화', st(B)['mission'])

    # I3. 2폰 매각 동기화: 은지 차례 1+2=3 → 19+3=22 담양 죽녹원 → 안 사기 → 유진 차례
    do_roll(B, 1, 2); mB = wait_modal(B); wait_modal(A)
    ok(mB and '죽녹원' in mB['title'] and '담양' in norm(mB['text']), '은지 22 담양 죽녹원 매입 팝업', (mB and mB['title'], mB and norm(mB['text'])[:30]))
    click_pick(B, 1); both(A, B, 0)
    b_cash1 = st(B)['players'][1]['cash']
    # 유진: 은지 하회마을(lv3) 39만 > 현금 10만 → 매각(진주 남강 lv0 +59.5만)으로 마련
    set_bm(A, {'owners': {'4': {'p': 1, 'lv': 3}, '6': {'p': 0, 'lv': 0}}, 'cash': [100000, None], 'pos': [1, 22], 'debt': [3300000, 0], 'loans': [1, 0], 'turn': 0})
    both(A, B, 0)
    do_roll(A, 1, 2)   # 유진 1 + 3 = 4 (은지 하회마을 lv3 39만)
    wait_modal(A, want=lambda x: '통행료' in x['title']); wait_modal(B, want=lambda x: '통행료' in x['title'])
    click_pick(A, 0)   # 통행료 내기 → 부족 → 구제 모달
    mA = wait_modal(A, want=lambda x: '부족' in x['title'])
    wait_until(lambda: (lambda m: m if m and '부족' in m['title'] else None)(modal_info(B)), 5000)
    ok(mA is not None and len(mA['sells']) == 1 and '진주 남강' in mA['sells'][0]['t'] and '+59.5만원' in mA['sells'][0]['t'],
       '2폰 구제 모달 — 유진 매각 목록: 진주 남강 +59.5만원 (85만×70%)', mA and mA['sells'])
    ok('남은 기회 1/2' in (mA['loan'] or ''), '대출 남은 기회 1/2 (앞서 1회 사용)', mA and mA['loan'])
    A.evaluate("() => document.querySelector('#bmModal [data-bm-sell]').click()")
    wait_until(lambda: (lambda q: q if (len(q['owners']) == 1 and '6' not in q['owners'] and q['players'][0]['cash'] == 695000) else None)(st(B)), 4000)
    sB = st(B)
    ok('6' not in sB['owners'] and sB['players'][0]['cash'] == 695000 and '6' not in st(A)['owners'],
       '매각(진주 남강 +59.5만) 결과 은지 폰에도 즉시 동기화 — 유진 현금 69.5만 · 빈 땅', (sB['owners'], sB['players'][0]['cash']))
    ok(wait_until(lambda: (lambda m: m if m and '69.5만원' in norm(m['text'] or '') else None)(modal_info(B)), 3000)
       or (modal_info(B) and '69.5만원' in norm(modal_info(B)['text'])), '은지 폰 미러에도 현금 69.5만원 갱신', '')
    mA = modal_info(A)
    ok('통행료 내기 · 39만원' in mA['btns'][0]['t'] and mA['btns'][0]['dis'] is False, '매각 후 통행료 내기 버튼 활성', mA['btns'])
    click_pick(A, 0)
    both(A, B, 1)
    sA, sB = st(A), st(B)
    ok(sA['players'][0]['cash'] == 305000 and sB['players'][0]['cash'] == 305000 and sA['players'][1]['cash'] == b_cash1 + 390000 and sB['players'][1]['cash'] == b_cash1 + 390000,
       '통행료 지불 후 양쪽 동일: 유진 30.5만(69.5만−39만) · 은지 +39만', (sA['players'][0]['cash'], sA['players'][1]['cash'], b_cash1))
    ok(any('매각' in l and '진주 남강' in l for l in sB['log']) and sA['log'][:4] == sB['log'][:4], '양쪽 로그 동일 — 진주 남강 매각 · 통행료', sB['log'][:3])

    # 은지 차례: 1+2=3 → 22+3=25 🏝️ 설악산 공룡능선(265만) → 안 사기 → 유진 차례
    do_roll(B, 1, 2); mB = wait_modal(B); wait_modal(A)
    ok(mB and '공룡능선' in mB['title'] and '특수 관광지' in norm(mB['text']), '은지 25 🏝️ 설악산 공룡능선 매입 팝업 (특수 관광지)', (mB and mB['title'], mB and norm(mB['text'])[:40]))
    click_pick(B, 1); both(A, B, 0)
    ok('25' not in st(A)['owners'], '안 사기 → 25번 빈 땅 유지', list(st(A)['owners'].keys()))

    # 유진 차례: 1+1=2 → 4+2=6 (이미 판 빈 땅!) → 현금 30.5만 < 85만 → 잔액 부족 안내 (중복 매입 없음)
    do_roll(A, 1, 1); mA = wait_modal(A, want=lambda x: '잔액' in x['title'])
    ok(mA is not None and '잔액 부족' in mA['title'] and '85만원' in norm(mA['text']) and '30.5만원' in norm(mA['text']),
       '판 땅(진주)은 빈 땅 → 현금 30.5만 < 85만 → 잔액 부족 안내 (중복 매입 없음)', norm(mA['text'])[:80] if mA else None)
    wait_modal(B)
    click_pick(A, 0); both(A, B, 0)   # 1+1 더블 → 유진 한 번 더 (턴 유지)
    ok('6' not in st(A)['owners'] and '6' not in st(B)['owners'] and st(A)['players'][0]['cash'] == 305000, '빈 땅 유지 · 현금 그대로', (st(B)['owners'], st(B)['players'][0]['cash']))

    # I4. 새로고침 이어하기 — localStorage 백업에 mission · debt 포함
    gid_before = st(A)['gid']
    mis_before = st(A)['mission']['mid']
    A.evaluate("() => location.reload()")
    A.wait_for_selector('#views:not([hidden])', timeout=30000)
    A.wait_for_timeout(2200)
    A.evaluate("() => document.querySelector('#gameCard .mini-card.game').click()")
    A.wait_for_timeout(700)
    A.click('#gameSwitch button[data-gm=\"bm\"]')
    A.wait_for_timeout(1200)
    A.click('[data-bm-mode=\"online\"]')
    got = wait_until(lambda: (lambda s: s if (s['phase'] == 'play' and s['gid'] == gid_before and not s['busy']) else None)(st(A)), 8000)
    sA = st(A)
    ok(bool(got) and sA['gid'] == gid_before and sA['owners'].get('4') == {'p': 1, 'lv': 3} and sA['players'][0]['debt'] == 3300000
       and sA['players'][0]['cash'] == 305000 and sA['mission'] and sA['mission']['mid'] == mis_before,
       '새로고침 후 이어하기 — 판(gid)·소유·빚(330만)·현금 30.5만·💞 애정 미션까지 그대로 복원', (sA['gid'] == gid_before, sA['owners'], sA['players'][0]['debt'], sA['mission']))
    ok(snd(A)['bmPlaying'] and snd(A)['state'] == 'running', '새로고침 후 부루마불에 다시 들어와도 BGM 재생 · AudioContext running', snd(A))
    mcA = mission_card(A)
    ok(mcA is not None and sA['mission']['text'] in mcA['text'], '이어하기 후에도 미션 카드가 보드 아래 그대로', mcA and mcA['text'][:40])

    # 정리: 두 폰 부루마불 그만두기
    for pgx in (A, B):
        if pgx is A and modal_info(pgx):
            click_pick(pgx, 0); pgx.wait_for_timeout(500)
    A.click('#bmQuit')
    mA = wait_modal(A)
    if mA:
        click_pick(A, 0)
    A.wait_for_timeout(600)

    # ══════════════════════ H. AI 짝꿍 모드 ══════════════════════
    print('\nH. 🤖 AI 짝꿍 모드 — 내 땅 증축(차액) · AI 자동 진행 · 통행료는 상대 땅에서만')
    # 은지(B) 폰으로 AI 모드: 내(은지) vs 🤖 유진 AI
    enter_bm(B, 'b')
    B.click('[data-bm-mode="ai"]')
    wait_until(lambda: st(B)['phase'] == 'play' and st(B)['mode'] == 'ai', 3000)
    sB = st(B)
    ok(sB['mode'] == 'ai' and sB['players'][0]['ai'] is False and sB['players'][1]['ai'] is True, 'AI 모드 — 내 말(0) vs 🤖 AI(1)', sB['players'])
    ok(snd(B)['bmPlaying'], 'AI 모드에서도 부루마불 BGM 재생', snd(B)['bmPlaying'])
    do_roll(B, 2, 3); m = wait_modal(B)
    ok(m and '거제' in m['title'] and '매입' in m['title'], 'AI 모드 — 내 차례 거제 매입 팝업', m and m['title'])
    click_pick(B, 0); B.wait_for_timeout(800)
    # AI 차례가 자동으로 굴리고 내 차례로 돌아올 때까지
    end = time.time() + 20
    while time.time() < end:
        sB = st(B)
        if sB['turn'] == 0 and not sB['busy'] and modal_info(B) is None and any('AI' in l and ('🎲' in l or '💸' in l or '🏷️' in l or '🏨' in l or '🏝️' in l) for l in sB['log']):
            break
        if sB['over']:
            break
        time.sleep(0.2)
    sB = st(B)
    ok(sB['turn'] == 0 and any('AI' in l for l in sB['log'][:8]), '🤖 AI가 스스로 굴려 움직이고 내 차례로 돌아온다', (sB['turn'], sB['log'][:3]))
    # 내 차례: 2+3=5 → 14 KTX → 내 거제(5) → 증축(차액 31.5만)
    set_bm(B, {'pos': [9, None]})
    do_roll(B, 2, 3); m = wait_modal(B, want=lambda x: 'KTX' in x['title'])
    B.evaluate("() => document.querySelector('#bmModal [data-bm-transit=\"5\"]').click()")
    m = wait_modal(B, want=lambda x: '증축' in x['title'])
    ok(m is not None and '내 땅 증축' in m['title'] and '증축 차액' in norm(m['text']) and m['btns'][0]['t'] == '🏕️ 글램핑장 증축 +31.5만원',
       'AI 모드에서도 내 거제 → 내 땅 증축 팝업 (차액 31.5만 · 매입 아님)', (m and m['title'], m and [b['t'] for b in m['btns']]))
    c0 = st(B)['players'][0]['cash']
    click_pick(B, 0); B.wait_for_timeout(900)
    sB = st(B)
    ok(sB['owners'].get('5') == {'p': 0, 'lv': 1} and c0 - sB['players'][0]['cash'] == 315000, 'AI 모드 내 땅 증축 — 차액 31.5만원만 결제', (sB['owners'].get('5'), c0 - sB['players'][0]['cash']))

    # 새로고침 전 BGM 설정 유지 확인을 위해 마무리
    ctxA.close(); ctxB.close(); ctxC.close()

    print('\nJ. DB 쓰기 · 다른 방 무변경 · 정리')
    gwrites = [w for w in writes if not any(k in w['u'] for k in ('room_code=eq.' + code, 'room_code=eq.' + code2, "room_code=eq." + urllib.parse.quote(code), "room_code=eq." + urllib.parse.quote(code2)))]
    # 게임 중 초대/방 관련 외의 쓰기는 없어야 한다 (방 생성은 make_room 에서 REST 로 직접 했다)
    ok(len(gwrites) == 0, '테스트 방 밖 Supabase 쓰기 0건', [w['u'][-60:] for w in gwrites[:3]])
    ok(len(writes) == 0, '게임 중 Supabase DB 쓰기 0건 (Realtime Broadcast 만 사용)', [w['u'].split('/rest/v1/')[-1][:40] for w in writes[:3]])
    ok(not any(('토끼와흑곰' in r['u'] or 'couple-review' in r['u'] or '토끼와흑곰' in (r['b'] or '') or 'couple-review' in (r['b'] or '')) for r in reqs),
       '유진·은지 실제 방(토끼와흑곰)·couple-review 를 건드린 요청 0건', '')
    AFTER_MAIN = snapshot_room('토끼와흑곰')
    AFTER_REVIEW = snapshot_room('couple-review')
    ok(AFTER_MAIN == BEFORE_MAIN, '토끼와흑곰 실제 방 데이터 무변경', '')
    ok(AFTER_REVIEW == BEFORE_REVIEW, 'couple-review 방 데이터 무변경', '')
    ok(len(errors) == 0, 'JS 콘솔·페이지 오류 0건', errors[:3])

    br.close()

print('\n================ v68 결과: 통과 %d · 실패 %d ================' % (passes[0], len(fails)))
if fails:
    print('실패 목록:')
    for f in fails:
        print(' -', f)
