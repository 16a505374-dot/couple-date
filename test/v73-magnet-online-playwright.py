# -*- coding: utf-8 -*-
"""v73 「토끼와 흑곰」 여행 — 🧲 마그넷 출시·매장 탭 먹통 수정 + 온라인 판매 전 지역(67종) 반영
실브라우저(390×844 · 320×568) · 실제 Supabase 테스트 방.

  A. 서브탭 — 🧲 마그넷 출시·매장 버튼을 실제로 탭하면 화면이 전환된다 (v73 먹통 회귀 방지)
  B. 지도 위 출시 마그넷 강조 — .city.released 56곳 (온라인 전용 13곳 포함) · 앰버 핀 · 범례 토글
  C. 마그넷 출시·매장 탭 — 전체 64개 지역 · 온라인 67종 · 오프라인 매장 146곳
  D. 판매 유형 필터(전체 · 온라인 · 오프라인) · 권역 칩 · 실시간 검색
  E. 공식 구매 링크 — 에즈워즈 홈페이지 상품 62개 · 스마트스토어 · 8차 5곳은 스마트스토어로
  F. 도시 상세 시트 — 온라인 전용 도시(울산) 「안내 보기」 → 그 지역 검색으로 이동
  G. 새로고침 유지 · 다른 탭 6개 회귀 없음 · JS 오류 0
  H. 390px / 320px 가로 넘침 0 (온라인·오프라인 전수)
  I. 다른 방·실사용 방(토끼와흑곰) 무변경 · 테스트 방 정리

테스트 방(v73testXXXX)은 끝나면 지운다.
"""
import atexit
import functools
import json
import os
import random
import threading
import urllib.parse
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

os.environ['LD_LIBRARY_PATH'] = ('/workspace/.local/chromelibs-root/usr/lib/x86_64-linux-gnu:'
                                 '/workspace/.local/chromelibs-root/lib/x86_64-linux-gnu')
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8973
BASE = os.environ.get('CD_BASE', 'http://127.0.0.1:%d/index.html' % PORT)
SHOTS = os.environ.get('CD_SHOTS', '/workspace/tmp/v73shots')
os.makedirs(SHOTS, exist_ok=True)

ROOM = 'v73test%d' % random.randint(1000, 9999)
PIN = '7373'

SB = 'https://njydvqnzdfuecffandoj.supabase.co'
KEY = ('eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Im5qeWR2cW56ZGZ1ZWNmZmFuZG9q'
       'Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTcyMjU5MzksImV4cCI6MjExMjgwMTkzOX0.'
       'FPFg3Aa5L7PxBHAjquo_qsVbaenABv91PKgBZBHADwE')
HDR = {'apikey': KEY, 'Authorization': 'Bearer ' + KEY, 'Content-Type': 'application/json'}
TABLES = ['couple_messages', 'couple_map', 'couple_comments', 'couple_diaries', 'couple_plans',
          'couple_bucket', 'couple_feed', 'couple_push_subs', 'couple_rooms']
fails = []
created = []


class _Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


if not os.environ.get('CD_BASE'):
    _srv = ThreadingHTTPServer(('127.0.0.1', PORT), functools.partial(_Quiet, directory=ROOT))
    _srv.daemon_threads = True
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
            rest('/' + tbl + '?room_code=eq.' + urllib.parse.quote(code), method='DELETE')
        except Exception as e:
            print('  (정리 실패 %s: %s)' % (tbl, e))


def wipe_all():
    for c in list(created):
        wipe_room(c)


atexit.register(wipe_all)
URL = BASE + '?room=' + ROOM + '&pin=' + PIN + '&me=a'


def wait_enter(pg):
    pg.wait_for_selector('#views:not([hidden])', timeout=30000)
    pg.wait_for_timeout(2600)


def tab_map(pg):
    pg.click('.nav button[data-tab="map"]')
    pg.wait_for_timeout(700)


def tab_stores(pg):
    pg.click('#mapSubStores')
    pg.wait_for_timeout(450)


def tab_seed(pg):
    pg.click('#mapSubMap')
    pg.wait_for_timeout(500)


def mode(pg, key):
    pg.click('.ms-mode[data-mode="%s"]' % key)
    pg.wait_for_timeout(400)


def count(pg, sel):
    return pg.locator(sel).count()


def doc_over(pg):
    return pg.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


def box_over(pg, sels):
    return pg.evaluate("""(sels) => {
      const out = [];
      const vw = window.innerWidth;
      for (const s of sels) {
        document.querySelectorAll(s).forEach((e) => {
          const r = e.getBoundingClientRect();
          if (r.width === 0 && r.height === 0) return;
          if (r.right > vw + 1 || r.left < -1) out.push({ sel: s, left: Math.round(r.left), right: Math.round(r.right) });
        });
      }
      return out;
    }""", sels)


