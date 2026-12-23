# -*- coding: utf-8 -*-
"""v74 「🎲 커플 부루마불」 💬 실시간 부루마불 톡 + 이모티콘 점검 — 실브라우저 · 실제 Supabase Realtime.

  A. 혼자 테스트(solo-) 390×844
     · 보드 아래 💬 톡 바 + 원탭 리액션 3개(😂 ❤️ 😱) · 상단 헤더 💬 톡 버튼
     · 💬 톡 시트 — 이모티콘 탭 3개(🐻🐰 커플 12 · 😊 기본 24 · ⚡ 리액션 12) · 리액션 문구 칩 10개 · 입력창
     · 커플 스티커 원탭 전송 → 누적 목록 + 말풍선 토스트(보낸 사람 이름) → 3초 뒤 사라짐
     · 자유 입력 톡(Enter)·문구 칩·리액션 이모지·시트 닫고 하단 리액션 원탭 → 모두 토스트 + 목록 누적
     · 시트를 열고 닫아도 보드·주사위 위치·크기가 그대로(레이아웃 안 밀림) · 가로 넘침 0 · JS 오류 0
  B. 혼자 테스트 320×568 — 좁은 화면에서도 톡 시트·스티커 판·톡 바 가로 넘침 0
  C. 2폰 실시간 (임시 방 · me=a 유진 / me=b 은지) — 같은 bluemarble:${code} 채널의 'chat' 브로드캐스트
     · A 원탭 리액션 → B 말풍선 토스트 + 안 읽음 배지 1 + 톡 바 미리보기
     · B 톡 시트에서 스티커·입력 톡 전송 → A 토스트(이름·이모티콘)·목록 누적
     · A 문구 칩 → B 목록에 즉시 추가
     · 게임 중 DB 쓰기 0 (채팅은 브로드캐스트만) · 다른 방(토끼와흑곰·couple-review) 접근 0 · 테스트 방 정리

실행: python3 test/v74-bluemarble-chat-playwright.py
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
PORT = 8957
BASE = os.environ.get('CD_BASE', 'http://127.0.0.1:%d/index.html' % PORT)
SHOTS = '/workspace/tmp/v74shots'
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


def chat(pg):
    return pg.evaluate("() => window.__bmChat()")


def wait_until(fn, timeout=5000, step=70):
    end = time.time() + timeout / 1000.0
    while time.time() < end:
        v = fn()
        if v:
            return v
        time.sleep(step / 1000.0)
    return None


def rect(pg, sel):
    return pg.evaluate("""(s) => { const e = document.querySelector(s); if (!e) return null;
      const r = e.getBoundingClientRect(); return { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height) }; }""", sel)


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
    pg.click('#gameSwitch button[data-gm=\"bm\"]')
    pg.wait_for_timeout(600)


def enter_bm_room(pg, code, pin, me):
    pg.goto(BASE + '?room=' + code + '&pin=' + pin + '&me=' + me)
    pg.wait_for_selector('#views:not([hidden])', timeout=30000)
    pg.wait_for_timeout(2400)
    pg.evaluate("() => document.querySelector('#gameCard .mini-card.game').click()")
    pg.wait_for_timeout(800)
    pg.click('#gameSwitch button[data-gm=\"bm\"]')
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
    print('\nA. 혼자 테스트(solo-) 390×844 — 💬 부루마불 톡 · 이모티콘')
    ctx, pg = mk(390, 844, '[A]')
    enter_solo(pg)
    code_solo = pg.evaluate("() => localStorage.getItem('cd_room')")
    created.append(code_solo)
    ok(bool(code_solo) and code_solo.startswith('solo-'), '혼자 테스트 방(solo-)으로 입장', code_solo)
    ok(pg.is_visible('#bmOv'), '부루마불 오버레이 열림')
    pg.click('[data-bm-mode="local"]')
    wait_until(lambda: st(pg)['phase'] == 'play', 4000)
    s0 = st(pg)
    ok(s0['phase'] == 'play' and s0['mode'] == 'local', '한 폰 같이 하기 모드로 게임 시작', s0['mode'])
    pg.wait_for_timeout(400)

    print('\nA1. 톡 바 · 헤더 톡 버튼')
    ok(pg.is_visible('#bmChatBar') and pg.is_visible('#bmChatOpen'), '보드 아래 💬 톡 바가 보인다')
    ok(pg.locator('#bmChatBar .bm-chat-qk').count() == 3, '톡 바 오른쪽 원탭 리액션 3개(😂 ❤️ 😱)')
    ok(norm(pg.inner_text('#bmChatLast')) == '톡 · 이모티콘 보내기', '기본 안내 문구 「톡 · 이모티콘 보내기」', pg.inner_text('#bmChatLast'))
    ok(pg.is_visible('#bmChatBtn'), '상단 헤더에도 💬 톡 버튼이 있다')
    ok('톡방에 공유' in pg.inner_text('#bmShare'), '기존 「톡방에 공유」 단추는 그대로(이름만 📤 톡방에 공유)', pg.inner_text('#bmShare'))
    c0 = chat(pg)
    ok(c0['count'] == 0 and c0['sheet'] is False and c0['unread'] == 0, '처음에는 대화 0 · 시트 닫힘 · 안 읽음 0', c0)

    print('\nA2. 💬 톡 시트 — 탭 3개 · 스티커 12/24/12 · 문구 칩 10 · 입력창')
    r_board0 = rect(pg, '#bmBoard')
    r_roll0 = rect(pg, '#bmRoll')
    pg.click('#bmChatOpen')
    pg.wait_for_timeout(350)
    c1 = chat(pg)
    ok(c1['open'] and c1['sheet'], '💬 톡 바를 누르면 하단 톡 시트가 열린다', c1)
    ok(pg.evaluate("() => document.getElementById('app').scrollTop") == 0 and pg.evaluate("() => document.documentElement.scrollTop") == 0,
       '톡 시트를 열어도 앱이 밀리지 않는다(#app·문서 스크롤 0)')
    ok(pg.evaluate("() => { const r = document.querySelector('.bm-ov .game-top').getBoundingClientRect(); return r.top >= 0 && r.height > 10; }"),
       '부루마불 헤더가 화면 위로 잘리지 않는다')
    ok(c1['tabs'] == 3, '이모티콘 탭 3개(🐻🐰 커플 · 😊 기본 · ⚡ 리액션)', c1['tabs'])
    ok(c1['chips'] == 10, '짧은 리액션 문구 칩 10개', c1['chips'])
    ok(c1['sticks'] == 12, '🐻🐰 커플 스티커 12종(기본 탭)', c1['sticks'])
    tabs_txt = norm(pg.inner_text('#bmChatTabs'))
    ok('커플 12' in tabs_txt and '기본 24' in tabs_txt and '리액션' in tabs_txt, '탭 이름 — 커플 12 · 기본 24 · 리액션', tabs_txt)
    ok(pg.locator('#bmChatSticks .bm-cs-stick svg').count() == 12, '커플 스티커 12개가 SVG 로 그려졌다')
    pg.screenshot(path=SHOTS + '/390-a-chat-sheet-couple.png')
    pg.click('#bmChatTabs [data-bm-chattab="basic"]')
    pg.wait_for_timeout(250)
    ok(chat(pg)['sticks'] == 24 and pg.locator('#bmChatSticks .bm-cs-stick svg').count() == 24, '😊 기본 탭 — 이모티콘 24종 SVG', chat(pg)['sticks'])
    pg.click('#bmChatTabs [data-bm-chattab="emoji"]')
    pg.wait_for_timeout(250)
    ok(chat(pg)['sticks'] == 12 and pg.locator('#bmChatSticks .bm-cs-emoji').count() == 12, '⚡ 리액션 탭 — 이모지 12개(😂😱😡💸🔥❤️ 등)', chat(pg)['sticks'])
    pg.click('#bmChatTabs [data-bm-chattab="couple"]')
    pg.wait_for_timeout(250)

    print('\nA3. 스티커 원탭 → 말풍선 토스트 + 누적 목록 (혼자서도)')
    pg.click('#bmChatSticks [data-bm-chatst="cb_bear_love"]')
    pg.wait_for_timeout(350)
    c2 = chat(pg)
    ok(c2['count'] == 1 and c2['list'][0]['kind'] == 'sticker' and c2['list'][0]['sid'] == 'cb_bear_love',
       '커플 스티커 「🐻 사랑해」를 원탭으로 보냈다', c2['list'])
    ok(c2['toast']['on'] and c2['toast']['sticker'], '보드 위 말풍선 토스트가 스티커로 떴다', c2['toast'])
    ok('테스터' in c2['toast']['who'], '토스트에 보낸 사람 이름(테스터)이 표시된다', c2['toast'])
    ok('이모티콘' in c2['bar'], '톡 바 미리보기에 「이모티콘」 이 반영된다', c2['bar'])
    pg.screenshot(path=SHOTS + '/390-a-toast-sticker.png')
    ok(pg.locator('#bmChatList .bm-cmsg').count() == 1 and pg.locator('#bmChatList .cm-bub.sticker svg').count() == 1,
       '톡 목록에 스티커 말풍선이 누적됐다')

    print('\nA4. 자유 입력 톡(Enter) · 문구 칩 · 리액션 이모지')
    CH = 'ㅋㅋㅋ 나 지금 부루마블 하는 중!'
    pg.fill('#bmChatInput', CH)
    pg.press('#bmChatInput', 'Enter')
    pg.wait_for_timeout(350)
    c3 = chat(pg)
    ok(c3['count'] == 2 and c3['list'][1]['kind'] == 'text' and c3['list'][1]['text'] == CH, '입력창에 쓰고 Enter 로 톡 전송', c3['list'][-1])
    ok(pg.evaluate("() => document.getElementById('bmChatInput').value") == '', '전송 후 입력창이 비워진다')
    wait_until(lambda: CH in chat(pg)['toast']['text'], 6000)
    ok(CH in chat(pg)['toast']['text'] and chat(pg)['toast']['on'], '보낸 톡이 말풍선 토스트로 떴다', chat(pg)['toast'])
    pg.click('#bmChatQuick [data-bm-chatqk="파산 위기 😱"]')
    pg.wait_for_timeout(300)
    c4 = chat(pg)
    ok(c4['count'] == 3 and c4['list'][2]['text'] == '파산 위기 😱', '문구 칩 「파산 위기 😱」 원탭 전송', c4['list'][-1])
    pg.click('#bmChatTabs [data-bm-chattab="emoji"]')
    pg.wait_for_timeout(200)
    pg.click('#bmChatSticks [data-bm-chatemj="😂"]')
    pg.wait_for_timeout(300)
    c5 = chat(pg)
    ok(c5['count'] == 4 and c5['list'][3]['text'] == '😂', '리액션 이모지 😂 원탭 전송', c5['list'][-1])
    pg.screenshot(path=SHOTS + '/390-a-chat-list.png')

    print('\nA5. 보낸 말풍선 토스트가 몇 초 뒤 사라진다')
    # 큐에 쌓인 토스트(4건 × 2.2초)가 모두 차례로 사라진 뒤를 기다린다
    gone = wait_until(lambda: pg.evaluate("() => { const t = document.getElementById('bmChatToast'); return t.className.indexOf('bm-chat-toast') >= 0 && t.className.indexOf('on') < 0 && t.innerHTML === ''; }"), 18000)
    pg.wait_for_timeout(500)
    ok(bool(gone) and not chat(pg)['toast']['on'], '말풍선 토스트가 잠시 뒤 자동으로 사라진다', chat(pg)['toast'])
    ok(chat(pg)['count'] == 4 and pg.locator('#bmChatList .bm-cmsg').count() == 4, '사라진 뒤에도 톡 목록에는 4건이 그대로 남아 있다')

    print('\nA6. 시트 닫기 → 하단 리액션 원탭 → 다시 토스트 · 보내기 버튼')
    pg.click('#bmChatClose')
    pg.wait_for_timeout(300)
    ok(not chat(pg)['open'] and pg.is_hidden('#bmChat'), '✕ 를 누르면 톡 시트가 닫힌다')
    r_board1 = rect(pg, '#bmBoard'); r_roll1 = rect(pg, '#bmRoll')
    ok(r_board0 == r_board1 and r_roll0 == r_roll1, '톡 시트를 열고 닫아도 보드·주사위 위치·크기가 그대로', (r_board0, r_board1, r_roll0, r_roll1))
    pg.click('#bmChatBar [data-bm-chatqk="❤️"]')
    pg.wait_for_timeout(350)
    c6 = chat(pg)
    ok(c6['count'] == 5 and c6['list'][4]['text'] == '❤️', '시트를 닫고 하단 ❤️ 리액션을 원탭으로 전송', c6['list'][-1])
    wait_until(lambda: '❤️' in chat(pg)['toast']['text'], 12000)
    ok(chat(pg)['toast']['on'] and '❤️' in chat(pg)['toast']['text'], '하단 리액션도 말풍선 토스트로 뜬다', chat(pg)['toast'])
    ok(c6['unread'] == 0, '내가 보낸 톡은 안 읽음 0', c6['unread'])
    ok('❤️' in c6['bar'], '톡 바 미리보기에 마지막 톡이 보인다', c6['bar'])
    pg.screenshot(path=SHOTS + '/390-a-toast-text-bar.png')
    pg.click('#bmChatOpen')
    pg.wait_for_timeout(300)
    pg.fill('#bmChatInput', '버튼으로 보내기')
    pg.click('#bmChatSend')
    pg.wait_for_timeout(300)
    c7 = chat(pg)
    ok(c7['count'] == 6 and c7['list'][5]['text'] == '버튼으로 보내기', '「보내기」 버튼으로도 전송된다', c7['list'][-1])
    bad, r = overflow(pg, ['bmOv', 'bmBody', 'bmBoard', 'bmChat', 'bmChatList', 'bmChatSticks', 'bmChatTabs'])
    ok(not bad, '390px 톡 시트 열림 상태 가로 넘침 0', r)
    qk_ok = pg.evaluate("() => { const q = document.getElementById('bmChatQuick'); return getComputedStyle(q).overflowX === 'auto' && q.scrollHeight <= q.clientHeight + 1; }")
    ok(qk_ok, '390px 문구 칩 줄은 가로 스크롤 띠(세로 넘침 0)', True)
    ok(pg.evaluate("() => { const l = document.getElementById('bmChatList'); return l.scrollWidth <= l.clientWidth + 1; }"), '톡 목록 가로 넘침 0')
    pg.click('#bmChatClose')
    pg.wait_for_timeout(250)
    bad, r = overflow(pg)
    ok(not bad, '390px 톡 시트 닫힘 상태 가로 넘침 0', r)
    pg.screenshot(path=SHOTS + '/390-a-play-full.png')

    print('\nA7. 상단 헤더 💬 톡 버튼으로도 열린다 · 새 게임을 시작하면 톡이 새로 시작')
    pg.click('#bmChatBtn')
    pg.wait_for_timeout(300)
    ok(chat(pg)['open'] and chat(pg)['sheet'], '헤더 💬 톡 버튼으로 톡 시트가 열린다')
    pg.click('#bmChatClose')
    pg.wait_for_timeout(200)
    ok(pg.evaluate("() => !document.getElementById('bmChatInput').matches(':focus')"), '시트를 닫으면 입력창 포커스도 풀린다')

    # 새 게임 → 톡 초기화 확인
    pg.evaluate("() => window.__bmChat()")
    pg.click('#bmChatOpen'); pg.wait_for_timeout(200); pg.click('#bmChatClose'); pg.wait_for_timeout(150)
    pg.click('#bmQuit')
    pg.wait_for_timeout(300)
    pick = pg.evaluate("() => { const b = document.querySelector('#bmModal [data-bm-pick=\"0\"]'); if (b) { b.click(); return true; } return false; }")
    pg.wait_for_timeout(500)
    ok(pick and st(pg)['phase'] == 'setup' and chat(pg)['count'] == 0, '그만두기 → 모드 선택으로 돌아가면 부루마불 톡도 비워진다', (pick, st(pg)['phase'], chat(pg)['count']))
    ctx.close()

    # ════════════════════════════════════════════════════════════════════
    print('\nB. 320×568 좁은 화면 — 톡 바 · 톡 시트 · 스티커 판 가로 넘침 0')
    ctx2, pg2 = mk(320, 568, '[B320]')
    enter_solo(pg2)
    code_solo2 = pg2.evaluate("() => localStorage.getItem('cd_room')")
    created.append(code_solo2)
    pg2.click('[data-bm-mode="local"]')
    wait_until(lambda: st(pg2)['phase'] == 'play', 4000)
    pg2.wait_for_timeout(400)
    bad, r = overflow(pg2)
    ok(not bad, '320px 게임 화면(톡 바 포함) 가로 넘침 0', r)
    pg2.screenshot(path=SHOTS + '/320-b-play.png')
    pg2.click('#bmChatOpen')
    pg2.wait_for_timeout(350)
    c = chat(pg2)
    ok(c['open'] and c['sheet'] and c['sticks'] == 12 and c['chips'] == 10, '320px 에서도 톡 시트 · 스티커 12 · 칩 10', c)
    bad, r = overflow(pg2, ['bmOv', 'bmBody', 'bmBoard', 'bmChat', 'bmChatList', 'bmChatSticks', 'bmChatTabs'])
    ok(not bad, '320px 톡 시트 열림 가로 넘침 0', r)
    wide = pg2.evaluate("""() => { const o = {};
      ['bmChatList', 'bmChatTabs', 'bmChatQuick', 'bmChatSticks'].forEach(k => { const e = document.getElementById(k); if (e) o[k] = [e.scrollWidth - e.clientWidth, e.scrollHeight - e.clientHeight, getComputedStyle(e).overflowX, getComputedStyle(e).overflowY]; });
      return o; }""")
    ok((wide.get('bmChatTabs') or [0])[0] <= 1 and (wide.get('bmChatList') or [0])[0] <= 1 and (wide.get('bmChatSticks') or [0])[0] <= 1,
       '320px 탭·목록·스티커 판 가로 스크롤 0', wide)
    ok(wide['bmChatQuick'][2] == 'auto' and wide['bmChatQuick'][1] <= 1, '320px 문구 칩 줄은 가로 스크롤 전용(세로 넘침 0)', wide['bmChatQuick'])
    pg2.screenshot(path=SHOTS + '/320-b-chat-sheet.png')
    pg2.click('#bmChatSticks [data-bm-chatst="cb_rab_best"]')
    pg2.wait_for_timeout(350)
    ok(chat(pg2)['count'] == 1 and chat(pg2)['toast']['on'] and chat(pg2)['toast']['sticker'], '320px 스티커 전송 + 토스트', chat(pg2)['toast'])
    tw = pg2.evaluate("() => { const c = document.querySelector('#bmChatToast .ct-card'); if (!c) return null; const r = c.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.right), innerWidth]; }")
    ok(bool(tw) and tw[0] >= 0 and tw[1] <= tw[2], '320px 토스트 말풍선이 화면 밖으로 넘치지 않는다', tw)
    pg2.screenshot(path=SHOTS + '/320-b-toast-sticker.png')
    pg2.click('#bmChatClose'); pg2.wait_for_timeout(200)
    pg2.click('#bmChatOpen'); pg2.wait_for_timeout(250)
    pg2.fill('#bmChatInput', '320에서도 짧은 톡 잘 보여?')
    pg2.press('#bmChatInput', 'Enter')
    pg2.wait_for_timeout(300)
    ok(chat(pg2)['count'] == 2 and chat(pg2)['list'][1]['text'] == '320에서도 짧은 톡 잘 보여?', '320px 입력 톡 전송', chat(pg2)['list'][-1])
    # 아이폰 키보드가 올라온 상태(body.kb-open.bm-kb)를 흔내 내어 이모티콘 판이 접히고 시트가 앱 높이 안에 드는지 본다
    kbchk = pg2.evaluate("""() => { document.body.classList.add('kb-open', 'bm-kb');
      const q = getComputedStyle(document.getElementById('bmChatQuick')).display;
      const t = getComputedStyle(document.getElementById('bmChatTabs')).display;
      const s = getComputedStyle(document.getElementById('bmChatSticks')).display;
      const sheet = document.querySelector('.bm-chat-sheet').getBoundingClientRect();
      const inrow = document.querySelector('.bm-cs-inrow').getBoundingClientRect();
      document.body.classList.remove('kb-open', 'bm-kb');
      return { q, t, s, sheetH: Math.round(sheet.height), inrowBottom: Math.round(inrow.bottom), vh: innerHeight }; }""")
    ok(kbchk['q'] == 'none' and kbchk['t'] == 'none' and kbchk['s'] == 'none', '키보드가 올라오면(관리 클래스) 문구 칩·탭·이모티콘 판을 접어 최근 대화 + 입력줄만 남긴다', kbchk)
    ok(kbchk['inrowBottom'] <= kbchk['vh'] + 1, '키보드 상태에서도 입력줄이 화면 안에 있다', kbchk)
    pg2.click('#bmChatClose')
    ctx2.close()

    # ════════════════════════════════════════════════════════════════════
    print('\nC. 2폰 실시간 — 임시 방에서 me=a 유진 / me=b 은지')
    code = make_room('bm74', '7743', '유진 🐻', '은지 🐰')
    print('  임시 방:', code)
    ctxA, A = mk(390, 844, '[A]')
    ctxB, B = mk(390, 844, '[B]')
    enter_bm_room(A, code, '7743', 'a')
    enter_bm_room(B, code, '7743', 'b')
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
    ok(st(A)['mode'] == 'online' and st(B)['mode'] == 'online', '온라인 대전 모드')
    pg_w0 = len(writes)

    print('\nC1. 유진 원탭 리액션 😂 → 은지 화면에 말풍선 토스트 + 안 읽음 배지 + 톡 바 미리보기')
    A.click('#bmChatBar [data-bm-chatqk="😂"]')
    got = wait_until(lambda: chat(B)['count'] == 1 and chat(B)['list'][0]['text'] == '😂' and chat(B)['toast']['on'], 5000)
    ok(bool(got), '은지 폰에 유진의 😂 가 실시간으로 도착 + 말풍선 토스트', chat(B))
    cB = chat(B)
    ok(cB['unread'] == 1, '시트를 안 열었으니 안 읽음 1', cB['unread'])
    ok('유진' in chat(B)['bar'] and '😂' in chat(B)['bar'], '은지 톡 바 미리보기에 「🐻 유진: 😂」', chat(B)['bar'])
    ok('유진' in cB['toast']['who'] and '🐻' in cB['toast']['who'], '말풍선 토스트에 보낸 사람 「🐻 유진」', cB['toast'])
    ok(chat(A)['count'] == 1 and chat(A)['toast']['on'] and chat(A)['unread'] == 0, '유진 폰에도 토스트가 뜬다 · 안 읽음 0', chat(A))
    ok(B.is_visible('#bmChatBadge') and norm(B.inner_text('#bmChatBadge')) == '1', '은지 헤더 💬 톡 배지에 1', B.inner_text('#bmChatBadge'))
    ok(B.is_visible('#bmChatUnread') and norm(B.inner_text('#bmChatUnread')) == '1', '은지 톡 바 안 읽음 배지 1', B.inner_text('#bmChatUnread'))
    B.screenshot(path=SHOTS + '/390-c-b-toast-emoji.png')

    print('\nC2. 은지 톡 시트에서 스티커 · 입력 톡 → 유진 화면에 실시간 토스트 + 목록')
    B.click('#bmChatOpen')
    B.wait_for_timeout(300)
    ok(chat(B)['open'] and chat(B)['unread'] == 0 and chat(B)['count'] == 1, '은지가 톡 시트를 열면 안 읽음 0 · 😂 가 목록에 있다', chat(B))
    ok(norm(B.inner_text('#bmChatList')).find('유진') >= 0, '은지 톡 목록에 보낸 사람 이름 ①', B.inner_text('#bmChatList')[:80])
    B.click('#bmChatTabs [data-bm-chattab="couple"]')
    B.wait_for_timeout(200)
    B.click('#bmChatSticks [data-bm-chatst="cb_rab_best"]')
    got = wait_until(lambda: chat(A)['count'] == 2 and chat(A)['list'][1]['kind'] == 'sticker' and chat(A)['toast']['sticker'], 5000)
    ok(bool(got), '은지 🐰 스티커 「최고」가 유진 폰에 실시간 토스트(스티커)로 도착', chat(A)['list'])
    ok('은지' in chat(A)['toast']['who'] and '🐰' in chat(A)['toast']['who'], '유진 화면 토스트에 「🐰 은지」', chat(A)['toast'])
    ok(chat(A)['unread'] == 1, '유진도 시트를 닫고 있어 안 읽음 1', chat(A)['unread'])
    B.screenshot(path=SHOTS + '/390-c-b-sheet.png')
    TX = 'ㅋㅋㅋ 유진아 통행료 준비해~'
    B.fill('#bmChatInput', TX)
    B.press('#bmChatInput', 'Enter')
    got = wait_until(lambda: chat(A)['count'] == 3 and chat(A)['list'][2]['text'] == TX, 5000)
    ok(bool(got), '은지가 입력한 톡이 유진 폰에 실시간으로 도착', chat(A)['list'])
    wait_until(lambda: chat(A)['toast']['on'] and TX in chat(A)['toast']['text'], 9000)
    ok(TX in chat(A)['toast']['text'], '유진 화면 말풍선 토스트에 은지의 톡 내용이 그대로', chat(A)['toast'])
    ok(chat(A)['unread'] == 2, '유진 안 읽음 2(스티커 + 톡)', chat(A)['unread'])

    print('\nC3. 유진이 톡 시트를 열고 문구 칩 → 은지 목록에 즉시 추가')
    A.click('#bmChatOpen')
    A.wait_for_timeout(300)
    ok(chat(A)['open'] and chat(A)['unread'] == 0 and chat(A)['count'] == 3, '유진이 시트를 열면 안 읽음 0 · 은지의 3건이 보인다', chat(A))
    atxt = norm(A.inner_text('#bmChatList'))
    ok('은지' in atxt and TX in atxt, '유진 톡 목록에 은지의 이름과 톡이 보인다', atxt[:120])
    ok(A.locator('#bmChatList .cm-bub.sticker svg').count() == 1, '은지가 보낸 스티커도 유진 목록에 그려졌다')
    A.click('#bmChatQuick [data-bm-chatqk="좋아!"]')
    got = wait_until(lambda: chat(B)['count'] == 4 and chat(B)['list'][3]['text'] == '좋아!', 5000)
    ok(bool(got), '유진 「좋아!」 칩이 은지 목록에 즉시 추가됐다', chat(B)['list'])
    ok(chat(B)['open'] and chat(B)['unread'] == 0, '은지 시트가 열려 있어 안 읽음은 0 그대로', chat(B)['unread'])
    A.screenshot(path=SHOTS + '/390-c-a-sheet.png')

    print('\nC4. 은지 폰 새로고침 후 재입장 — 최근 부루마불 톡도 chat_log 로 이어서 보인다')
    A.click('#bmChatClose'); B.click('#bmChatClose')
    B.wait_for_timeout(200)
    B.goto(BASE + '?room=' + code + '&pin=7743&me=b')
    B.wait_for_selector('#views:not([hidden])', timeout=30000)
    B.wait_for_timeout(2400)
    B.evaluate("() => document.querySelector('#gameCard .mini-card.game').click()")
    B.wait_for_timeout(800)
    B.click('#gameSwitch button[data-gm=\"bm\"]')
    B.wait_for_timeout(600)
    ok(B.is_visible('#bmOv') and chat(B)['count'] == 0, '새로고침 직후에는 부루마불 톡 목록이 비어 있다(메모리만)')
    B.click('[data-bm-mode="online"]')
    got = wait_until(lambda: st(B)['phase'] == 'play' and st(B)['gid'] == st(A)['gid'] and chat(B)['count'] >= 4, 8000)
    ok(bool(got), '재입장하면 상대가 보낸 최근 톡이 자동으로 채워진다', (st(B)['phase'], st(B)['gid'], chat(B)['count']))
    bt = norm(B.inner_text('#bmChatList')) if chat(B)['open'] else norm(B.evaluate("() => document.getElementById('bmChatList').innerText"))
    ok(chat(B)['count'] == 4 and TX in bt and '좋아!' in bt, '이어서 보기 — 은지의 톡·유진의 「좋아!」까지 4건이 그대로', chat(B)['list'])
    ok(st(B)['gid'] == st(A)['gid'], '게임 상태도 같은 판(gid)으로 이어졌다')

    print('\nC5. 톡은 브로드캐스트만 — DB 쓰기 0 · 다른 방 접근 0 · JS 오류 0')
    chat_writes = [w for w in writes[pg_w0:] if '/couple_' in w['u']]
    ok(len(chat_writes) == 0, '부루마불 톡 주고받기 중 DB 쓰기 0건 (Supabase Realtime 브로드캐스트만)', chat_writes[:3])
    ok(len([w for w in writes[pg_w0:]]) == 0, '온라인 게임·톡 구간 DB 쓰기 전체 0건', writes[pg_w0:][:3])
    ok(not any(('토끼와흑곰' in r['u'] or 'couple-review' in r['u'] or '토끼와흑곰' in r['b'] or 'couple-review' in r['b']) for r in reqs),
       '유진님·은지님 실제 방(토끼와흑곰)·couple-review 접근 0건')
    badA, rA = overflow(A, ['bmOv', 'bmBody', 'bmBoard', 'bmChat', 'bmChatList', 'bmChatSticks', 'bmChatTabs'])
    badB, rB = overflow(B, ['bmOv', 'bmBody', 'bmBoard', 'bmChat', 'bmChatList', 'bmChatSticks', 'bmChatTabs'])
    ok(not badA and not badB, '390px 두 폰 가로 넘침 0(톡 시트 닫힘·열림)', (rA, rB))
    ctxA.close(); ctxB.close()

    ok(len(errors) == 0, 'JS 콘솔 오류 0건', errors[:5])
    br.close()

print('\nD. 격리 확인')
AFTER_MAIN = snapshot_room('토끼와흑곰')
AFTER_REVIEW = snapshot_room('couple-review')
ok(BEFORE_MAIN == AFTER_MAIN, '유진님·은지님 실제 방(토끼와흑곰) 데이터 변화 0')
ok(BEFORE_REVIEW == AFTER_REVIEW, '심사용 방(couple-review) 데이터 변화 0')

print('\n검사 통과 %d · 실패 %d' % (passes[0], len(fails)))
for f in fails:
    print('  ❌', f)
print('스크린샷:', SHOTS)
raise SystemExit(1 if fails else 0)
