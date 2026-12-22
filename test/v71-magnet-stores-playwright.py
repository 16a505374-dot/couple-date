# -*- coding: utf-8 -*-
"""v71 「토끼와 흑곰」 여행 — 🧲 에즈워즈 지도 마그넷 오프라인 매장 탭 + 출시 마그넷 지도 강조
실브라우저(390×844 · 320×568) · 실제 Supabase 테스트 방.

  A. 서브탭 — 🗺️ 자석 지도 ↔ 🧲 오프라인 매장 (기본은 자석 지도, 지도 90개 도시 그대로)
  B. 지도 위 출시 마그넷 강조 — .city.released 43곳 · 앰버 핀 · 범례 토글 켜기/끄기
  C. 도시 상세 시트의 「🧲 오프라인 매장 N곳 · 매장 보기」 → 그 지역 검색으로 이동
  D. 오프라인 매장 탭 — 47개 지역 · 146곳 · 권역 칩 8개(전체 + 7) · 개수
  E. 권역 필터 · 실시간 검색(도시·매장명·주소·힌트) · 빈 결과 안내 · 검색어 지우기
  F. 매장 행 — 주소 · [주소 복사](클립보드 실제 값) · [네이버지도](href) · 제주(주소 미표기·힌트)
  G. 배지 — 🧲 출시 · 🆕 7차 신상(7개 지역) · ✅ 수집 완료(couple_map 방문 도시)
  H. 새로고침 유지 · 다른 탭 6개 회귀 없음 · JS 오류 0
  I. 390px / 320px 가로 넘침 0
  J. 다른 방·실사용 방(토끼와흑곰) 무변경

테스트 방(v71testXXXX)은 끝나면 지운다.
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
PORT = 8971
BASE = os.environ.get('CD_BASE', 'http://127.0.0.1:%d/index.html' % PORT)
SHOTS = os.environ.get('CD_SHOTS', '/workspace/tmp/v71shots')
os.makedirs(SHOTS, exist_ok=True)

ROOM = 'v71test%d' % random.randint(1000, 9999)
PIN = '7171'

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


def store_row(pg, name):
    return pg.locator('#msList .ms-store', has=pg.locator('.ms-store-n', has_text=name)).first


# ── 방 준비 ───────────────────────────────────────────────────────────
before_other = rest('/couple_map?select=room_code&room_code=neq.' + urllib.parse.quote(ROOM))
before_real = rest('/couple_map?select=*&room_code=eq.' + urllib.parse.quote('토끼와흑곰'))
wipe_room(ROOM)
rest('/couple_rooms', method='POST', body=[{'room_code': ROOM, 'pin': PIN, 'nick_a': '유진',
                                          'nick_b': '은지', 'start_date': '2026-07-18'}],
     prefer='return=representation')
created.append(ROOM)
# 부산은 이미 다녀온 도시로 넣어 둔다 → 「✅ 수집 완료」 배지 / 지도 파란 자석 확인용
rest('/couple_map', method='POST', body=[{'room_code': ROOM, 'city_id': 'busan', 'city_name': '부산',
                                       'visited': True, 'memo': '해운대', 'visited_at': '2026-08-02'}],
     prefer='return=representation')
print('v71 — 🧲 마그넷 오프라인 매장 탭 + 출시 마그넷 지도 강조 점검 (방 %s)' % ROOM)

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

    # ── A. 서브탭 · 기본 자석 지도 ──────────────────────────────────────
    print('\nA. 여행 서브탭 — 🗺️ 자석 지도 / 🧲 오프라인 매장')
    tab_map(pg)
    ok(count(pg, '.map-subtab') == 2, '여행 탭 안 서브탭 버튼 2개', count(pg, '.map-subtab'))
    ok('자석 지도' in pg.inner_text('#mapSubMap') and '오프라인 매장' in pg.inner_text('#mapSubStores'),
       '서브탭 이름 — 자석 지도 · 오프라인 매장', pg.inner_text('.map-subtabs'))
    ok('146' in pg.inner_text('#mapSubStores'), '오프라인 매장 서브탭에 매장 수 146', pg.inner_text('#mapSubStores'))
    ok('on' in pg.get_attribute('#mapSubMap', 'class'), '처음에는 🗺️ 자석 지도가 켜짐')
    ok(pg.is_visible('.map-stage') and pg.is_visible('#koreaSvg'), '자석 지도(90개 도시 SVG) 보임')
    ok(not pg.is_visible('#magnetPanel'), '오프라인 매장 패널은 숨김')
    ok(count(pg, '#koreaSvg .city') == 90, '지도 도시 90개 그대로', count(pg, '#koreaSvg .city'))

    # ── B. 지도 위 출시 마그넷 강조 ────────────────────────────────────
    print('\nB. 지도 위 출시 마그넷 강조 (에즈워즈 출시 지역)')
    ok(count(pg, '#koreaSvg .city.released') == 43, '.city.released = 43곳 (지도에 있는 출시 지역)',
       count(pg, '#koreaSvg .city.released'))
    ok(count(pg, '#koreaSvg .city.visited') == 1 and count(pg, '#koreaSvg .city.visited.released') == 1,
       '다녀온 부산은 released + visited', count(pg, '#koreaSvg .city.visited.released'))
    for cid, lab in [('andong', '안동'), ('gyeongju', '경주'), ('sokcho', '속초'), ('yeosu', '여수'), ('jeju', '제주'), ('seogwipo', '서귀포')]:
        ok(pg.eval_on_selector('#koreaSvg .city[data-id="%s"]' % cid, 'e => e.classList.contains("released")'),
           '%s — 출시 마그넷 지역으로 강조' % lab)
    for cid, lab in [('cheongju', '청주'), ('mokpo', '목포'), ('ulsan', '울산')]:
        ok(not pg.eval_on_selector('#koreaSvg .city[data-id="%s"]' % cid, 'e => e.classList.contains("released")'),
           '%s — 미출시(오프라인 판매처 없음)라 기본 핀' % lab)
    h_on = halo(pg, 'andong')
    ok(h_on['fill'] == 'rgb(255, 228, 163)' and h_on['stroke'] == 'rgb(231, 148, 0)',
       '출시 지역 앰버 핀 (안동 halo #ffe4a3 · #e79400)', h_on)
    h_off = halo(pg, 'cheongju')
    ok(h_off['fill'] == 'rgb(255, 255, 255)', '미출시 도시는 흰 핀 그대로 (청주)', h_off)
    h_v = halo(pg, 'busan')
    ok(h_v['fill'] == 'rgb(47, 142, 240)' and h_v['stroke'] == 'rgb(255, 209, 102)',
       '다녀온 출시 도시(부산)는 파란 핀 + 금색 테두리', h_v)
    ok(pg.get_attribute('#mapRelToggle', 'aria-pressed') == 'true' and 'on' in pg.get_attribute('#mapRelToggle', 'class'),
       '범례 「출시 마그넷」 토글 켜짐')
    note = pg.inner_text('#mapRelNote')
    ok('47개 지역' in note and '43곳' in note, '지도 설명 — 출시 47개 지역 · 지도에 보이는 43곳', note)
    pg.screenshot(path=SHOTS + '/390-map-released.png')
    ev = pg.evaluate("""() => ({
      bar: !!document.querySelector('.map-bar:not([hidden])'),
      legend: [...document.querySelectorAll('.map-legend > *')].map(x => x.textContent.trim()),
      toggleW: Math.round(document.querySelector('#mapRelToggle').getBoundingClientRect().width),
      stageH: Math.round(document.querySelector('.map-stage').getBoundingClientRect().height) })""")
    ok(ev['bar'] and any('출시 마그넷' in x for x in ev['legend']), '범례에 출시 마그넷 칩', ev['legend'])
    ok(ev['stageH'] >= 300, '지도 칸이 여전히 큰 영역 확보 (390px)', ev['stageH'])
    # 토글 끄기 → 앰버 강조 사라짐
    pg.click('#mapRelToggle')
    pg.wait_for_timeout(300)
    ok(pg.get_attribute('#mapRelToggle', 'aria-pressed') == 'false', '토글 누르면 꺼짐')
    h_off2 = halo(pg, 'andong')
    ok(h_off2['fill'] == 'rgb(255, 255, 255)' and h_off2['stroke'] == 'rgb(195, 204, 214)',
       '끄면 안동이 기본 흰 핀으로 돌아감', h_off2)
    ok('지도에 표시' in pg.inner_text('#toast') or '껐어요' in pg.inner_text('#toast'), '토글 안내 토스트', pg.inner_text('#toast'))
    pg.screenshot(path=SHOTS + '/390-map-released-off.png')
    pg.click('#mapRelToggle')
    pg.wait_for_timeout(300)
    ok(halo(pg, 'andong')['fill'] == 'rgb(255, 228, 163)', '다시 누르면 출시 마그넷 강조 복귀')

    # ── C. 도시 상세 시트 → 오프라인 매장 바로가기 ──────────────────────
    print('\nC. 도시 상세 시트 — 출시 지역 오프라인 매장 안내 · 매장 보기')
    click_city(pg, 'andong')
    pg.wait_for_timeout(2300)   # 첫 탭 = 다녀온 도시로 기록(테스트 방에만 저장)
    ok(count(pg, '#koreaSvg .city.visited') == 2, '안동 첫 탭 → 다녀온 도시(자석) 추가 (부산 + 안동 = 2)',
       count(pg, '#koreaSvg .city.visited'))
    click_city(pg, 'andong')
    pg.wait_for_selector('#sheet.on .city-detail', timeout=8000)
    pg.wait_for_timeout(400)
    ok(count(pg, '#sheetBody .cd-magnet') == 1, '도시 상세 시트에 🧲 마그넷 안내 배너')
    mt = pg.inner_text('#sheetBody .cd-magnet')
    ok('에즈워즈 지도 마그넷 출시 지역' in mt and '오프라인 매장 3곳' in mt, '안동 — 출시 지역 · 오프라인 매장 3곳', mt)
    ok(pg.inner_text('#sheetBody .cd-magnet-btn') == '매장 보기', '「매장 보기」 버튼')
    pg.screenshot(path=SHOTS + '/390-city-sheet-magnet.png')
    pg.click('#sheetBody .cd-magnet-btn')
    pg.wait_for_timeout(700)
    ok(not pg.evaluate("document.querySelector('#sheet').classList.contains('on')"), '매장 보기 → 시트 닫힘')
    ok('stores' in pg.get_attribute('#v-map', 'class') and 'on' in pg.get_attribute('#mapSubStores', 'class'),
       '🧲 오프라인 매장 서브탭으로 전환')
    ok(not pg.is_visible('.map-stage') and pg.is_visible('#magnetPanel'), '지도 숨기고 매장 패널 표시')
    ok(pg.input_value('#msSearch') == '안동', '검색창에 「안동」 자동 입력', pg.input_value('#msSearch'))
    ok(count(pg, '#msList .ms-city') == 1 and pg.get_attribute('#msList .ms-city', 'data-region') == 'andong',
       '안동 지역 카드 1개만', count(pg, '#msList .ms-city'))
    ok(count(pg, '#msList .ms-store') == 3, '안동 매장 3곳', count(pg, '#msList .ms-store'))
    hd = pg.locator('#msList .ms-city[data-region="andong"] .ms-city-h')
    ht = hd.inner_text()
    ok('🧲 출시' in ht and '✅ 수집 완료' in ht and '3곳' in ht, '안동 머리말 — 출시 · 수집 완료 · 3곳', ht)
    ok('🆕 7차 신상' not in ht, '안동은 7차 신상 아님')
    cnt_txt = pg.inner_text('#msCount')
    ok('‘안동’' in cnt_txt and '3곳' in cnt_txt and '1개 지역' in cnt_txt, '검색 결과 줄 — ‘안동’ 3곳 · 1개 지역', cnt_txt)
    ok('하회상회' in pg.inner_text('#msList') and '까치구멍집 선물보자기' in pg.inner_text('#msList') and '월영매점' in pg.inner_text('#msList'),
       '안동 3곳 이름 — 까치구멍집 · 하회상회 · 월영매점')
    pg.screenshot(path=SHOTS + '/390-stores-andong.png')

    # ── D. 오프라인 매장 탭 전체 · 권역 칩 ──────────────────────────────
    print('\nD. 오프라인 매장 탭 — 47개 지역 · 146곳 · 권역 칩')
    pg.click('#msClear')
    pg.wait_for_timeout(450)
    ok(pg.input_value('#msSearch') == '' and not pg.is_visible('#msClear'), '#msClear → 검색어 지워짐 · 지우기 버튼 숨김')
    ok(count(pg, '#msList .ms-city') == 47, '전체 47개 지역 카드', count(pg, '#msList .ms-city'))
    ok(count(pg, '#msList .ms-store') == 146, '전체 146곳 매장', count(pg, '#msList .ms-store'))
    ok('전체' in pg.inner_text('#msCount') and '146곳' in pg.inner_text('#msCount') and '47개 지역' in pg.inner_text('#msCount'),
       '결과 줄 — 전체 146곳 · 47개 지역', pg.inner_text('#msCount'))
    chips = pg.evaluate("""() => [...document.querySelectorAll('#msChips .ms-chip')].map(b => ({
      a: b.getAttribute('data-area'), t: b.textContent.trim(), on: b.classList.contains('on') }))""")
    ok([c['a'] for c in chips] == ['전체', '대구·경북', '부산·경남', '강원', '전라·광주', '충청·대전', '수도권', '제주'],
       '권역 칩 8개 — 전체 + 7개 권역', [c['a'] for c in chips])
    ok(chips[0]['on'] and not any(c['on'] for c in chips[1:]), '처음엔 「전체」 선택')
    want_n = {'전체': 146, '대구·경북': 23, '부산·경남': 16, '강원': 28, '전라·광주': 16, '충청·대전': 12, '수도권': 13, '제주': 38}
    ok(all(c['t'].endswith(str(want_n[c['a']])) for c in chips), '칩마다 매장 수 표시 (전체 146 · 대구·경북 23 … 제주 38)',
       [(c['a'], c['t']) for c in chips])
    ok('47개 지역' in pg.inner_text('#msMeta') and '146곳' in pg.inner_text('#msMeta') and '7차 신상 8종' in pg.inner_text('#msMeta'),
       '헤더 — 전국 47개 지역 · 146곳 · 7차 신상 8종 포함', pg.inner_text('#msMeta'))
    ok('재고는 방문 전 전화' in pg.inner_text('#msWarn'), '「매장별 재고는 방문 전 전화 확인 권장」 안내', pg.inner_text('#msWarn'))
    ok('2026.10.19' in pg.inner_text('#msSrc'), '출처 기준일 2026.10.19 표시', pg.inner_text('#msSrc'))
    pg.screenshot(path=SHOTS + '/390-stores-all.png')

    # 권역별 개수·지역
    for area, nreg, nst, keys in [
        ('부산·경남', 5, 16, ['busan', 'geoje', 'namhae', 'jinju', 'tongyeong']),
        ('강원', 8, 28, ['sokcho', 'gangneung', 'yeongwol', 'pyeongchang', 'yangyang', 'jeongseon', 'donghae', 'chuncheon']),
        ('대구·경북', 9, 23, ['daegu', 'gyeongju', 'mungyeong', 'ulleung', 'andong', 'pohang', 'yeongdeok', 'yeongcheon', 'uljin']),
        ('전라·광주', 9, 16, ['jeonju', 'namwon', 'gunsan', 'gwangju', 'yeosu', 'gurye', 'goheung', 'jindo', 'wando']),
        ('충청·대전', 7, 12, ['daejeon', 'chungju', 'danyang', 'jecheon', 'gongju', 'taean', 'yesan']),
        ('수도권', 8, 13, ['seoul', 'incheon', 'ganghwa', 'suwon', 'goyang', 'yongin', 'yeoju', 'pocheon']),
        ('제주', 1, 38, ['jeju']),
    ]:
        pg.click('#msChips .ms-chip[data-area="%s"]' % area)
        pg.wait_for_timeout(350)
        got_keys = pg.evaluate("() => [...document.querySelectorAll('#msList .ms-city')].map(x => x.getAttribute('data-region'))")
        ok(got_keys == keys and count(pg, '#msList .ms-store') == nst,
           '권역 %s — %d개 지역 · %d곳 (순서 포함)' % (area, nreg, nst), (got_keys, count(pg, '#msList .ms-store')))
        ok(pg.get_attribute('#msChips .ms-chip[data-area="%s"]' % area, 'class').endswith('on') and
           not pg.get_attribute('#msChips .ms-chip[data-area="전체"]', 'class').endswith('on'),
           '권역 %s 칩만 선택 표시' % area)
        ok(area in pg.inner_text('#msCount') and ('%d개 지역' % nreg) in pg.inner_text('#msCount'),
           '결과 줄 — %s %d곳 · %d개 지역' % (area, nst, nreg), pg.inner_text('#msCount'))
    pg.screenshot(path=SHOTS + '/390-stores-jeju.png')

    # ── F. 매장 행 — 주소 · 주소 복사 · 네이버지도 (제주 포함) ─────────────
    print('\nF. 매장 행 — 주소 · [주소 복사] · [네이버지도]')
    # 제주: 주소 미표기 · 힌트 · 이름 검색 링크
    je = pg.locator('#msList .ms-city[data-region="jeju"]')
    ok('안녕성산' in je.inner_text() and '아쿠아플라넷' in je.inner_text() and '제스토리' in je.inner_text() and
       '88스토어' in je.inner_text(), '제주 38곳 공식 매장명 모두 표시(안녕성산 … 제스토리)')
    ok(count(pg, '#msList .ms-city[data-region="jeju"] .ms-store') == 38, '제주 매장 행 38개')
    ok(je.locator('.ms-store-a.none').count() == 31, '제주 매장 대부분 「주소는 공식 공지에 미표기」 안내', je.locator('.ms-store-a.none').count())
    bl = je.locator('.ms-store', has_text='블링제주')
    btxt = bl.inner_text()
    ok('위치 힌트: 동문로 4 신협상가 2호' in btxt and '도로명 주소는 공식 공지에 미표기' in btxt, '블링제주 — 위치 힌트(동문로 4 신협상가 2호)', btxt)
    ok(bl.locator('.ms-act.copy').count() == 0 and bl.locator('.ms-act.map').count() == 1,
       '주소 없는 매장은 [네이버지도]만 (주소 복사 없음)')
    href = bl.locator('.ms-act.map').get_attribute('href')
    ok(href == 'https://map.naver.com/p/search/' + urllib.parse.quote('제주 블링제주', safe=''),
       '네이버지도 링크 — 지역+매장명 검색', href)
    ok(bl.locator('.ms-act.map').get_attribute('target') == '_blank' and
       'noopener' in bl.locator('.ms-act.map').get_attribute('rel'), '네이버지도 링크 새 창 + noopener')
    ok(je.locator('.ms-badge.got').count() == 0, '제주 — 아직 수집 전이라 수집 완료 배지 없음')

    # 강원 + 검색 '라미' → 라미상점 1곳
    pg.click('#msChips .ms-chip[data-area="강원"]')
    pg.fill('#msSearch', '라미')
    pg.wait_for_timeout(450)
    ok(count(pg, '#msList .ms-city') == 1 and count(pg, '#msList .ms-store') == 1 and '라미상점' in pg.inner_text('#msList'),
       '실시간 검색 — 강원 + 「라미」 → 라미상점 1곳', pg.inner_text('#msCount'))
    ok('‘라미’' in pg.inner_text('#msCount') and '1곳' in pg.inner_text('#msCount'), '검색 결과 줄에 검색어 표시', pg.inner_text('#msCount'))
    row = store_row(pg, '라미상점')
    ok('강원특별자치도 강릉시 강릉대로 186 2층' in row.inner_text(), '라미상점 주소 표시')
    href = row.locator('.ms-act.map').get_attribute('href')
    ok(href == 'https://map.naver.com/p/search/' + urllib.parse.quote('라미상점 강원특별자치도 강릉시 강릉대로 186 2층', safe=''),
       '네이버지도 링크 — 매장명 + 도로명 주소', href)
    ok(row.locator('.ms-act.copy').inner_text() == '주소 복사' and row.locator('.ms-act.map').inner_text() == '네이버지도',
       '매장 행 버튼 — [주소 복사] · [네이버지도]')
    row.locator('.ms-act.copy').click()
    pg.wait_for_timeout(500)
    clip = pg.evaluate("() => navigator.clipboard.readText()")
    ok(clip == '강원특별자치도 강릉시 강릉대로 186 2층', '주소 복사 → 클립보드에 도로명 주소', clip)
    ok('주소를 복사했어요' in pg.inner_text('#toast'), '복사 토스트 안내', pg.inner_text('#toast'))

    # 강원 + 검색 '커피' → 없음 안내
    pg.fill('#msSearch', '커피')
    pg.wait_for_timeout(450)
    ok(count(pg, '#msList .ms-city') == 0 and count(pg, '#msList .ms-empty') == 1 and '찾는 매장이 없어요' in pg.inner_text('#msList'),
       '결과 없음 → 「찾는 매장이 없어요」 안내')
    ok('검색 결과 0곳' in pg.inner_text('#msCount'), '결과 줄 — 검색 결과 0곳', pg.inner_text('#msCount'))
    pg.screenshot(path=SHOTS + '/390-stores-empty.png')

    # 전체 + 검색 '하회' → 안동 하회상회 1곳만
    pg.click('#msChips .ms-chip[data-area="전체"]')
    pg.fill('#msSearch', '하회')
    pg.wait_for_timeout(450)
    ok(count(pg, '#msList .ms-city') == 1 and count(pg, '#msList .ms-store') == 1, '전체 + 「하회」 → 안동 1곳만')
    hrow = store_row(pg, '하회상회')
    ok('풍천면 전서로 214-6' in hrow.inner_text(), '하회상회 주소')
    hrow.locator('.ms-act.copy').click()
    pg.wait_for_timeout(500)
    clip = pg.evaluate("() => navigator.clipboard.readText()")
    ok(clip == '경상북도 안동시 풍천면 전서로 214-6', '하회상회 주소 복사 → 클립보드', clip)
    pg.screenshot(path=SHOTS + '/390-stores-search.png')

    # 검색 '작은별' → 부산(주소 미표기) + 전주(주소 있음) 2곳
    pg.fill('#msSearch', '작은별')
    pg.wait_for_timeout(450)
    ok(count(pg, '#msList .ms-store') == 2, '「작은별」 검색 → 부산·전주 2곳', count(pg, '#msList .ms-store'))
    brow = pg.locator('#msList .ms-city[data-region="busan"] .ms-store', has_text='작은별')
    ok('주소는 공식 공지에 미표기' in brow.inner_text() and brow.locator('.ms-act.copy').count() == 0,
       '부산 작은별 — 공식 공지에 주소 미표기 안내', brow.inner_text() if brow.count() else '')
    ok(brow.locator('.ms-act.map').get_attribute('href') == 'https://map.naver.com/p/search/' + urllib.parse.quote('부산 작은별', safe=''),
       '부산 작은별 — 지역+매장명으로 네이버지도 검색')

    # 검색: 지역명 '경주' → 9곳 / 주소 '구룡포' → 포항 3곳 / 매장 '서점' → 울진 서점 오브덕
    pg.fill('#msSearch', '경주')
    pg.wait_for_timeout(400)
    ok(count(pg, '#msList .ms-city') == 1 and count(pg, '#msList .ms-store') == 9, '「경주」 → 경주 9곳', count(pg, '#msList .ms-store'))
    pg.fill('#msSearch', '구룡포')
    pg.wait_for_timeout(400)
    ok(count(pg, '#msList .ms-city') == 1 and pg.get_attribute('#msList .ms-city', 'data-region') == 'pohang' and
       count(pg, '#msList .ms-store') == 3, '주소 검색 「구룡포」 → 포항 3곳', count(pg, '#msList .ms-store'))
    pg.fill('#msSearch', '서점')
    pg.wait_for_timeout(400)
    ok(count(pg, '#msList .ms-store') == 1 and '서점 오브덕' in pg.inner_text('#msList'), '「서점」 → 울진 서점 오브덕')
    pg.click('#msClear')
    pg.wait_for_timeout(400)

    # ── G. 배지 — 출시 · 7차 신상 · 수집 완료 ───────────────────────────
    print('\nG. 배지 — 🧲 출시 · 🆕 7차 신상 · ✅ 수집 완료')
    ok(count(pg, '#msList .ms-badge.rel') == 47, '모든 지역 카드에 🧲 출시 배지 (47)', count(pg, '#msList .ms-badge.rel'))
    new_regs = pg.evaluate("() => [...document.querySelectorAll('#msList .ms-city')].filter(x => x.querySelector('.ms-badge.new')).map(x => x.getAttribute('data-region'))")
    ok(new_regs == ['daegu', 'yeongcheon', 'uljin', 'tongyeong', 'donghae', 'gwangju', 'daejeon'],
       '🆕 7차 신상 배지 = 7개 지역 (대구·군위·영천·울진·통영·동해·광주·대전 — 7차 신상 8종)', new_regs)
    got_regs = pg.evaluate("() => [...document.querySelectorAll('#msList .ms-city')].filter(x => x.querySelector('.ms-badge.got')).map(x => x.getAttribute('data-region'))")
    ok(got_regs == ['andong', 'busan'], '✅ 수집 완료 배지 = 다녀온 도시(안동·부산) 2곳', got_regs)
    ok('✅ 수집 완료' in pg.inner_text('#msList .ms-city[data-region="busan"] .ms-city-h'), '부산 머리말에 「수집 완료」')
    ok('✅ 수집 완료' not in pg.inner_text('#msList .ms-city[data-region="geoje"] .ms-city-h'), '거제(안 간 곳)에는 수집 완료 없음')
    pg.locator('#msList .ms-city[data-region="busan"]').scroll_into_view_if_needed()
    pg.wait_for_timeout(250)
    pg.screenshot(path=SHOTS + '/390-stores-badges.png')

    # ── E/H. 탭 유지 · 새로고침 ─────────────────────────────────────────
    print('\nH. 새로고침 유지 · 다른 탭 회귀')
    pg.evaluate("() => { document.querySelector('#v-map').scrollTop = 0; }")
    pg.click('.nav button[data-tab="home"]')
    pg.wait_for_timeout(600)
    pg.click('.nav button[data-tab="map"]')
    pg.wait_for_timeout(700)
    ok('stores' in pg.get_attribute('#v-map', 'class') and pg.is_visible('#magnetPanel'),
       '다른 탭 갔다 와도 🧲 오프라인 매장 보던 상태 유지')
    tab_seed(pg)
    ok(pg.is_visible('.map-stage') and not pg.is_visible('#magnetPanel'), '🗺️ 자석 지도 누르면 지도로 복귀')
    ok(count(pg, '#koreaSvg .city.released') == 43 and count(pg, '#koreaSvg .city.visited') == 2,
       '지도 복귀 뒤에도 released 43 · visited 2 (부산·안동)')

    pg.reload()
    wait_enter(pg)
    tab_map(pg)
    ok(pg.is_visible('.map-stage') and not pg.is_visible('#magnetPanel'), '새로고침 뒤 여행 탭 기본은 🗺️ 자석 지도')
    ok(count(pg, '#koreaSvg .city.released') == 43, '새로고침 뒤에도 출시 마그넷 43곳 강조')
    ok(count(pg, '#koreaSvg .city.visited') == 2, '새로고침 뒤 다녀온 도시 2곳 유지(부산·안동)', count(pg, '#koreaSvg .city.visited'))
    ok(pg.get_attribute('#mapRelToggle', 'aria-pressed') == 'true', '새로고침 뒤 출시 마그넷 토글 기본 켜짐')
    tab_stores(pg)
    got_regs = pg.evaluate("() => [...document.querySelectorAll('#msList .ms-city')].filter(x => x.querySelector('.ms-badge.got')).map(x => x.getAttribute('data-region'))")
    ok(got_regs == ['andong', 'busan'], '새로고침 뒤 오프라인 매장 탭 수집 완료 배지 유지', got_regs)

    # 다른 탭 6개 회귀
    for key in ['home', 'chat', 'feed', 'diary', 'cycle', 'map']:
        pg.click('.nav button[data-tab="%s"]' % key)
        pg.wait_for_timeout(650)
        live = pg.evaluate("() => { const v = document.querySelector('.view.on'); return v ? v.id : '' }")
        ok(live == 'v-' + key, '탭 %s 열림' % key, live)
    ok(count(pg, '#koreaSvg .city') == 90, '지도 90개 도시 그대로')

    # ── I. 390px 가로 넘침 ─────────────────────────────────────────────
    print('\nI. 390px 가로 넘침')
    pg.click('.nav button[data-tab="map"]')
    pg.wait_for_timeout(500)
    tab_seed(pg)
    ok(doc_over(pg) <= 1, '390px 자석 지도 — 문서 가로 넘침 0', doc_over(pg))
    ok(len(box_over(pg, ['.map-subtabs', '.map-bar', '.map-legend', '#mapRelNote', '.map-list'])) == 0,
       '390px 자석 지도 — 서브탭·범례·설명·목록 칸 안 넘침', box_over(pg, ['.map-subtabs', '.map-bar', '.map-legend', '#mapRelNote', '.map-list']))
    tab_stores(pg)
    ok(doc_over(pg) <= 1, '390px 오프라인 매장 — 문서 가로 넘침 0', doc_over(pg))
    ok(len(box_over(pg, ['.map-subtabs', '#magnetPanel', '.ms-hero', '.ms-search', '.ms-chips', '.ms-count', '.ms-list', '.ms-foot'])) == 0,
       '390px 오프라인 매장 — 패널 구성 칸이 화면 밖으로 안 넘침', box_over(pg, ['.map-subtabs', '#magnetPanel', '.ms-hero', '.ms-search', '.ms-chips', '.ms-count', '.ms-list', '.ms-foot']))
    ok(len(inner_over(pg, ['.map-subtab', '.ms-hero-t', '.ms-meta', '.ms-warn', '.ms-src', '.ms-count', '.ms-city-h', '.ms-store-tx', '.ms-store-n', '.ms-store-a', '.ms-store-acts', '.ms-act'])) == 0,
       '390px 오프라인 매장 — 카드·버튼·글자 잘림 0 (146곳 전수)', inner_over(pg, ['.ms-hero-t', '.ms-meta', '.ms-warn', '.ms-src', '.ms-count', '.ms-city-h', '.ms-store-tx', '.ms-store-n', '.ms-store-a', '.ms-store-acts', '.ms-act'])[:4])
    ok(pg.evaluate("(() => { const b = document.querySelector('.ms-chips'); return b.scrollWidth >= b.clientWidth && Math.round(b.getBoundingClientRect().right) <= window.innerWidth; })()"),
       '390px 권역 칩 줄은 가로 스크롤(화면 밖으로 안 샘)')

    # ── 320px ──────────────────────────────────────────────────────────
    print('\n320px 레이아웃')
    pg.set_viewport_size({'width': 320, 'height': 568})
    pg.wait_for_timeout(500)
    tab_seed(pg)
    ok(doc_over(pg) <= 1, '320px 자석 지도 — 문서 가로 넘침 0', doc_over(pg))
    ok(len(box_over(pg, ['.map-subtabs', '.map-bar', '.map-legend', '#mapRelNote', '.map-list'])) == 0,
       '320px 자석 지도 — 서브탭·범례·설명·목록 화면 밖으로 안 넘침', box_over(pg, ['.map-subtabs', '.map-bar', '.map-legend', '#mapRelNote', '.map-list']))
    ok(len(inner_over(pg, ['.map-subtab', '.map-legend', '.map-bar'])) == 0, '320px 자석 지도 — 서브탭·범례 글자 잘림 0',
       inner_over(pg, ['.map-subtab', '.map-legend', '.map-bar']))
    pg.screenshot(path=SHOTS + '/320-map-released.png')
    tab_stores(pg)
    ok(doc_over(pg) <= 1, '320px 오프라인 매장 — 문서 가로 넘침 0', doc_over(pg))
    ok(len(box_over(pg, ['.map-subtabs', '#magnetPanel', '.ms-hero', '.ms-search', '.ms-chips', '.ms-count', '.ms-list', '.ms-foot'])) == 0,
       '320px 오프라인 매장 — 구성 칸이 화면 밖으로 안 넘침', box_over(pg, ['.map-subtabs', '#magnetPanel', '.ms-hero', '.ms-search', '.ms-chips', '.ms-count', '.ms-list', '.ms-foot']))
    ov3 = inner_over(pg, ['.ms-hero-t', '.ms-meta', '.ms-warn', '.ms-src', '.ms-count', '.ms-city-h', '.ms-store-tx', '.ms-store-n', '.ms-store-a', '.ms-store-acts', '.ms-act'])
    ok(len(ov3) == 0, '320px 오프라인 매장 — 카드·버튼·글자 잘림 0 (146곳 전수)', ov3[:4])
    ok(len(inner_over(pg, ['.map-subtab'])) == 0, '320px 서브탭 두 칸 글자 잘림 0', inner_over(pg, ['.map-subtab']))
    pg.screenshot(path=SHOTS + '/320-stores-all.png')
    # 320 + 제주(긴 힌트) + 안동 검색
    pg.fill('#msSearch', '블링')
    pg.wait_for_timeout(450)
    ok(count(pg, '#msList .ms-store') == 1 and '블링제주' in pg.inner_text('#msList'), '320px 「블링」 검색 → 제주 블링제주')
    ok(doc_over(pg) <= 1 and len(inner_over(pg, ['.ms-city-h', '.ms-store-tx', '.ms-store-n', '.ms-store-a', '.ms-store-acts'])) == 0,
       '320px 제주 힌트 줄 잘림·넘침 0', inner_over(pg, ['.ms-store-a']))
    pg.screenshot(path=SHOTS + '/320-stores-jeju-hint.png')
    pg.fill('#msSearch', '안동')
    pg.wait_for_timeout(450)
    ok(count(pg, '#msList .ms-store') == 3 and len(inner_over(pg, ['.ms-city-h', '.ms-store-tx', '.ms-store-n', '.ms-store-a', '.ms-store-acts', '.ms-act'])) == 0,
       '320px 안동 3곳 카드 잘림 0')
    pg.screenshot(path=SHOTS + '/320-stores-andong.png')
    pg.click('#msClear')
    pg.wait_for_timeout(300)

    br.close()

# ── J. 다른 방 무변경 · 오류 ───────────────────────────────────────────
print('\nJ. 다른 방 무변경 · JS 오류 · 테스트 방 정리')
after_other = rest('/couple_map?select=room_code&room_code=neq.' + urllib.parse.quote(ROOM))
after_real = rest('/couple_map?select=*&room_code=eq.' + urllib.parse.quote('토끼와흑곰'))
ok(after_other == before_other, '다른 방 couple_map 행 무변경', (len(before_other), len(after_other)))
ok(after_real == before_real, '실사용 방(토끼와흑곰) couple_map 무변경', after_real)
rows = rest('/couple_map?select=city_id,visited&room_code=eq.' + ROOM)
ok(sorted(r['city_id'] for r in rows if r['visited']) == ['andong', 'busan'], '테스트 방 couple_map = 부산·안동 2행', rows)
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
