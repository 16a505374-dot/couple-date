# -*- coding: utf-8 -*-
"""v76 「토끼와 흑곰」 실브라우저(Playwright) 점검 — 실제 Supabase · 임시 테스트 방.

  A. 390×844 — 🗺️ 지도×사진·일기 연결 · 📚 여행 앨범 · ✨ 부루마불 찬스 카드 · 📅 흑곰팡 주간 미션
     A1. 📚 피드 「여행 앨범」 버튼 → 사진 3장 한 번에 고르기 → 앨범 시트(미리보기 3 · 제목·날짜·지역·코멘트)
         · 제목에 「경주」를 쓰면 📍 지역을 자동으로 골라 준다 → 한 번에 올리기
         · 피드에 앨범 카드 1장(격자 3장 · 제목 · 3장 · 📍 경주) · DB(couple_feed) album_id·album_title·city_id·created_at
     A2. 앨범 사진 크게 보기 — ‹ › 좌우 넘기기(1/3 → 2/3) · ♥ 좋아요 · 📍 지역 고르기(검색 → 안동 → 경주)
     A3. 교환일기 — 글에 「안동 하회마을」 → 📍 안동 배지(글 추정) · 지역을 직접 고른 일기 → DB city_id
     A4. 🗺️ 지도에서 경주를 누르면 — 이 지역의 사진 3장(앨범 · 📚 배지) + 일기 2편(글 추정 · 직접 연결)이 모인다
         · 일기 펼쳐 보기 → ← 경주로 돌아오기 · 사진 크게 보기 · 다녀온 도시 칩에 📸5
         · 안동을 누르면 일기 1편(글 추정) · 처음 누르는 부산은 방문 처리 뒤 직접 연결한 일기 1편
     A5. 🎲 부루마불 — 11번 칸 ✨ 찬스 · 찬스 덱 23장(행운 8·불운 6·이동 6·보너스 3) · 황금열쇠 24장
         · 행운 카드 → 확인 → 자금 +15만원 · 보너스 카드 → 🪙 하트 코인 +5 · 이동 카드(to 14 KTX → 환승역 취소)
         · 이동 카드(to 7 → 🏝️ 무인도 skip 2) · 앞으로 5칸(11→16 전주 매입 팝업 → 안 사기) · 3번 황금열쇠 그대로 동작
     A6. 🐻 흑곰팡 주간 미션 — 실제 스왑 한 판(1수 · 3매치) → 판 1 · 블록 터뜨림 · 한 판 끝 기록
         · 목표 5개 달성 → 🎁 5 · [받기] 🪙 +15(한 번만) · 다른 보상 +20 · 닫기 · 주 지나면 초기화(새로고침)
     A7. 가로 넘침 0 · JS 콘솔 오류 0
  B. 320×568 — 앨범 카드·사진 크게 보기·지역 고르기·도시 상세(사진·일기)·주간 미션 시트·부루마불 보드 가로 넘침 0
  C. 다크 모드(prefers-color-scheme: dark) 390×844 — 같은 화면 동작 · 콘솔 오류 0 · 넘침 0
  D. 격리 확인 — 유진·은지 실제 방(토끼와흑곰)·심사용 방(couple-review) 데이터 변화 0 · 다른 방 접근 0

실행: python3 test/v76-playwright.py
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
PORT = 8966
BASE = os.environ.get('CD_BASE', 'http://127.0.0.1:%d/index.html' % PORT)
SHOTS = '/workspace/tmp/v76shots'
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

IMG1 = os.path.join(ROOT, 'assets', 'tile-0.png')
IMG2 = os.path.join(ROOT, 'assets', 'tile-1.png')
IMG3 = os.path.join(ROOT, 'assets', 'tile-2.png')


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


def _i32(x):
    x &= 0xFFFFFFFF
    return x - 0x100000000 if x & 0x80000000 else x


def safe_room_key(code):
    """app.js safeRoomKey() 와 같은 해시 — 사진 저장 경로 접두어 r_xxxxxxxx"""
    h = 0
    for ch in str(code or 'room'):
        h = _i32(_i32((h << 5) - h) + ord(ch))
    return 'r_' + format(abs(h), 'x').rjust(8, '0')


def storage_list(prefix):
    req = urllib.request.Request(SB + '/storage/v1/object/list/couple-photos',
                                 data=json.dumps({'prefix': prefix, 'limit': 100, 'offset': 0}).encode(),
                                 method='POST', headers=HDR)
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return json.loads(r.read() or b'[]') or []
    except Exception:
        return []


def storage_remove(paths):
    if not paths:
        return
    req = urllib.request.Request(SB + '/storage/v1/object/couple-photos',
                                 data=json.dumps({'prefixes': paths}).encode(), method='DELETE', headers=HDR)
    try:
        urllib.request.urlopen(req, timeout=25).read()
    except Exception as e:
        print('  (storage 정리 실패: %s)' % e)


def destroy_room(code):
    try:
        rows = rest('/couple_feed?select=photo_url&room_code=eq.' + urllib.parse.quote(code)) or []
        paths = []
        for r in rows:
            u = r.get('photo_url') or ''
            i = u.find('/couple-photos/')
            if i >= 0:
                paths.append(urllib.parse.unquote(u[i + len('/couple-photos/'):].split('?')[0]))
        storage_remove(paths)
        rk = safe_room_key(code)
        for obj in storage_list(rk + '/'):
            nm = obj.get('name')
            if nm:
                storage_remove([rk + '/' + nm])
    except Exception as e:
        print('  (storage 목록 실패: %s)' % e)
    for tbl in TABLES:
        try:
            rest('/' + tbl + '?room_code=eq.' + urllib.parse.quote(code), method='DELETE')
        except Exception as e:
            print('  (정리 실패 %s: %s)' % (tbl, e))


@atexit.register
def _cleanup():
    for c in list(created):
        destroy_room(c)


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


def wait_until(fn, timeout=6000, step=80):
    end = time.time() + timeout / 1000.0
    while time.time() < end:
        v = fn()
        if v:
            return v
        time.sleep(step / 1000.0)
    return None


def st(pg):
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
        pg.wait_for_timeout(80)
    return None


def click_pick(pg, idx=0):
    pg.evaluate("(i) => { const b = [...document.querySelectorAll('#bmModal [data-bm-pick]')].find(x => x.getAttribute('data-bm-pick') === String(i)); if (b) b.click(); }", idx)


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


def overflow(pg, ids=('#app',)):
    r = pg.evaluate("""(ids) => { const g = id => { const e = document.getElementById(id.replace('#', '')); return e ? [e.scrollWidth, e.clientWidth] : null; };
      const o = { doc: document.documentElement.scrollWidth - innerWidth };
      ids.forEach(k => { o[k] = g(k); });
      return o; }""", list(ids))
    bad = r['doc'] > 1
    for k in ids:
        if r.get(k) and r[k][0] > r[k][1] + 1:
            bad = True
    return bad, r


def box_of(pg, sel):
    return pg.evaluate("""(s) => { const e = document.querySelector(s); if (!e) return null; const b = e.getBoundingClientRect();
      return { x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height), r: Math.round(b.right), b: Math.round(b.bottom) }; }""", sel)


def enter_room(pg, code, pin, me='a'):
    pg.goto(BASE + '?room=' + code + '&pin=' + pin + '&me=' + me)
    pg.wait_for_selector('#views:not([hidden])', timeout=30000)
    pg.wait_for_timeout(2400)


def open_game(pg):
    pg.evaluate("() => document.querySelector('#gameCard .mini-card.game').click()")
    pg.wait_for_timeout(700)


def goto_tab(pg, tab):
    pg.click('#nav button[data-tab="%s"]' % tab)
    pg.wait_for_timeout(450)


def click_city(pg, city_id):
    pt = pg.evaluate("""(id) => {
      const g = document.querySelector('#koreaSvg .city[data-id="' + id + '"] .hit');
      if (!g) return null;
      const b = g.getBoundingClientRect();
      return { x: b.x + b.width / 2, y: b.y + b.height / 2 };
    }""", city_id)
    pg.mouse.click(pt['x'], pt['y'])


def sheet_on(pg):
    return pg.evaluate("() => document.getElementById('sheet').classList.contains('on')")


def close_sheet(pg):
    pg.click('#sheetClose')
    pg.wait_for_timeout(300)


BEFORE_MAIN = snapshot_room('토끼와흑곰')
BEFORE_REVIEW = snapshot_room('couple-review')

errors = []
reqs = []
writes = []

with sync_playwright() as p:
    br = p.chromium.launch(args=['--disable-dev-shm-usage', '--mute-audio'])

    def mk(w=390, h=844, tag='', scheme='light'):
        ctx = br.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2,
                             is_mobile=True, has_touch=True, service_workers='block', color_scheme=scheme)
        pg = ctx.new_page()

        def _on_req(r):
            u = r.url
            if 'supabase.co/rest/v1' in u or 'supabase.co/storage/v1' in u:
                reqs.append({'m': r.method, 'u': u, 'b': r.post_data or ''})
                if r.method in ('POST', 'PATCH', 'PUT', 'DELETE'):
                    writes.append({'m': r.method, 'u': u, 'b': r.post_data or ''})
        pg.on('request', _on_req)
        pg.on('console', lambda m: errors.append(tag + ' console: ' + m.text) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: errors.append(tag + ' pageerror: ' + str(e)))
        return ctx, pg

    # ── 방 준비 ───────────────────────────────────────────────────────────
    code = make_room('v76', '7631', '유진 🐻', '은지 🐰')
    print('v76 임시 방:', code)
    # 지도: 경주(다녀온 날 12-20) · 안동 다녀옴 · 부산 아직 안 감
    rest('/couple_map', 'POST', [
        {'room_code': code, 'city_id': 'gyeongju', 'city_name': '경주', 'visited': True, 'memo': '첨성대', 'visited_at': '2026-12-20'},
        {'room_code': code, 'city_id': 'andong', 'city_name': '안동', 'visited': True, 'memo': '', 'visited_at': ''},
        {'room_code': code, 'city_id': 'busan', 'city_name': '부산', 'visited': False, 'memo': '', 'visited_at': ''}
    ], prefer='return=minimal')
    # 일기: 글에 「경주」만 있는 일기(직접 연결 없음) · 부산에 직접 연결한 일기(글에 지명 없음)
    rest('/couple_diaries', 'POST', [
        {'room_code': code, 'sender': 'a', 'entry_date': '2026-12-20', 'end_date': '', 'mood': '🥰', 'weather': '☀️',
         'title': '경주 첨성대 야경', 'body': '첨성대 야경이 정말 예뻤다. 경주 한옥마을에서 한복도 입었어요.', 'city_id': '', 'hearts': {}, 'comments': []},
        {'room_code': code, 'sender': 'b', 'entry_date': '2026-12-25', 'end_date': '', 'mood': '😊', 'weather': '⛅',
         'title': '바다 보러 간 날', 'body': '파도 소리가 좋았다. 손 꼭 잡고 걸었어.', 'city_id': 'busan', 'hearts': {}, 'comments': []}
    ], prefer='return=minimal')

    # ══════════════════════════════════════════════════════════════════════
    print('\nA. 390×844 — 📚 여행 앨범 · 🗺️ 지도×사진·일기 · ✨ 찬스 카드 · 📅 주간 미션')
    ctx, pg = mk(390, 844, '[A]')
    enter_room(pg, code, '7631', 'a')
    ok(pg.evaluate("() => !!window.__v76 && !!window.__wk"), '점검용 훅 __v76 · __wk 준비됨')
    ok(pg.evaluate("() => window.__v76.cityCount()") == 90, '지도 도시 90곳 그대로')

    print('\nA1. 📚 피드 「여행 앨범」 — 사진 3장 한 번에 올리기')
    goto_tab(pg, 'feed')
    ok(pg.is_visible('#btnNewAlbum'), '피드에 「📚 여행 앨범」 버튼 보임')
    ok(pg.is_visible('#btnNewPhoto'), '기존 「＋ 사진 올리기」 버튼 그대로')
    with pg.expect_file_chooser() as fc:
        pg.click('#btnNewAlbum')
    fc.value.set_files([IMG1, IMG2, IMG3])
    pg.wait_for_selector('.album-sheet', timeout=8000)
    ok(pg.locator('.album-sheet .alb-pick').count() == 3, '앨범 시트 — 고른 사진 미리보기 3장', pg.locator('.album-sheet .alb-pick').count())
    ok(pg.locator('#albumCity option').count() == 91, '📍 지역 고르기 — 90개 시·군 + 연결 안 함', pg.locator('#albumCity option').count())
    ok(pg.input_value('#albumDate') != '', '여행한 날 기본값 오늘', pg.input_value('#albumDate'))
    pg.screenshot(path=SHOTS + '/390-a1-album-sheet.png')
    pg.fill('#albumTitle', '경주 1박 2일')
    pg.wait_for_timeout(150)
    ok(pg.input_value('#albumCity') == 'gyeongju', '앨범 제목 「경주 1박 2일」 → 📍 지역을 경주로 자동 선택', pg.input_value('#albumCity'))
    hint = norm(pg.inner_text('.alb-city-hint'))
    ok('경주' in hint and pg.is_visible('.alb-city-hint'), '자동 선택 안내 한 줄 — 「글에서 「경주」을(를) 찾아 지역을 골랐어요」', hint)
    pg.fill('#albumCaption', '첨성대 야경이 최고였던 경주 여행 🌙')
    pg.fill('#albumDate', '2026-12-20')
    pg.screenshot(path=SHOTS + '/390-a1-album-filled.png')
    pg.click('.album-sheet .acts .ok')
    got = wait_until(lambda: pg.locator('.post.album .alb-ph').count() == 3 and not sheet_on(pg), 90000, 300)
    ok(bool(got), '📚 여행 앨범 3장 업로드 완료 — 피드에 앨범 카드(3장 격자)가 나타났다',
       (pg.locator('.post.album .alb-ph').count(), sheet_on(pg)))
    pg.wait_for_timeout(500)
    alb = pg.evaluate("""() => { const a = document.querySelector('.post.album');
      if (!a) return null;
      return { title: (a.querySelector('.alb-title') || {}).innerText || '', meta: (a.querySelector('.alb-meta') || {}).innerText || '',
               reg: (a.querySelector('.reg-chip') || {}).innerText || '', ph: a.querySelectorAll('.alb-ph').length,
               imgs: [...a.querySelectorAll('.alb-ph img')].map(i => i.getAttribute('src') || ''),
               cap: (a.querySelector('.cap') || {}).innerText || '', cls: a.className }; }""")
    ok(alb and alb['title'] == '📚 경주 1박 2일', '앨범 카드 제목 「📚 경주 1박 2일」', alb and alb['title'])
    ok(alb and alb['ph'] == 3 and alb['imgs'] and all('couple-photos' in i for i in alb['imgs']), '앨범 카드 — 사진 3장 격자(저장소 URL)', alb and alb['ph'])
    ok(alb and '3장' in alb['meta'] and '유진' in alb['meta'] and '12월 20일' in alb['meta'], '앨범 메타 「3장 · 유진 🐻 · 12월 20일」', alb and alb['meta'])
    ok(alb and alb['reg'] == '📍 경주', '앨범 배지 「📍 경주」', alb and alb['reg'])
    ok(alb and '첨성대 야경이 최고였던 경주 여행' in alb['cap'], '앨범 한 줄 코멘트', alb and alb['cap'])
    pg.screenshot(path=SHOTS + '/390-a1-feed-album.png')

    rows = rest('/couple_feed?select=*&room_code=eq.' + code + '&order=id.asc')
    ok(len(rows) == 3, 'DB couple_feed — 3행 저장', len(rows))
    ok(len(set(r.get('album_id') for r in rows)) == 1 and (rows[0].get('album_id') or '').startswith('alb'), '3행이 같은 album_id 로 묶였다', rows[0].get('album_id'))
    ok(all(r.get('album_title') == '경주 1박 2일' for r in rows), 'album_title = 「경주 1박 2일」')
    ok(all(r.get('city_id') == 'gyeongju' for r in rows), 'city_id = gyeongju (3행 모두)')
    ok(all(r.get('caption') == '첨성대 야경이 최고였던 경주 여행 🌙' for r in rows), 'caption 공통 저장')
    ok(all(str(r.get('created_at', ''))[:10] == '2026-12-19' or str(r.get('created_at', ''))[:10] == '2026-12-20' for r in rows),
       'created_at 이 고른 「여행한 날」(2026-12-20 낮)로 저장', [r.get('created_at') for r in rows])
    ok(all(r.get('room_code') == code and r.get('sender') == 'a' for r in rows), 'room_code·sender(a) 맞음')
    ok(len(set(r.get('photo_url') for r in rows)) == 3, '사진 URL 3개 서로 다름')
    albs = pg.evaluate("() => window.__v76.albums()")
    ok(len(albs) == 1 and albs[0]['n'] == 3 and albs[0]['title'] == '경주 1박 2일', '__v76.albums() — 앨범 1개 · 3장', albs)

    print('\nA2. 앨범 사진 크게 보기 — ‹ › 넘기기 · ♥ 좋아요 · 📍 지역 바꾸기')
    pg.locator('.post.album .alb-ph').nth(0).click()
    pg.wait_for_selector('.lightbox-sheet', timeout=6000)
    ok(norm(pg.inner_text('.lb-count')) == '1 / 3', '앨범 사진 넘기기 표시 「1 / 3」', pg.inner_text('.lb-count'))
    ok('📚 경주 1박 2일' in pg.inner_text('.lb-alb'), '사진 위 앨범 이름 「📚 경주 1박 2일」')
    ok(pg.evaluate("() => document.querySelector('.lb-prev').disabled") and not pg.evaluate("() => document.querySelector('.lb-next').disabled"),
       '첫 사진 — ‹ 잠김 · › 열림')
    ok(pg.inner_text('#lbCityBtn') == '📍 경주 ▾', '사진의 📍 지역 버튼 「📍 경주 ▾」', pg.inner_text('#lbCityBtn'))
    pg.screenshot(path=SHOTS + '/390-a2-lightbox-1.png')
    pg.click('.lb-next')
    pg.wait_for_timeout(300)
    ok(norm(pg.inner_text('.lb-count')) == '2 / 3', '› → 「2 / 3」', pg.inner_text('.lb-count'))
    pg.click('#lbLike')
    pg.wait_for_timeout(600)
    ok('♥ 1' in pg.inner_text('#lbLike'), '♥ 좋아요 → 「♥ 1」', pg.inner_text('#lbLike'))
    rows2 = rest('/couple_feed?select=id,likes&room_code=eq.' + code + '&order=id.asc')
    ok(rows2[1].get('likes') == ['a'], '좋아요가 DB(couple_feed.likes)에 저장', rows2[1].get('likes'))
    # 지역 바꾸기: 검색 → 안동 → 다시 경주
    pg.click('#lbCityBtn')
    pg.wait_for_selector('.city-pick-sheet', timeout=5000)
    ok(pg.locator('.cp-item').count() == 91, '📍 지역 고르기 시트 — 91개(연결 안 함 + 90개 시·군)', pg.locator('.cp-item').count())
    pg.fill('#cpSearch', '안동')
    pg.wait_for_timeout(200)
    vis = pg.evaluate("() => [...document.querySelectorAll('.cp-item')].filter(b => !b.hidden).map(b => b.textContent)")
    ok(vis == ['안동'], '검색 「안동」 → 안동 하나만 보인다', vis)
    pg.screenshot(path=SHOTS + '/390-a2-citypick.png')
    pg.click('.cp-item[data-cp="andong"]')
    pg.wait_for_selector('.lightbox-sheet', timeout=5000)
    pg.wait_for_timeout(300)
    ok(pg.inner_text('#lbCityBtn') == '📍 안동 ▾', '지역을 안동으로 바꾸면 사진 버튼 「📍 안동 ▾」', pg.inner_text('#lbCityBtn'))
    rows3 = rest('/couple_feed?select=id,city_id&room_code=eq.' + code + '&order=id.asc')
    ok(rows3[1].get('city_id') == 'andong', 'DB city_id = andong', rows3[1].get('city_id'))
    pg.click('#lbCityBtn')
    pg.wait_for_selector('.city-pick-sheet', timeout=5000)
    pg.fill('#cpSearch', '경주')
    pg.wait_for_timeout(200)
    pg.click('.cp-item[data-cp="gyeongju"]')
    pg.wait_for_selector('.lightbox-sheet', timeout=5000)
    pg.wait_for_timeout(300)
    ok(pg.inner_text('#lbCityBtn') == '📍 경주 ▾', '다시 경주로 되돌림', pg.inner_text('#lbCityBtn'))
    pg.click('.lb-acts .no')
    pg.wait_for_timeout(400)
    mem = pg.evaluate("() => window.__v76.cityMemories('gyeongju')")
    ok(len(mem['photos']) == 3, '__v76.cityMemories(경주) — 사진 3장', mem['photos'])
    ok(all(p['via'] == 'link' for p in mem['photos']), '사진 3장 모두 직접 연결(link)')

    print('\nA3. 교환일기 — 글 속 지명(안동) 배지 · 지역을 직접 고른 일기')
    goto_tab(pg, 'diary')
    pg.click('#dyDiaryWrite')
    pg.wait_for_selector('.diary-sheet', timeout=6000)
    pg.locator('.diary-sheet .f', has_text='제목').locator('input').fill('안동 하회마을 나들이')
    pg.locator('.diary-sheet .f', has_text='오늘의 이야기').locator('textarea').fill('하회마을에서 배를 타고 부용대까지 다녀왔다. 안동찜닭도 먹었다!')
    ok(pg.locator('#dyCity').count() == 1 and pg.input_value('#dyCity') == '', '교환일기 시트에 📍 여행 지역(선택) — 기본 연결 안 함')
    pg.click('.diary-sheet .acts .ok')
    wait_until(lambda: not sheet_on(pg), 6000, 80)
    dg = wait_until(lambda: pg.evaluate("""() => { const ns = [...document.querySelectorAll('#tabDiaryList .diary')];
        const n = ns.find(x => x.innerText.indexOf('안동 하회마을 나들이') >= 0);
        if (!n) return null;
        const chip = n.querySelector('.reg-chip');
        return { chip: chip ? chip.innerText : '', txt: n.innerText.slice(0, 80) }; }"""), 12000, 150)
    ok(dg and dg['chip'] == '📍 안동', '일기 카드에 글 추정 배지 「📍 안동」', dg and dg['chip'])
    drows = rest('/couple_diaries?select=id,title,city_id&room_code=eq.' + code + '&title=eq.' + urllib.parse.quote('안동 하회마을 나들이'))
    ok(len(drows) == 1 and (drows[0].get('city_id') or '') == '', '글 추정 일기는 city_id 를 비워 둔다(자동 연결)', drows)

    pg.click('#dyDiaryWrite')
    pg.wait_for_selector('.diary-sheet', timeout=6000)
    pg.locator('.diary-sheet .f', has_text='제목').locator('input').fill('우리의 경주 기록')
    pg.locator('.diary-sheet .f', has_text='오늘의 이야기').locator('textarea').fill('첫 경주 여행, 둘만의 추억을 남겼다.')
    pg.select_option('#dyCity', 'gyeongju')
    pg.screenshot(path=SHOTS + '/390-a3-diary-sheet.png')
    pg.click('.diary-sheet .acts .ok')
    wait_until(lambda: not sheet_on(pg), 6000, 80)
    dg2 = wait_until(lambda: pg.evaluate("""() => { const ns = [...document.querySelectorAll('#tabDiaryList .diary')];
        const n = ns.find(x => x.innerText.indexOf('우리의 경주 기록') >= 0);
        if (!n) return null;
        const chip = n.querySelector('.reg-chip');
        return { chip: chip ? chip.innerText : '' }; }"""), 12000, 150)
    ok(dg2 and dg2['chip'] == '📍 경주', '직접 고른 일기 카드 배지 「📍 경주」', dg2 and dg2['chip'])
    drow2 = rest('/couple_diaries?select=id,city_id&room_code=eq.' + code + '&title=eq.' + urllib.parse.quote('우리의 경주 기록'))
    ok(len(drow2) == 1 and drow2[0].get('city_id') == 'gyeongju', 'DB couple_diaries.city_id = gyeongju', drow2)

    # 다이어리 탭의 「📚 앨범」 버튼도 같은 앨범 시트를 연다
    with pg.expect_file_chooser() as fc2:
        pg.click('#dyAlbumBtn')
    fc2.value.set_files([IMG1, IMG2])
    pg.wait_for_selector('.album-sheet', timeout=6000)
    ok(pg.locator('.album-sheet .alb-pick').count() == 2, '다이어리 탭 「📚 앨범」 → 같은 여행 앨범 시트(2장 미리보기)')
    pg.click('.album-sheet .acts .no')
    pg.wait_for_timeout(300)

    print('\nA4. 🗺️ 지도에서 경주를 누르면 — 사진 3장 + 일기 2편')
    goto_tab(pg, 'map')
    pg.wait_for_timeout(600)
    click_city(pg, 'gyeongju')
    got = wait_until(lambda: pg.evaluate("() => !!(document.querySelector('#sheetBody.city-detail') && document.querySelector('#sheetBody .cd-mem'))"), 6000, 100)
    ok(bool(got), '경주 도시 상세 시트 — 📸 이 지역의 사진·일기 상자', got)
    memtxt = norm(pg.inner_text('#sheetBody .cd-mem-head'))
    ok('📸 이 지역의 사진·일기' in memtxt and '사진 3장 · 일기 2편' in memtxt, '제목 「📸 이 지역의 사진·일기」 · 「사진 3장 · 일기 2편」', memtxt)
    ok(pg.locator('#sheetBody .cd-mem-ph').count() == 3, '이 지역 사진 3장 썸네일', pg.locator('#sheetBody .cd-mem-ph').count())
    albl = pg.evaluate("() => [...document.querySelectorAll('#sheetBody .cd-mem-alb')].map(e => e.textContent)")
    ok(len(albl) == 3 and all('📚 경주 1박 2일' in x for x in albl), '사진마다 앨범 배지 「📚 경주 1박 2일」', albl)
    dts = pg.evaluate("() => [...document.querySelectorAll('#sheetBody .cd-mem-diary .cd-md-title')].map(e => e.textContent)")
    ok(dts == ['우리의 경주 기록', '경주 첨성대 야경'], '일기 2편 — 직접 연결(우리의 경주 기록) · 글 추정(경주 첨성대 야경)', dts)
    pg.screenshot(path=SHOTS + '/390-a4-city-memories.png')
    pg.locator('#sheetBody .cd-mem-diary').nth(1).click()
    pg.wait_for_selector('.city-diary-sheet', timeout=6000)
    bodytxt = pg.inner_text('.city-diary-sheet .cd-dy-body')
    ok('첨성대 야경이 정말 예뻤다' in bodytxt and '경주' in pg.inner_text('.city-diary-sheet .cd-dy-head'), '일기 펼쳐 보기 — 본문 · 작성자 · 📍 경주', bodytxt[:40])
    backlbl = norm(pg.inner_text('.city-diary-sheet .acts .no'))
    ok(backlbl == '← 경주로', '뒤로 버튼 「← 경주로」', backlbl)
    pg.screenshot(path=SHOTS + '/390-a4-city-diary.png')
    pg.click('.city-diary-sheet .acts .no')
    pg.wait_for_selector('#sheetBody.city-detail', timeout=5000)
    ok(pg.locator('#sheetBody .cd-mem-ph').count() == 3, '← 경주로 → 도시 상세로 돌아옴')
    pg.locator('#sheetBody .cd-mem-ph').nth(0).click()
    pg.wait_for_selector('.lightbox-sheet', timeout=5000)
    ok(norm(pg.inner_text('.lb-count')).endswith('/ 3'), '지도 상세에서 사진을 누르면 앨범 3장을 ‹ › 로 넘겨 본다', pg.inner_text('.lb-count'))
    close_sheet(pg)
    pg.wait_for_timeout(300)

    # 다녀온 도시 칩에 사진·일기 수
    chips = norm(pg.inner_text('#visitChips'))
    ok('🧲 경주 📸5' in chips, '다녀온 도시 칩 — 「🧲 경주 📸5」', chips)
    ok('🧲 안동 📸1' in chips, '다녀온 도시 칩 — 「🧲 안동 📸1」', chips)

    # 안동 — 글 추정 일기 1편
    click_city(pg, 'andong')
    wait_until(lambda: pg.evaluate("() => !!(document.querySelector('#sheetBody.city-detail') && document.querySelector('#sheetBody .cd-mem'))"), 6000, 100)
    antxt = norm(pg.inner_text('#sheetBody .cd-mem-head'))
    ok('사진 0장 · 일기 1편' in antxt, '안동 상세 — 「사진 0장 · 일기 1편」', antxt)
    adts = pg.evaluate("() => [...document.querySelectorAll('#sheetBody .cd-mem-diary .cd-md-title')].map(e => e.textContent)")
    ok(adts == ['안동 하회마을 나들이'], '안동 일기 — 글 속 「하회마을」 로 연결된 일기', adts)
    pg.screenshot(path=SHOTS + '/390-a4-andong.png')
    close_sheet(pg)

    # 부산 — 처음 누르면 방문 처리, 다시 누르면 상세(직접 연결한 일기 1편)
    click_city(pg, 'busan')
    wait_until(lambda: pg.evaluate("() => { const g = [...document.querySelectorAll('#koreaSvg .city')].find(x => x.getAttribute('data-id') === 'busan'); return g && g.classList.contains('visited'); }"), 6000, 100)
    pg.wait_for_timeout(500)
    if not sheet_on(pg):
        click_city(pg, 'busan')
    wait_until(lambda: pg.evaluate("() => !!document.querySelector('#sheetBody.city-detail')"), 6000, 100)
    btxt = norm(pg.inner_text('#sheetBody .cd-mem-head'))
    ok('사진 0장 · 일기 1편' in btxt, '부산 상세 — 직접 연결해 둔 일기 1편', btxt)
    bdts = pg.evaluate("() => [...document.querySelectorAll('#sheetBody .cd-mem-diary .cd-md-title')].map(e => e.textContent)")
    ok(bdts == ['바다 보러 간 날'], '부산 일기 — 글에 지명이 없어도 city_id 로 연결', bdts)
    close_sheet(pg)
    bad, r = overflow(pg, ['#app'])
    ok(not bad, '390px 지도 화면 가로 넘침 0', r)

    print('\nA5. 🎲 부루마불 — ✨ 찬스 카드 · 황금열쇠 24장')
    goto_tab(pg, 'home')
    open_game(pg)
    pg.click('#gameSwitch button[data-gm="bm"]')
    pg.wait_for_timeout(600)
    pg.click('[data-bm-mode="local"]')
    wait_until(lambda: st(pg)['phase'] == 'play', 4000)
    pg.wait_for_timeout(400)
    c11 = norm(pg.evaluate("() => { const c = [...document.querySelectorAll('[data-bm-cell]')].find(x => x.getAttribute('data-bm-cell') === '11'); return c ? (c.innerText + ' / ' + (c.getAttribute('title') || '')) : ''; }"))
    ok('✨' in c11 and '찬스' in c11 and '찬스 카드' in c11, '11번 칸 = ✨ 찬스 카드', c11[:70])
    deck = pg.evaluate("() => window.__v76.chanceDeck()")
    kd = pg.evaluate("() => window.__v76.keyDeck()")
    kinds = {}
    for c in deck:
        kinds[c['k']] = kinds.get(c['k'], 0) + 1
    ok(len(deck) == 23 and kinds == {'plus': 8, 'minus': 6, 'move': 6, 'coin': 3}, '찬스 덱 23장 — 행운 8 · 불운 6 · 이동 6 · 보너스 3', (len(deck), kinds))
    ok(kd == 24, '여행 황금열쇠 24장(10장 추가)', kd)
    ok(len(set(c['t'] for c in deck)) == 23, '찬스 카드 제목 모두 다름(중복 0)')
    idx_plus = [i for i, c in enumerate(deck) if c['k'] == 'plus'][0]
    idx_coin = [i for i, c in enumerate(deck) if c['k'] == 'coin'][0]
    idx_to14 = [i for i, c in enumerate(deck) if c['to'] == 14][0]
    idx_to7 = [i for i, c in enumerate(deck) if c['to'] == 7][0]
    idx_mv5 = [i for i, c in enumerate(deck) if c['move'] == 5][0]

    def chance_land(pg, idx):
        pg.evaluate("() => window.__bmSet({ pos: [8, 0], turn: 0, skip: [0, 0] })")
        pg.wait_for_timeout(200)
        pg.evaluate("(i) => window.__bmForceCard(i)", idx)
        do_roll(pg, 1, 2)
        return wait_modal(pg)

    # ① 행운 카드 — 자금 +15만원
    s0 = st(pg)
    cash0 = s0['players'][0]['cash']
    m = chance_land(pg, idx_plus)
    ok(m is not None and m['title'] == '✨ 찬스 카드', '✨ 찬스 칸 착지 → 「✨ 찬스 카드」 팝업', m and m['title'])
    ok(m and '행운 이벤트' in m['text'] and deck[idx_plus]['t'] in m['text'], '팝업 — 🍀 행운 이벤트 배지 · 「🚄 KTX 조기 예매 성공」', m and norm(m['text'])[:80])
    ok(m and '+15만원' in m['text'], '카드 설명 — +15만원', m and m['text'])
    pg.screenshot(path=SHOTS + '/390-a5-chance-plus.png')
    click_pick(pg, 0)
    s1 = wait_idle(pg)
    ok(s1['players'][0]['cash'] == cash0 + 150000, '확인 → 자금 +15만원', (cash0, s1['players'][0]['cash']))
    ok(s1['players'][0]['pos'] == 11 and s1['turn'] == 1, '11번 칸에 선 채로 상대 차례', (s1['players'][0]['pos'], s1['turn']))
    ok(any('찬스 카드' in l for l in s1['log']), '로그에 찬스 카드 기록', s1['log'][:3])

    # ② 보너스 카드 — 🪙 하트 코인 +5
    c0 = pg.evaluate("() => window.__wk().coins")
    m = chance_land(pg, idx_coin)
    ok(m and '보너스 이벤트' in m['text'] and '하트 코인 +5개' in m['text'], '보너스 카드 팝업 — 🪙 보너스 이벤트 · 하트 코인 +5개', m and norm(m['text'])[:80])
    pg.screenshot(path=SHOTS + '/390-a5-chance-coin.png')
    click_pick(pg, 0)
    s2 = wait_idle(pg)
    c1 = pg.evaluate("() => window.__wk().coins")
    ok(c1 == c0 + 5, '🪙 하트 코인 +5 (복권·상점 코인 지갑)', (c0, c1))
    ok(any('하트 코인 +5개' in l for l in s2['log']), '로그 — 하트 코인 +5개', s2['log'][:3])

    # ③ 이동 카드(to 14 KTX 환승역) — 환승역 선택 팝업 → 취소
    m = chance_land(pg, idx_to14)
    ok(m and '이동 이벤트' in m['text'] and 'KTX 환승역' in m['text'], '이동 카드 팝업 — 🚌 이동 이벤트 · KTX 환승역(14번)', m and norm(m['text'])[:80])
    click_pick(pg, 0)
    m2 = wait_modal(pg, 8000)
    ok(m2 is not None and 'KTX 환승역' in m2['title'], '이동 카드 → 14번 KTX 환승역 착지 팝업', m2 and m2['title'])
    pg.screenshot(path=SHOTS + '/390-a5-chance-move-ktx.png')
    click_pick(pg, 0)   # 취소
    s3 = wait_idle(pg)
    ok(s3['players'][0]['pos'] == 14, 'KTX 환승역에 도착해 있다(14번)', s3['players'][0]['pos'])
    ok(any('KTX 환승역' in l and '찬스 카드' in l for l in s3['log']), '로그 — 찬스 카드로 KTX 환승역 이동', s3['log'][:3])

    # ④ 이동 카드(to 7 무인도) — 🏝️ 무인도 2턴
    m = chance_land(pg, idx_to7)
    ok(m and '무인도' in m['text'] and '배편 결항' in m['text'], '이동 카드 — ⛈️ 배편 결항 · 무인도 표류', m and norm(m['text'])[:80])
    click_pick(pg, 0)
    m2 = wait_modal(pg, 8000)
    ok(m2 is not None and '무인도' in m2['title'], '무인도 착지 팝업', m2 and m2['title'])
    click_pick(pg, 0)
    s4 = wait_idle(pg)
    ok(s4['players'][0]['pos'] == 7 and s4['players'][0]['skip'] == 2, '무인도(7번) · 2턴 갇힘(skip 2)', (s4['players'][0]['pos'], s4['players'][0]['skip']))

    # ⑤ 앞으로 5칸 — 11 → 16 전주 → 매입 팝업 → 안 사기
    m = chance_land(pg, idx_mv5)
    ok(m and '관광 셔틀버스' in m['text'] and '5칸' in m['text'], '앞으로 5칸 카드 — 🚌 관광 셔틀버스 무료 탑승', m and norm(m['text'])[:80])
    click_pick(pg, 0)
    m2 = wait_modal(pg, 8000)
    ok(m2 is not None and '전주' in (m2['title'] + m2['text']) and '안 사기' in ' '.join(b['t'] for b in m2['btns']),
       '5칸 이동 → 16번 전주 매입 팝업', m2 and (m2['title'], [b['t'] for b in m2['btns']]))
    click_pick(pg, 1)   # 안 사기
    s5 = wait_idle(pg)
    ok(s5['players'][0]['pos'] == 16, '전주(16번)까지 5칸 이동', s5['players'][0]['pos'])
    ok(any('5칸 앞으로' in l for l in s5['log']), '로그 — 5칸 앞으로 이동', s5['log'][:3])

    # ⑥ 황금열쇠(3번) — 기존 그대로
    pg.evaluate("() => window.__bmSet({ pos: [0, 0], turn: 0, skip: [0, 0] })")
    pg.wait_for_timeout(200)
    cashK = st(pg)['players'][0]['cash']
    do_roll(pg, 1, 2)
    mk_ = wait_modal(pg)
    ok(mk_ is not None and mk_['title'] == '🗝️ 여행 황금열쇠', '3번 칸 = 🗝️ 여행 황금열쇠 그대로', mk_ and mk_['title'])
    click_pick(pg, 0)
    sk = wait_idle(pg)
    ok(sk['players'][0]['pos'] == 3 and sk['players'][0]['cash'] != cashK, '황금열쇠 카드 → 자금 변동', (sk['players'][0]['cash'], cashK))
    bad, r = overflow(pg, ['#app'])
    ok(not bad, '390px 부루마불(찬스) 화면 가로 넘침 0', r)

    print('\nA6. 🐻 흑곰팡 — 📅 주간 목표 미션 · 🪙 하트 코인 보상')
    pg.click('#bmClose')          # 부루마불 닫기 → 보던 게임 화면(흑곰팡)으로 돌아온다 */
    pg.wait_for_timeout(800)
    ok(pg.is_visible('#gameOv') and pg.is_visible('#gameWeekBtn'), '부루마불 닫기 → 흑곰팡 화면 돌아옴', pg.is_visible('#gameOv'))
    ok(pg.is_visible('#gameWeekBtn'), '흑곰팡 화면에 📅 주간 미션 버튼 보임')
    wtxt = norm(pg.inner_text('#gameWeekBtn'))
    wk0 = pg.evaluate("() => window.__wk()")
    ok('주간 미션' in wtxt and '0/5' in wtxt, '주간 미션 버튼 — 「📅 주간 미션 0/5」', wtxt)
    ok(wk0['week'] == '2026-12-21' and wk0['plays'] == 0 and wk0['claimed'] == [], '이번 주 = 12-21(월) 시작 · 기록 0', (wk0['week'], wk0['plays']))
    ok([m['id'] for m in wk0['missions']] == ['play3', 'best1500', 'total6000', 'lv3', 'clear120'], '주간 목표 5개 — 순서·id', [m['id'] for m in wk0['missions']])

    # 실제로 한 판: 체커보드에서 (0,1)↔(1,1) 스왑 → 가로 3매치 · 남은 수 1 → 한 판 끝
    pg.click('#gameStart .gs-btn[data-mode="moves"]')
    pg.wait_for_timeout(700)
    res = pg.evaluate("""async () => { const G = window.__CD.G, P = window.__CD.pangApi;
      G.on = true; G.started = true; G.mode = 'moves'; G.moves = 1; G.score = 0; G.lv = 1; G.combo = 0; G.busy = false; G.lastSwap = -1;
      G.grid = new Array(G.N); G.spec = new Array(G.N);
      for (let r = 0; r < G.R; r++) for (let c = 0; c < G.C; c++) { G.grid[r * 7 + c] = (r + c) % 2; G.spec[r * 7 + c] = null; }
      window.__CD.paint();
      await P.swap(1, 8);
      return { score: G.score, moves: G.moves, lv: G.lv, over: !document.getElementById('gameOver').hidden,
               msg: document.getElementById('gameOverMsg').textContent }; }""")
    ok(res['score'] > 0 and res['over'], '실제 스왑 1수 → 3매치 점수 · 한 판 끝 패널', res)
    wk1 = pg.evaluate("() => window.__wk()")
    ok(wk1['plays'] == 1, '주간 미션 기록 — 한 판 끝나면 판 수 +1 (1판)', wk1['plays'])
    ok(wk1['best'] == res['score'] and wk1['total'] == res['score'], '주간 미션 기록 — 최고점 · 누적점', (wk1['best'], wk1['total'], res['score']))
    ok(wk1['cleared'] >= 3, '주간 미션 기록 — 터뜨린 블록 수 ≥ 3', wk1['cleared'])
    ok(wk1['maxLv'] >= 1, '주간 미션 기록 — 최고 레벨', wk1['maxLv'])
    ok('주간' not in res['msg'] or '보상' in res['msg'], '한 판 끝 메시지(보상 없으면 문구 없음)', res['msg'][:60])

    # 목표 5개 달성 상태로 → 🎁 5 · 받기
    pg.evaluate("() => window.__wkSet({ plays: 3, best: 1500, total: 6000, maxLv: 3, cleared: 120 })")
    pg.wait_for_timeout(200)
    wtxt = norm(pg.inner_text('#gameWeekBtn'))
    ok('5/5' in wtxt and pg.is_visible('#gameWeekReward') and '5' in pg.inner_text('#gameWeekReward'),
       '목표 5개 달성 → 버튼 「📅 주간 미션 5/5」 · 🎁 5', (wtxt, pg.inner_text('#gameWeekReward')))
    ok(pg.evaluate("() => document.getElementById('gameWeekBtn').classList.contains('has')"), '받을 보상 있으면 버튼 강조(has)')
    pg.click('#gameWeekBtn')
    pg.wait_for_timeout(350)
    ok(not pg.evaluate("() => document.getElementById('weekOv').hidden"), '📅 주간 미션 시트 열림')
    ok(pg.locator('#weekList .wk-row').count() == 5 and pg.locator('#weekList .wk-btn.ready').count() == 5,
       '시트 — 목표 5줄 · [받기] 5개', (pg.locator('#weekList .wk-row').count(), pg.locator('#weekList .wk-btn.ready').count()))
    ok(norm(pg.inner_text('#weekRange')) == '12/21 ~ 12/27', '시트 주간 범위 「12/21 ~ 12/27」', pg.inner_text('#weekRange'))
    ok('3 / 3판 · 🪙 15' in norm(pg.inner_text('#weekList')) and '1,500 / 1,500점 · 🪙 20' in norm(pg.inner_text('#weekList')),
       '진행도 표시 — 「3 / 3판 · 🪙 15」 · 「1,500 / 1,500점 · 🪙 20」', norm(pg.inner_text('#weekList'))[:80])
    pg.screenshot(path=SHOTS + '/390-a6-week-ready.png')
    coins0 = pg.evaluate("() => window.__wk().coins")
    pg.click('#weekList .wk-btn[data-wk-claim="play3"]')
    pg.wait_for_timeout(450)
    wk2 = pg.evaluate("() => window.__wk()")
    ok(wk2['coins'] == coins0 + 15, '「받기」(3판) → 🪙 하트 코인 +15', (coins0, wk2['coins']))
    ok('play3' in wk2['claimed'], 'played — play3 보상 받음으로 기록', wk2['claimed'])
    bt = pg.evaluate("() => { const b = [...document.querySelectorAll('#weekList .wk-btn')].find(x => x.getAttribute('data-wk-claim') === 'play3'); return { t: b.textContent, d: b.disabled }; }")
    ok(bt['t'] == '✅ 받음' and bt['d'] is True, '받은 보상 버튼 「✅ 받음」 잠김', bt)
    ok(norm(pg.inner_text('#gameWeekReward')) == '🎁 4' and '5/5' in norm(pg.inner_text('#gameWeekBtn')), '남은 보상 🎁 4 · 달성 5/5', pg.inner_text('#gameWeekReward'))
    pg.click('#weekList .wk-btn[data-wk-claim="play3"]', force=True)
    pg.wait_for_timeout(300)
    ok(pg.evaluate("() => window.__wk().coins") == coins0 + 15, '같은 보상 다시 눌러도 코인은 그대로(중복 없음)')
    pg.click('#weekList .wk-btn[data-wk-claim="best1500"]')
    pg.wait_for_timeout(450)
    ok(pg.evaluate("() => window.__wk().coins") == coins0 + 15 + 20, '「받기」(1,500점) → 🪙 +20', pg.evaluate("() => window.__wk().coins"))
    pg.screenshot(path=SHOTS + '/390-a6-week-claimed.png')
    pg.click('#weekOk')
    pg.wait_for_timeout(250)
    ok(pg.evaluate("() => document.getElementById('weekOv').hidden"), '닫기 → 주간 미션 시트 닫힘')

    # 주가 지나면 초기화 — 저장된 주차를 지난주로 바꾸고 새로고침
    pg.evaluate("""() => { const k = window.__wk().key; const j = JSON.parse(localStorage.getItem(k) || '{}');
      j.week = '2026-12-14'; j.plays = 4; j.claimed = { play3: true }; localStorage.setItem(k, JSON.stringify(j)); }""")
    enter_room(pg, code, '7631', 'a')
    wk3 = pg.evaluate("() => window.__wk()")
    ok(wk3['week'] == '2026-12-21' and wk3['plays'] == 0 and wk3['claimed'] == [] and wk3['cleared'] == 0,
       '지난주에 받은 기록은 새 주(12-21)로 초기화된다', (wk3['week'], wk3['plays'], wk3['claimed']))
    bad, r = overflow(pg, ['#app'])
    ok(not bad, '390px 전체 화면 가로 넘침 0', r)
    ok(len(errors) == 0, 'A. 390px JS 콘솔 오류 0건', errors[:5])
    ctx.close()

    # ══════════════════════════════════════════════════════════════════════
    print('\nB. 320×568 — 좁은 화면 가로 넘침 · 동작')
    ctx2, pg2 = mk(320, 568, '[B]')
    enter_room(pg2, code, '7631', 'a')
    goto_tab(pg2, 'feed')
    ok(pg2.locator('.post.album').count() == 1, '320px — 앨범 카드 보임')
    bad, r = overflow(pg2, ['#app'])
    ok(not bad, '320px 피드 가로 넘침 0', r)
    bx = box_of(pg2, '.feed-album-btn')
    ok(bx and bx['r'] <= 320 and bx['x'] >= 0, '320px — 「📚 여행 앨범」 버튼이 화면 안에', bx)
    pg2.screenshot(path=SHOTS + '/320-feed.png')
    pg2.locator('.post.album .alb-ph').nth(0).click()
    pg2.wait_for_selector('.lightbox-sheet', timeout=6000)
    bad, r = overflow(pg2, ['#app'])
    ok(not bad, '320px 사진 크게 보기(앨범 넘기기) 가로 넘침 0', r)
    pg2.click('#lbCityBtn')
    pg2.wait_for_selector('.city-pick-sheet', timeout=5000)
    bad, r = overflow(pg2, ['#app'])
    ok(not bad, '320px 📍 지역 고르기 시트 가로 넘침 0', r)
    cp = box_of(pg2, '.cp-list')
    ok(cp and cp['r'] <= 320, '320px 지역 목록이 화면 안', cp)
    pg2.screenshot(path=SHOTS + '/320-citypick.png')
    close_sheet(pg2)
    pg2.wait_for_timeout(300)

    goto_tab(pg2, 'diary')
    ok(pg2.is_visible('#dyAlbumBtn'), '320px 다이어리 탭 「📚 앨범」 버튼 보임')
    hd = pg2.evaluate("() => { const e = document.querySelector('.dy-notes .sec-head'); return e ? [e.scrollWidth, e.clientWidth] : null; }")
    ok(hd and hd[0] <= hd[1] + 1, '320px 「📖 우리 교환일기 · ✍️ 일기 쓰기 · 📚 앨범」 줄 넘침 없음', hd)
    pg2.locator('#tabDiaryList .diary').first.scroll_into_view_if_needed()
    pg2.wait_for_timeout(200)
    pg2.screenshot(path=SHOTS + '/320-diary.png')

    goto_tab(pg2, 'map')
    pg2.wait_for_timeout(500)
    click_city(pg2, 'gyeongju')
    wait_until(lambda: pg2.evaluate("() => !!(document.querySelector('#sheetBody.city-detail') && document.querySelector('#sheetBody .cd-mem'))"), 6000, 100)
    mem_ov = pg2.evaluate("() => { const e = document.querySelector('#sheetBody .cd-mem'); return e ? [e.scrollWidth, e.clientWidth] : null; }")
    ok(mem_ov and mem_ov[0] <= mem_ov[1] + 1, '320px 도시 상세 — 이 지역 사진·일기 상자 넘침 없음', mem_ov)
    bad, r = overflow(pg2, ['#app'])
    ok(not bad, '320px 도시 상세 가로 넘침 0', r)
    pg2.screenshot(path=SHOTS + '/320-city-memories.png')
    close_sheet(pg2)

    goto_tab(pg2, 'home')
    open_game(pg2)
    wb = box_of(pg2, '#gameWeekBtn')
    ok(wb and wb['r'] <= 320 and wb['x'] >= 0 and wb['w'] > 100, '320px — 📅 주간 미션 버튼이 화면 안', wb)
    bad, r = overflow(pg2, ['#app'])
    ok(not bad, '320px 흑곰팡 화면 가로 넘침 0', r)
    pg2.screenshot(path=SHOTS + '/320-pang.png')
    pg2.click('#gameWeekBtn')
    pg2.wait_for_timeout(350)
    wc = box_of(pg2, '.week-card')
    ok(wc and wc['x'] >= 0 and wc['r'] <= 320 and wc['b'] <= 568, '320px 주간 미션 시트가 화면 안에 들어온다', wc)
    wl = pg2.evaluate("() => { const e = document.getElementById('weekList'); return [e.scrollWidth, e.clientWidth]; }")
    ok(wl[0] <= wl[1] + 1, '320px 주간 미션 목록 가로 넘침 0', wl)
    pg2.screenshot(path=SHOTS + '/320-week.png')
    pg2.click('#weekOk')
    pg2.wait_for_timeout(200)
    pg2.click('#gameSwitch button[data-gm="bm"]')
    pg2.wait_for_timeout(600)
    pg2.click('[data-bm-mode="local"]')
    wait_until(lambda: st(pg2)['phase'] == 'play', 4000)
    pg2.wait_for_timeout(400)
    bad, r = overflow(pg2, ['#app', 'bmOv', 'bmBody', 'bmBoard'])
    ok(not bad, '320px 부루마불(찬스 칸) 보드 가로 넘침 0', r)
    c11b = norm(pg2.evaluate("() => { const c = [...document.querySelectorAll('[data-bm-cell]')].find(x => x.getAttribute('data-bm-cell') === '11'); return c ? c.innerText : ''; }"))
    ok('찬스' in c11b, '320px 보드에 ✨ 찬스 칸', c11b)
    pg2.screenshot(path=SHOTS + '/320-bm.png')
    ok(len(errors) == 0, 'B. 320px JS 콘솔 오류 0건', errors[:5])
    ctx2.close()

    # ══════════════════════════════════════════════════════════════════════
    print('\nC. 다크 모드(prefers-color-scheme: dark) 390×844')
    ctx3, pg3 = mk(390, 844, '[C]', scheme='dark')
    enter_room(pg3, code, '7631', 'a')
    ok(pg3.evaluate("() => matchMedia('(prefers-color-scheme: dark)').matches"), '다크 모드 환경(prefers-color-scheme: dark)')
    goto_tab(pg3, 'feed')
    ok(pg3.locator('.post.album').count() == 1, '다크 모드 — 앨범 카드 보임')
    pg3.screenshot(path=SHOTS + '/390-dark-feed.png')
    goto_tab(pg3, 'map')
    pg3.wait_for_timeout(500)
    click_city(pg3, 'gyeongju')
    wait_until(lambda: pg3.evaluate("() => !!(document.querySelector('#sheetBody.city-detail') && document.querySelector('#sheetBody .cd-mem'))"), 6000, 100)
    ok(pg3.locator('#sheetBody .cd-mem-ph').count() == 3 and pg3.locator('#sheetBody .cd-mem-diary').count() == 2,
       '다크 모드 — 지도 상세에 사진 3 · 일기 2', (pg3.locator('#sheetBody .cd-mem-ph').count(), pg3.locator('#sheetBody .cd-mem-diary').count()))
    pg3.screenshot(path=SHOTS + '/390-dark-city.png')
    close_sheet(pg3)
    goto_tab(pg3, 'home')
    open_game(pg3)
    pg3.click('#gameWeekBtn')
    pg3.wait_for_timeout(350)
    ok(pg3.locator('#weekList .wk-row').count() == 5, '다크 모드 — 주간 미션 시트 열림 · 5줄')
    pg3.screenshot(path=SHOTS + '/390-dark-week.png')
    pg3.click('#weekOk')
    pg3.wait_for_timeout(200)
    pg3.click('#gameSwitch button[data-gm="bm"]')
    pg3.wait_for_timeout(600)
    pg3.click('[data-bm-mode="local"]')
    wait_until(lambda: st(pg3)['phase'] == 'play', 4000)
    pg3.wait_for_timeout(300)
    m = chance_land(pg3, idx_plus)
    ok(m is not None and m['title'] == '✨ 찬스 카드', '다크 모드 — 찬스 카드 팝업', m and m['title'])
    pg3.screenshot(path=SHOTS + '/390-dark-chance.png')
    click_pick(pg3, 0)
    wait_idle(pg3)
    bad, r = overflow(pg3, ['#app'])
    ok(not bad, '다크 모드 가로 넘침 0', r)
    ok(len(errors) == 0, 'C. 다크 모드 JS 콘솔 오류 0건', errors[:5])
    ctx3.close()

    br.close()

# ══════════════════════════════════════════════════════════════════════
print('\nD. 격리 확인')
AFTER_MAIN = snapshot_room('토끼와흑곰')
AFTER_REVIEW = snapshot_room('couple-review')
ok(BEFORE_MAIN == AFTER_MAIN, '유진·은지 실제 방(토끼와흑곰) 데이터 변화 0')
ok(BEFORE_REVIEW == AFTER_REVIEW, '심사용 방(couple-review) 데이터 변화 0')
leak = [r for r in reqs if ('토끼와흑곰' in urllib.parse.unquote(r['u']) or 'couple-review' in r['u']
                            or '토끼와흑곰' in urllib.parse.unquote(r['b']) or 'couple-review' in r['b'])]
ok(len(leak) == 0, '페이지의 Supabase 요청 중 실제 방·심사용 방 접근 0건', leak[:2])
SKEY = safe_room_key(code)
room_ids = set()
for _tbl in ('couple_feed', 'couple_diaries', 'couple_map'):
    for _r in (rest('/' + _tbl + '?select=id&room_code=eq.' + urllib.parse.quote(code)) or []):
        room_ids.add(str(_r.get('id')))
other = []
for w in writes:
    _u = urllib.parse.unquote(w['u'])
    _b = urllib.parse.unquote(w['b'])
    if code in _u or code in _b:
        continue
    if ('/storage/v1/object/couple-photos/' + SKEY + '/') in w['u']:
        continue
    _m = re.search(r'id=eq\.(\d+)', w['u'])
    if _m and _m.group(1) in room_ids:
        continue
    other.append(w)
ok(len(other) == 0 and len(room_ids) >= 5, '쓰기 요청은 모두 임시 테스트 방의 행(room_code 또는 그 행 id · 사진 경로)에만', (other[:2], len(room_ids)))
stor = [w for w in writes if '/storage/v1/object/' in w['u']]
ok(all(('/couple-photos/' + SKEY + '/') in w['u'] for w in stor), '사진 저장도 임시 방 경로(r_…)에만', [w['u'] for w in stor][:2])
ok(len(stor) >= 3, '앨범 사진 3장이 Storage(couple-photos)에 올라갔다', len(stor))

print('\n검사 통과 %d · 실패 %d' % (passes[0], len(fails)))
for f in fails:
    print('  ❌', f)
print('스크린샷:', SHOTS)
raise SystemExit(1 if fails else 0)