def inner_over(pg, sels):
    """글자·카드가 자기 칸 안에서 가로로 잘리는지 (scrollWidth > clientWidth)"""
    return pg.evaluate("""(sels) => {
      const out = [];
      for (const s of sels) {
        document.querySelectorAll(s).forEach((e) => {
          const r = e.getBoundingClientRect();
          if (r.width === 0 && r.height === 0) return;
          if (e.scrollWidth > e.clientWidth + 1) out.push({ sel: s, sw: e.scrollWidth, cw: e.clientWidth,
            txt: (e.textContent || '').slice(0, 30) });
        });
      }
      return out;
    }""", sels)


def halo(pg, city_id):
    return pg.eval_on_selector('#koreaSvg .city[data-id="%s"] .halo' % city_id,
                               "e => { const s = getComputedStyle(e); return { fill: s.fill, stroke: s.stroke, width: s.strokeWidth }; }")


def click_city(pg, city_id):
    pt = pg.evaluate("""(id) => {
      const g = document.querySelector('#koreaSvg .city[data-id="' + id + '"] .hit');
      if (!g) return null;
      const b = g.getBoundingClientRect();
      return { x: b.x + b.width / 2, y: b.y + b.height / 2 };
    }""", city_id)
    pg.mouse.click(pt['x'], pt['y'])


# ── 방 준비 ───────────────────────────────────────────────────────────
before_other = rest('/couple_map?select=room_code&room_code=neq.' + urllib.parse.quote(ROOM))
before_real = rest('/couple_map?select=*&room_code=eq.' + urllib.parse.quote('토끼와흑곰'))
wipe_room(ROOM)
rest('/couple_rooms', method='POST', body=[{'room_code': ROOM, 'pin': PIN, 'nick_a': '유진',
                                          'nick_b': '은지', 'start_date': '2026-07-18'}],
     prefer='return=representation')
created.append(ROOM)
rest('/couple_map', method='POST', body=[{'room_code': ROOM, 'city_id': 'busan', 'city_name': '부산',
                                       'visited': True, 'memo': '해운대', 'visited_at': '2026-08-02'}],
     prefer='return=representation')
print('v73 — 🧲 마그넷 출시·매장 탭 먹통 수정 + 온라인 판매 전 지역(67종) 점검 (방 %s)' % ROOM)

errors = []
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                         is_mobile=True, has_touch=True, service_workers='block',
                         permissions=['clipboard-read', 'clipboard-write'],
                         user_agent=('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
                                     '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'))
    pg = ctx.new_page()
    pg.on('console', lambda m: errors.append('console: ' + m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    pg.goto(URL)
    wait_enter(pg)

    # ── A. 서브탭 · 버튼 먹통 회귀 ─────────────────────────────────────
    print('\nA. 여행 서브탭 — 🗺️ 자석 지도 / 🧲 마그넷 출시·매장 (버튼 클릭 전환)')
    tab_map(pg)
    ok(count(pg, '.map-subtab') == 2, '여행 탭 안 서브탭 버튼 2개', count(pg, '.map-subtab'))
    ok('자석 지도' in pg.inner_text('#mapSubMap') and '마그넷 출시·매장' in pg.inner_text('#mapSubStores'),
       '서브탭 이름 — 🗺️ 자석 지도 · 🧲 마그넷 출시·매장', pg.inner_text('.map-subtabs'))
    ok('64' in pg.inner_text('#mapSubStores'), '마그넷 출시·매장 서브탭에 출시 지역 수 64', pg.inner_text('#mapSubStores'))
    ok('on' in pg.get_attribute('#mapSubMap', 'class'), '처음에는 🗺️ 자석 지도가 켜짐')
    ok(pg.is_visible('.map-stage') and pg.is_visible('#koreaSvg'), '자석 지도(90개 도시 SVG) 보임')
    ok(not pg.is_visible('#magnetPanel'), '마그넷 패널은 숨김')
    ok(count(pg, '#koreaSvg .city') == 90, '지도 도시 90개 그대로', count(pg, '#koreaSvg .city'))
    # ★ v73 먹통 회귀: 버튼을 진짜로 탭하면 화면이 바뀌어야 한다
    ok(pg.evaluate("() => !!window.MAGNET_STORES && Array.isArray(window.MAGNET_STORES.regions) && window.MAGNET_STORES.regions.length === 64"),
       'window.MAGNET_STORES 전역 노출 (64개 지역)')
    tab_stores(pg)
    ok('stores' in pg.get_attribute('#v-map', 'class'), '🧲 마그넷 출시·매장 탭 → #v-map 에 stores 클래스')
    ok(pg.is_visible('#magnetPanel') and pg.is_visible('#msList'), '탭을 누르면 마그넷 패널·목록이 보임 (먹통 아님)')
    ok(not pg.is_visible('.map-stage'), '지도(.map-stage)는 숨겨짐')
    ok('on' in pg.get_attribute('#mapSubStores', 'class') and pg.get_attribute('#mapSubStores', 'aria-selected') == 'true',
       '서브탭 활성 표시가 🧲 마그넷 출시·매장으로 이동')
    ok(count(pg, '#msList .ms-city') == 64, '전체 64개 지역 카드가 바로 그려짐', count(pg, '#msList .ms-city'))
    pg.screenshot(path=SHOTS + '/390-magnet-all.png')

    # ── B. 지도 위 출시 마그넷 강조 56곳 ──────────────────────────────
    print('\nB. 지도 위 출시 마그넷 강조 — 56곳 (오프라인 43 + 온라인 전용 13)')
    tab_seed(pg)
    ok(count(pg, '#koreaSvg .city.released') == 56, '.city.released = 56곳 (지도에 있는 출시 지역)', count(pg, '#koreaSvg .city.released'))
    ok(count(pg, '#koreaSvg .city.visited') == 1 and count(pg, '#koreaSvg .city.visited.released') == 1,
       '다녀온 부산은 released + visited', count(pg, '#koreaSvg .city.visited.released'))
    for cid, lab in [('andong', '안동'), ('gyeongju', '경주'), ('sokcho', '속초'), ('yeosu', '여수'), ('jeju', '제주'), ('seogwipo', '서귀포')]:
        ok(pg.eval_on_selector('#koreaSvg .city[data-id="%s"]' % cid, 'e => e.classList.contains("released")'),
           '%s — 출시 마그넷 지역으로 강조' % lab)
    for cid, lab in [('ulsan', '울산'), ('changwon', '창원'), ('goseong_gw', '고성'), ('inje', '인제'), ('mokpo', '목포'),
                     ('boseong', '보성'), ('haenam', '해남'), ('cheongju', '청주'), ('buyeo', '부여'), ('dangjin', '당진'),
                     ('gapyeong', '가평'), ('paju', '파주'), ('hwaseong', '화성')]:
        ok(pg.eval_on_selector('#koreaSvg .city[data-id="%s"]' % cid, 'e => e.classList.contains("released")'),
           '%s — 온라인 전용 출시 지역도 앰버 핀으로 강조' % lab)
    for cid, lab in [('yangpyeong', '양평'), ('cheonan', '천안'), ('suncheon', '순천')]:
        ok(not pg.eval_on_selector('#koreaSvg .city[data-id="%s"]' % cid, 'e => e.classList.contains("released")'),
           '%s — 미출시 지역이라 기본 핀' % lab)
    h_on = halo(pg, 'ulsan')
    ok(h_on['fill'] == 'rgb(255, 228, 163)' and h_on['stroke'] == 'rgb(231, 148, 0)',
       '온라인 전용 출시 도시(울산) 앰버 핀 #ffe4a3 · #e79400', h_on)
    h_v = halo(pg, 'busan')
    ok(h_v['fill'] == 'rgb(47, 142, 240)' and h_v['stroke'] == 'rgb(255, 209, 102)',
       '다녀온 출시 도시(부산)는 파란 핀 + 금색 테두리', h_v)
    note = pg.inner_text('#mapRelNote')
    ok('64개 지역' in note and '67종' in note and '56곳' in note, '지도 설명 — 출시 64개 지역(67종) · 지도에 보이는 56곳', note)
    ok(pg.get_attribute('#mapRelToggle', 'aria-pressed') == 'true', '범례 「출시 마그넷」 토글 켜짐')
    pg.screenshot(path=SHOTS + '/390-map-released.png')
    pg.click('#mapRelToggle')
    pg.wait_for_timeout(300)
    ok(pg.get_attribute('#mapRelToggle', 'aria-pressed') == 'false', '토글 누르면 꺼짐')
    ok(halo(pg, 'ulsan')['fill'] == 'rgb(255, 255, 255)', '끄면 울산도 기본 흰 핀')
    pg.click('#mapRelToggle')
    pg.wait_for_timeout(300)
    ok(pg.get_attribute('#mapRelToggle', 'aria-pressed') == 'true', '다시 켜짐')

    # ── C. 마그넷 출시·매장 탭 — 전체 ──────────────────────────────────
    print('\nC. 마그넷 출시·매장 탭 — 전체 64개 지역 · 온라인 67종 · 오프라인 146곳')
    tab_stores(pg)
    meta = pg.inner_text('#msMeta')
    ok('64개 지역' in meta and '67종' in meta and '47개 지역' in meta and '146곳' in meta and '17개 지역' in meta,
       '헤더 — 온라인 판매 64개 지역(67종) · 오프라인 매장 47개 지역 146곳', meta)
    ok(count(pg, '#msModes .ms-mode') == 3, '판매 유형 버튼 3개 (전체 · 온라인 · 오프라인)', count(pg, '#msModes .ms-mode'))
    modes = pg.evaluate("() => [...document.querySelectorAll('#msModes .ms-mode')].map(b => b.getAttribute('data-mode') + ':' + b.innerText.replace(/\\s+/g,' ').trim())")
    ok(modes == ['all:전체 64', 'online:온라인 67종', 'offline:오프라인 146곳'], '판매 유형 버튼 이름·개수', modes)
    ok('on' in pg.get_attribute('.ms-mode[data-mode="all"]', 'class'), '처음에는 전체 모드')
    ok(count(pg, '#msList .ms-city') == 64, '전체 64개 지역 카드', count(pg, '#msList .ms-city'))
    ok(count(pg, '#msList .ms-buy') == 64, '모든 지역 카드에 온라인 구매 줄 64개', count(pg, '#msList .ms-buy'))
    ok(count(pg, '#msList .ms-store') == 146, '오프라인 매장 줄 146곳', count(pg, '#msList .ms-store'))
    ok(count(pg, '#msList .ms-badge.rel') == 64, '모든 지역 카드에 🧲 출시 배지 (64)', count(pg, '#msList .ms-badge.rel'))
    ok(count(pg, '#msList .ms-badge.onl') == 17, '온라인 전용 배지 17개', count(pg, '#msList .ms-badge.onl'))
    ok(count(pg, '#msList .ms-badge.b8') == 8, '8차 신상 배지 8개 (군산·보성·부여·여주·청주·춘천·포천·해남)', count(pg, '#msList .ms-badge.b8'))
    cnt = pg.inner_text('#msCount')
    ok('64개 지역' in cnt and '온라인 67종' in cnt and '오프라인 매장 146곳' in cnt, '결과 줄 — 64개 지역 · 온라인 67종 · 오프라인 매장 146곳', cnt)
    chips = pg.evaluate("() => [...document.querySelectorAll('#msChips .ms-chip')].map(b => [b.getAttribute('data-area'), b.innerText.replace(/\\s+/g,' ').trim()])")
    ok([c[0] for c in chips] == ['전체', '대구·경북', '부산·경남', '강원', '전라·광주', '충청·대전', '수도권', '제주']
       and [c[1].split()[-1] for c in chips] == ['146', '23', '16', '28', '16', '12', '13', '38'],
       '권역 칩 8개 · 매장 수 (146·23·16·28·16·12·13·38)', chips)
    ok(count(pg, '#msList .ms-badge.got') == 1, '수집 완료 배지 1개 (부산)', count(pg, '#msList .ms-badge.got'))

    # ── D/E. 온라인 모드 — 공식 구매 링크 ─────────────────────────────
    print('\nD. 판매 유형 — 온라인 (64개 지역 · 67종 · 공식 구매 링크)')
    mode(pg, 'online')
    ok(count(pg, '#msList .ms-city') == 64, '온라인 모드 — 64개 지역 카드', count(pg, '#msList .ms-city'))
    ok(count(pg, '#msList .ms-buy') == 64, '온라인 구매 줄 64개', count(pg, '#msList .ms-buy'))
    ok(count(pg, '#msList .ms-store') == 0, '온라인 모드에서는 오프라인 매장 줄 숨김 (0)', count(pg, '#msList .ms-store'))
    ok(count(pg, '#msList .ms-buy a.ms-act.copy') == 62, '공식 홈페이지 「상품 보기」 링크 62개 (= 카탈로그 62종)', count(pg, '#msList .ms-buy a.ms-act.copy'))
    ok(count(pg, '#msList .ms-buy a.ms-act.shop') == 64, '스마트스토어 링크 64개 (지역마다 1개)', count(pg, '#msList .ms-buy a.ms-act.shop'))
    hrefs = pg.evaluate("() => [...document.querySelectorAll('#msList .ms-buy a.ms-act.copy')].map(a => a.href)")
    ok(len(hrefs) == 62 and all(h.startswith('https://aswas.co.kr/p/') for h in hrefs), '상품 링크는 전부 에즈워즈 공식 홈페이지 상품 페이지', hrefs[:3])
    ok(len(set(hrefs)) == 62, '상품 링크 62개 모두 서로 다름')
    ok(all(a.get_attribute('target') == '_blank' and 'noopener' in (a.get_attribute('rel') or '')
           for a in pg.locator('#msList .ms-buy a').all()[:10]), '구매 링크는 새 창 · noopener')
    cnt = pg.inner_text('#msCount')
    ok('64개 지역 · 67종' in cnt and '온라인 판매' in cnt, '온라인 모드 결과 줄 — 64개 지역 · 67종 온라인 판매', cnt)
    chips = pg.evaluate("() => [...document.querySelectorAll('#msChips .ms-chip')].map(b => b.innerText.replace(/\\s+/g,' ').trim())")
    ok([c.split()[-1] for c in chips] == ['64', '9', '7', '10', '14', '11', '12', '1'], '온라인 모드 권역 칩 — 지역 수 64·9·7·10·14·11·12·1', chips)
    pg.screenshot(path=SHOTS + '/390-magnet-online.png')

    # 스마트스토어 링크 href
    shop_href = pg.evaluate("() => document.querySelector('#msList .ms-buy a.ms-act.shop').href")
    ok(shop_href == 'https://smartstore.naver.com/aswas', '스마트스토어 링크 = smartstore.naver.com/aswas', shop_href)

    print('\nE. 검색 — 온라인 판매 지역 (울산 · 군산 · 제주)')
    pg.fill('#msSearch', '울산')
    pg.wait_for_timeout(450)
    ok(count(pg, '#msList .ms-city') == 1 and pg.get_attribute('#msList .ms-city', 'data-region') == 'ulsan', "온라인 모드 '울산' → 울산 1개 지역")
    ok(count(pg, '#msList .ms-badge.onl') == 1 and '온라인 전용' in pg.inner_text('#msList'), '울산 카드 — 🛒 온라인 전용 배지')
    a_ul = pg.locator('#msList .ms-buy a.ms-act.copy').first
    ok(a_ul.count() == 1 and a_ul.inner_text() == '상품 보기' and a_ul.get_attribute('href') == 'https://aswas.co.kr/p/' + urllib.parse.quote('울산-지도마그넷'),
       '울산 「상품 보기」 링크 = 공식 홈페이지 울산-지도마그넷', a_ul.get_attribute('href') if a_ul.count() else None)
    ok('온라인 판매' in pg.inner_text('#msCount') and '1개 지역' in pg.inner_text('#msCount'), '검색 결과 줄 — 1개 지역 · 1종', pg.inner_text('#msCount'))
    pg.screenshot(path=SHOTS + '/390-magnet-online-ulsan.png')

    pg.fill('#msSearch', '군산')
    pg.wait_for_timeout(450)
    ok(count(pg, '#msList .ms-city') == 1 and pg.get_attribute('#msList .ms-city', 'data-region') == 'gunsan', "온라인 모드 '군산' → 군산 1개 지역")
    ok(count(pg, '#msList .ms-buy a.ms-act.copy') == 0 and count(pg, '#msList .ms-buy a.ms-act.shop') == 1,
       '군산 — 홈페이지 상품 페이지 대신 스마트스토어 링크만')
    ok('스마트스토어에서 살 수 있어요' in pg.inner_text('#msList .ms-buy'), '군산 — 스마트스토어 안내 문구')

    pg.fill('#msSearch', '제주')
    pg.wait_for_timeout(450)
    ok(count(pg, '#msList .ms-city') == 1 and pg.get_attribute('#msList .ms-city', 'data-region') == 'jeju', "온라인 모드 '제주' → 제주 1개 지역")
    labels = pg.evaluate("() => [...document.querySelectorAll('#msList .ms-buy a.ms-act.copy')].map(a => a.innerText)")
    ok(labels == ['제주 보기', '서귀포 보기'], '제주 — 제주 보기 · 서귀포 보기 두 상품 링크', labels)
    ok('2종' in pg.inner_text('#msList .ms-city-c'), '제주 카드 — 2종 표시', pg.inner_text('#msList .ms-city-c'))
    pg.click('#msClear')
    pg.wait_for_timeout(300)

    print('\nD2. 판매 유형 — 오프라인 (47개 지역 · 146곳)')
    mode(pg, 'offline')
    ok(count(pg, '#msList .ms-city') == 47, '오프라인 모드 — 47개 지역 카드', count(pg, '#msList .ms-city'))
    ok(count(pg, '#msList .ms-buy') == 0, '오프라인 모드 — 온라인 구매 줄 없음 (0)', count(pg, '#msList .ms-buy'))
    ok(count(pg, '#msList .ms-store') == 146, '오프라인 모드 — 매장 146곳', count(pg, '#msList .ms-store'))
    ok(count(pg, '#msList .ms-badge.onl') == 0, '오프라인 모드 — 온라인 전용 지역 카드 없음')
    cnt = pg.inner_text('#msCount')
    ok('47개 지역' in cnt and '146곳' in cnt, '오프라인 모드 결과 줄 — 47개 지역 · 146곳', cnt)
    chips = pg.evaluate("() => [...document.querySelectorAll('#msChips .ms-chip')].map(b => b.innerText.replace(/\\s+/g,' ').trim())")
    ok([c.split()[-1] for c in chips] == ['146', '23', '16', '28', '16', '12', '13', '38'], '오프라인 모드 권역 칩 — 매장 수 그대로', chips)
    pg.fill('#msSearch', '안동')
    pg.wait_for_timeout(450)
    ok(count(pg, '#msList .ms-city') == 1 and count(pg, '#msList .ms-store') == 3, "오프라인 모드 '안동' → 안동 3곳", count(pg, '#msList .ms-store'))
    ok(count(pg, '#msList .ms-buy') == 0, '검색 결과에도 오프라인 모드라 온라인 줄 없음')
    copy_btn = pg.locator('#msList .ms-store .ms-act.copy').first
    ok(copy_btn.count() == 1 and copy_btn.inner_text() == '주소 복사', '[주소 복사] 버튼 그대로')
    ok(count(pg, '#msList .ms-store a.ms-act.map') == 3, '[네이버지도] 링크 3개 그대로')
    pg.fill('#msSearch', '울산')
    pg.wait_for_timeout(450)
    ok(count(pg, '#msList .ms-city') == 0 and '찾는 매장이 없어요' in pg.inner_text('#msList'),
       "오프라인 모드 '울산' → 매장 없는 온라인 전용 지역은 0개 + 빈 안내")
    pg.click('#msClear')
    pg.wait_for_timeout(300)

    # ── F. 도시 상세 시트 — 온라인 전용 도시 울산 ─────────────────────
    print('\nF. 도시 상세 시트 — 온라인 전용 도시(울산) 「안내 보기」')
    tab_seed(pg)
    pg.evaluate("() => { document.querySelector('#v-map').scrollTop = 0; }")
    click_city(pg, 'ulsan')
    pg.wait_for_timeout(2300)   # 첫 탭 = 다녀온 도시로 기록(테스트 방에만 저장)
    ok(count(pg, '#koreaSvg .city.visited') == 2, '울산 첫 탭 → 다녀온 도시(자석) 추가 (부산 + 울산 = 2)',
       count(pg, '#koreaSvg .city.visited'))
    click_city(pg, 'ulsan')
    pg.wait_for_selector('#sheet.on .city-detail', timeout=8000)
    pg.wait_for_timeout(400)
    ok(count(pg, '#sheetBody .cd-magnet') == 1 and pg.is_visible('#sheetBody .cd-magnet'), '울산 상세 시트 — 출시 마그넷 배너 보임')
    ok('온라인 전용' in pg.inner_text('#sheetBody .cd-magnet') and '오프라인 미입점' in pg.inner_text('#sheetBody .cd-magnet'),
       '배너 문구 — 온라인 전용 (오프라인 미입점)', pg.inner_text('#sheetBody .cd-magnet'))
    ok('안내 보기' in pg.inner_text('#sheetBody .cd-magnet-btn'), '버튼 이름 — 안내 보기', pg.inner_text('#sheetBody .cd-magnet-btn'))
    pg.click('#sheetBody .cd-magnet-btn')
    pg.wait_for_timeout(900)
    ok('stores' in pg.get_attribute('#v-map', 'class') and pg.is_visible('#magnetPanel'), '「안내 보기」 누르면 마그넷 탭으로 이동')
    ok(pg.input_value('#msSearch') == '울산', '검색창에 「울산」 자동 입력', pg.input_value('#msSearch'))
    ok(count(pg, '#msList .ms-city') == 1 and pg.get_attribute('#msList .ms-city', 'data-region') == 'ulsan',
       '울산 지역 카드 1개로 바로 이동')
    ok(count(pg, '#msList .ms-buy a.ms-act.copy') == 1, '울산 공식 상품 링크도 함께 보임')
    pg.screenshot(path=SHOTS + '/390-city-sheet-ulsan-jump.png')
    pg.click('#msClear')
    pg.wait_for_timeout(300)

    # ── G. 새로고침 유지 · 다른 탭 회귀 ────────────────────────────────
    print('\nG. 새로고침 유지 · 다른 탭 회귀')
    pg.click('.nav button[data-tab="home"]')
    pg.wait_for_timeout(600)
    pg.click('.nav button[data-tab="map"]')
    pg.wait_for_timeout(700)
    ok('stores' in pg.get_attribute('#v-map', 'class') and pg.is_visible('#magnetPanel'),
       '다른 탭 갔다 와도 🧲 마그넷 출시·매장 보던 상태 유지')
    tab_seed(pg)
    ok(pg.is_visible('.map-stage') and not pg.is_visible('#magnetPanel'), '🗺️ 자석 지도 누르면 지도로 복귀')
    ok(count(pg, '#koreaSvg .city.released') == 56 and count(pg, '#koreaSvg .city.visited') == 2,
       '지도 복귀 뒤에도 released 56 · visited 2 (부산·울산)')

    pg.reload()
    wait_enter(pg)
    tab_map(pg)
    ok(pg.is_visible('.map-stage') and not pg.is_visible('#magnetPanel'), '새로고침 뒤 여행 탭 기본은 🗺️ 자석 지도')
    ok(count(pg, '#koreaSvg .city.released') == 56, '새로고침 뒤에도 출시 마그넷 56곳 강조')
    tab_stores(pg)
    ok(count(pg, '#msList .ms-city') == 64 and count(pg, '#msList .ms-buy') == 64 and count(pg, '#msList .ms-store') == 146,
       '새로고침 뒤 마그넷 탭 — 64개 지역 · 온라인 64줄 · 매장 146곳')
    got_regs = pg.evaluate("() => [...document.querySelectorAll('#msList .ms-city')].filter(x => x.querySelector('.ms-badge.got')).map(x => x.getAttribute('data-region'))")
    ok(got_regs == ['busan', 'ulsan'], '새로고침 뒤 수집 완료 배지 유지 (부산·울산)', got_regs)

    for key in ['home', 'chat', 'feed', 'diary', 'cycle', 'map']:
        pg.click('.nav button[data-tab="%s"]' % key)
        pg.wait_for_timeout(650)
        live = pg.evaluate("() => { const v = document.querySelector('.view.on'); return v ? v.id : '' }")
        ok(live == 'v-' + key, '탭 %s 열림' % key, live)
    ok(count(pg, '#koreaSvg .city') == 90, '지도 90개 도시 그대로')

    # ── H. 가로 넘침 (390 · 320) ───────────────────────────────────────
    print('\nH. 390px 가로 넘침')
    pg.click('.nav button[data-tab="map"]')
    pg.wait_for_timeout(500)
    tab_seed(pg)
    ok(doc_over(pg) <= 1, '390px 자석 지도 — 문서 가로 넘침 0', doc_over(pg))
    ok(len(box_over(pg, ['.map-subtabs', '.map-bar', '.map-legend', '#mapRelNote', '.map-list'])) == 0,
       '390px 자석 지도 — 서브탭·범례·설명·목록 칸 안 넘침', box_over(pg, ['.map-subtabs', '.map-bar', '.map-legend', '#mapRelNote', '.map-list'])[:3])
    tab_stores(pg)
    ok(doc_over(pg) <= 1, '390px 마그넷 탭 — 문서 가로 넘침 0', doc_over(pg))
    ok(len(box_over(pg, ['.map-subtabs', '#magnetPanel', '.ms-hero', '.ms-modes', '.ms-search', '.ms-chips', '.ms-count', '.ms-list', '.ms-foot'])) == 0,
       '390px 마그넷 탭 — 패널 구성 칸이 화면 밖으로 안 넘침', box_over(pg, ['.map-subtabs', '#magnetPanel', '.ms-hero', '.ms-modes', '.ms-search', '.ms-chips', '.ms-count', '.ms-list', '.ms-foot'])[:3])
    sels = ['.map-subtab', '.ms-mode', '.ms-hero-t', '.ms-meta', '.ms-warn', '.ms-src', '.ms-count', '.ms-city-h', '.ms-store-tx',
            '.ms-store-n', '.ms-store-a', '.ms-store-acts', '.ms-act']
    ov = inner_over(pg, sels)
    ok(len(ov) == 0, '390px 전체 모드 — 카드·버튼·글자 잘림 0 (64개 지역 · 146곳 전수)', ov[:3])
    mode(pg, 'online')
    ov = inner_over(pg, sels)
    ok(len(ov) == 0, '390px 온라인 모드 — 카드·버튼·글자 잘림 0 (67종 전수)', ov[:3])
    pg.screenshot(path=SHOTS + '/390-magnet-online.png')
    mode(pg, 'offline')
    ov = inner_over(pg, sels)
    ok(len(ov) == 0, '390px 오프라인 모드 — 카드·버튼·글자 잘림 0 (146곳 전수)', ov[:3])

    print('\n320px 레이아웃')
    pg.set_viewport_size({'width': 320, 'height': 568})
    pg.wait_for_timeout(500)
    tab_seed(pg)
    ok(doc_over(pg) <= 1, '320px 자석 지도 — 문서 가로 넘침 0', doc_over(pg))
    ok(len(box_over(pg, ['.map-subtabs', '.map-bar', '.map-legend', '#mapRelNote', '.map-list'])) == 0,
       '320px 자석 지도 — 서브탭·범례·설명·목록 화면 밖으로 안 넘침', box_over(pg, ['.map-subtabs', '.map-bar', '.map-legend', '#mapRelNote', '.map-list'])[:3])
    ok(len(inner_over(pg, ['.map-subtab', '.map-legend', '.map-bar'])) == 0, '320px 자석 지도 — 서브탭·범례 글자 잘림 0',
       inner_over(pg, ['.map-subtab', '.map-legend', '.map-bar'])[:3])
    pg.screenshot(path=SHOTS + '/320-map-released.png')
    tab_stores(pg)
    ok(doc_over(pg) <= 1, '320px 마그넷 탭 — 문서 가로 넘침 0', doc_over(pg))
    ok(len(box_over(pg, ['.map-subtabs', '#magnetPanel', '.ms-hero', '.ms-modes', '.ms-search', '.ms-chips', '.ms-count', '.ms-list', '.ms-foot'])) == 0,
       '320px 마그넷 탭 — 구성 칸이 화면 밖으로 안 넘침', box_over(pg, ['.map-subtabs', '#magnetPanel', '.ms-hero', '.ms-modes', '.ms-search', '.ms-chips', '.ms-count', '.ms-list', '.ms-foot'])[:3])
    ov = inner_over(pg, sels)
    ok(len(ov) == 0, '320px 전체 모드 — 카드·버튼·글자 잘림 0 (64개 지역 · 146곳 전수)', ov[:3])
    mode(pg, 'online')
    ov = inner_over(pg, sels)
    ok(len(ov) == 0, '320px 온라인 모드 — 카드·버튼·글자 잘림 0 (67종 전수)', ov[:3])
    pg.screenshot(path=SHOTS + '/320-magnet-online.png')
    # 320 + 제주(2링크) · 울산(온라인 전용) · 군산(스마트스토어만)
    pg.fill('#msSearch', '제주')
    pg.wait_for_timeout(450)
    ok(count(pg, '#msList .ms-buy a.ms-act.copy') == 2 and len(inner_over(pg, sels)) == 0,
       '320px 제주 2종 버튼 잘림 0', inner_over(pg, sels)[:3])
    pg.fill('#msSearch', '울산')
    pg.wait_for_timeout(450)
    ok(count(pg, '#msList .ms-city') == 1 and len(inner_over(pg, sels)) == 0, '320px 울산 카드 잘림 0', inner_over(pg, sels)[:3])
    pg.fill('#msSearch', '군위')
    pg.wait_for_timeout(450)
    ok(count(pg, '#msList .ms-city') == 1 and count(pg, '#msList .ms-buy a.ms-act.copy') == 2 and len(inner_over(pg, sels)) == 0,
       '320px 대구·군위 2종 버튼 잘림 0', (count(pg, '#msList .ms-city'), count(pg, '#msList .ms-buy a.ms-act.copy'), inner_over(pg, sels)[:3]))
    pg.click('#msClear')
    pg.wait_for_timeout(300)
    mode(pg, 'offline')
    ov = inner_over(pg, sels)
    ok(len(ov) == 0, '320px 오프라인 모드 — 카드·버튼·글자 잘림 0 (146곳 전수)', ov[:3])
    pg.fill('#msSearch', '블링')
    pg.wait_for_timeout(450)
    ok(count(pg, '#msList .ms-store') == 1 and '블링제주' in pg.inner_text('#msList'), '320px 「블링」 검색 → 제주 블링제주')
    pg.screenshot(path=SHOTS + '/320-magnet-offline-jeju.png')
    pg.fill('#msSearch', '안동')
    pg.wait_for_timeout(450)
    ok(count(pg, '#msList .ms-store') == 3 and len(inner_over(pg, sels)) == 0, '320px 안동 3곳 카드 잘림 0', inner_over(pg, sels)[:3])
    pg.click('#msClear')
    pg.wait_for_timeout(300)

    br.close()

# ── I. 다른 방 무변경 · 오류 ───────────────────────────────────────────
print('\nI. 다른 방 무변경 · JS 오류 · 테스트 방 정리')
after_other = rest('/couple_map?select=room_code&room_code=neq.' + urllib.parse.quote(ROOM))
after_real = rest('/couple_map?select=*&room_code=eq.' + urllib.parse.quote('토끼와흑곰'))
ok(after_other == before_other, '다른 방 couple_map 행 무변경', (len(before_other), len(after_other)))
ok(after_real == before_real, '실사용 방(토끼와흑곰) couple_map 무변경', after_real)
rows = rest('/couple_map?select=city_id,visited&room_code=eq.' + ROOM)
ok(sorted(r['city_id'] for r in rows if r['visited']) == ['busan', 'ulsan'], '테스트 방 couple_map = 부산·울산 2행', rows)
ok(len(errors) == 0, 'JS 오류 0', errors[:3])

wipe_room(ROOM)
created.remove(ROOM)
left = rest('/couple_map?select=id&room_code=eq.' + ROOM)
rooms_left = rest('/couple_rooms?select=room_code&room_code=eq.' + ROOM)
ok(left == [] and rooms_left == [], '테스트 방 정리 완료', (left, rooms_left))

print('\n실패 %d' % len(fails))
for f in fails:
    print('  ❌', f)
print('스크린샷:', SHOTS)
raise SystemExit(1 if fails else 0)
