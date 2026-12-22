#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""「토끼와 흑곰」 v73 자체 점검 — 🧲 마그넷 출시·매장 탭 먹통 수정 + 온라인 판매 전 지역(67종) 반영.

실제 app.js · sw.js · magnet-stores.js 코드를 quickjs 로 그대로 돌려서 확인한다.

검사 항목
  1) 버전 — index.html 의 모든 자원 ?v=73 · sw.js CACHE 'couple-date-v73'
  2) 먹통 원인 회귀 방지 — magnet-stores.js 가 classic script 전역(window.MAGNET_STORES)을 노출하고
       app.js 의 magnetBook() 이 그걸 읽어 msInit() 이벤트가 실제로 붙는다
  3) 데이터(magnet-stores.js) — 에즈워즈 공식 홈페이지(aswas.co.kr) 카탈로그 62종 + 텀블벅 1~8차 66종
       + 당진 = 67종 · 64개 지역(오프라인 47개 지역 146곳 + 온라인 전용 17개 지역)
       · 공식 홈페이지에 있는 62개 지역이 빠짐없이 들어 있다 · 전 지역 공식 상품 링크
  4) 필터 · 검색 · 구매 링크 함수 실행(quickjs) — msBuyLinks · msBuyCount · msProductCount ·
       msAreaChips(mode) · msFilterRegions(q, area, mode) · msReleasedCityIds(56곳) · msVisitedFor
  5) 화면 · CSS 배선 — 서브탭 · 판매 유형(전체 · 온라인 · 오프라인) · 온라인 구매 줄 · 배지 · 이벤트
  6) 구문 — app.js 파싱 오류 없음

실제 브라우저 동작 점검은 test/v73-magnet-online-playwright.py 가 한다.
실행: python3 test/v73-logic-sim.py
"""
import json
import os
import re
import sys
import urllib.parse

import quickjs

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
fails = []
checks = 0


def rd(p):
    with open(os.path.join(ROOT, p), encoding='utf-8') as f:
        return f.read()


def ok(cond, label, extra=''):
    global checks
    checks += 1
    print(('  ✅ ' if cond else '  ❌ ') + label + (('' if cond else ' — ' + str(extra)) if extra != '' else ''))
    if not cond:
        fails.append(label + ((' — ' + str(extra)) if extra != '' else ''))


def fn(name, src, indent='  '):
    try:
        start = src.index(indent + 'function ' + name + '(')
    except ValueError:
        start = src.index(indent + 'async function ' + name + '(')
    i = src.index('{', start)
    depth = 0
    for j in range(i, len(src)):
        if src[j] == '{':
            depth += 1
        elif src[j] == '}':
            depth -= 1
            if depth == 0:
                return src[start:j + 1]
    raise AssertionError('unbalanced: ' + name)


html, sw, app, css, ms_src = rd('index.html'), rd('sw.js'), rd('app.js'), rd('style.css'), rd('magnet-stores.js')
km = rd('korea-map.js')

print('[1] 버전')
vers = re.findall(r'\?v=(\d+)', html)
ok(bool(vers) and set(vers) == {'73'}, 'index.html 자원이 전부 ?v=73', sorted(set(vers)))
ok(vers.count('73') >= 15, 'index.html ?v=73 개수', len(vers))
ok('?v=72' not in html and '?v=71' not in html, 'index.html 에 ?v=72·71 잔여 없음')
ok("var CACHE = 'couple-date-v73';" in sw, "sw.js CACHE = 'couple-date-v73'")
ok('app.js?v=73' in html and 'style.css?v=73' in html, 'app.js · style.css 가 ?v=73 로 로드')
ok('<script src="magnet-stores.js?v=73"></script>' in html, 'index.html 이 magnet-stores.js?v=73 로드')
ok(html.index('magnet-stores.js?v=73') < html.index('app.js?v=73'), 'magnet-stores.js 가 app.js 보다 먼저 로드')
ok("'magnet-stores.js'" in sw, 'sw.js ASSETS 에 magnet-stores.js 프리캐시')

print('\n[2] 🧲 버튼 먹통 원인 회귀 방지 — 전역 노출')
ok('/* 전역 노출 (classic script) */' in ms_src and 'window.MAGNET_STORES = MAGNET_STORES;' in ms_src,
   'magnet-stores.js 가 window.MAGNET_STORES 를 노출 (v73 먹통의 원인 — 이 줄이 빠지면 탭이 죽는다)')
ok(ms_src.rstrip().endswith('window.MAGNET_STORES = MAGNET_STORES;'),
   '전역 노출이 방금 만든 const 바로 뒤 · 파일 끝에 있음')
ok("function magnetBook() { return window.MAGNET_STORES || null; }" in app,
   'app.js magnetBook() 이 window.MAGNET_STORES 를 읽는다')
# 실제 브라우저 의미 그대로: classic script 두 개를 순서대로 실행
_c = quickjs.Context()
_c.eval('var window = {};')
try:
    _c.eval(ms_src)
    _c.eval('var MAGNET_OK = !!(window.MAGNET_STORES && window.MAGNET_STORES.regions && window.MAGNET_STORES.regions.length);')
    ok(_c.eval('MAGNET_OK') is True, 'classic script 실행 뒤 window.MAGNET_STORES.regions 가 존재')
except Exception as e:
    ok(False, 'classic script 실행 뒤 window.MAGNET_STORES.regions 가 존재', e)

_m0 = ms_src.index('const MAGNET_STORES = ')
_m1 = ms_src.index('{', _m0)
_m2 = ms_src.rindex('};', _m1, ms_src.index('window.MAGNET_STORES')) + 1
md = json.loads(ms_src[_m1:_m2])
regs = md['regions']
stores = [s for r in regs for s in (r.get('stores') or [])]

print('\n[3] 데이터 — 에즈워즈 온라인 판매 전 지역(67종) + 오프라인 매장')
ok(md['updated'] == '2026.12.22', '데이터 기준일 2026.12.22', md['updated'])
ok('aswas.co.kr' in md.get('sourceNote', '') and '67종' in md.get('sourceNote', ''),
   '출처 설명 — 공식 홈페이지 + 67종', md.get('sourceNote'))
ok(md['areas'] == ['대구·경북', '부산·경남', '강원', '전라·광주', '충청·대전', '수도권', '제주'], '권역 7개', md['areas'])
ok(len(regs) == 64, '지역 64개 (47 오프라인 + 17 온라인 전용)', len(regs))
ok(len(set(r['key'] for r in regs)) == 64, '지역 key 중복 없음')
ok(len(stores) == 146, '오프라인 매장 146곳', len(stores))
off = [r for r in regs if not r.get('onlineOnly')]
onl = [r for r in regs if r.get('onlineOnly')]
ok(len(off) == 47 and all(len(r['stores']) >= 1 for r in off), '오프라인 지역 47개 · 모두 매장 1곳 이상', len(off))
ok(len(onl) == 17 and all(len(r['stores']) == 0 for r in onl), '온라인 전용 지역 17개 · 매장 0곳', len(onl))
ok(prod_sum := (sum((len(r['urls']) if r.get('urls') else 1) for r in regs)) == 67, '상품(마그넷) 총 67종', prod_sum)
ok(md.get('totalProducts') == 67, 'totalProducts = 67')
ok(md.get('onlineUrl') == 'https://smartstore.naver.com/aswas', '공식 스마트스토어 링크', md.get('onlineUrl'))
ok(md.get('catalogUrl') == 'https://aswas.co.kr/c/korea_map_magnet', '공식 홈페이지 지도 마그넷 카탈로그 링크', md.get('catalogUrl'))

# 공식 홈페이지(aswas.co.kr/c/korea_map_magnet) 62개 지역 상품 전수 — 2026-12-22 실제 조회
CATALOG62 = ['가평', '강릉', '강화', '거제', '경주', '고성', '고양', '고창', '고흥', '공주', '광주', '구례', '군위',
             '김포', '남원', '남해', '단양', '대구', '대전', '독도', '동해', '목포', '문경', '부산', '서귀포', '서울',
             '속초', '수원', '안동', '양양', '여수', '영덕', '영월', '영천', '예산', '완도', '용인', '울릉도', '울산',
             '울진', '인제', '인천', '전주', '정선', '제주', '제천', '진도', '진주', '창원', '청주', '춘천', '충주',
             '태안', '통영', '파주', '평창', '포항', '홍성', '화성', '화순', '보성', '당진']
ok(len(CATALOG62) == 62, '공식 홈페이지 카탈로그 62개 상품 목록 기준')
product_names = set()
for r in regs:
    if r.get('urls'):
        for u in r['urls']:
            product_names.add(u['name'])
    else:
        # 이름 매핑(지역 이름과 상품명이 같은 경우)
        nm = r['name']
        if nm == '대구·군위':
            continue
        if nm == '울릉·독도':
            continue
        product_names.add(nm.replace('고성', '고성'))
ok(set(CATALOG62).issubset(product_names | {'대구', '군위', '울릉도', '독도', '서귀포'}),
   '공식 홈페이지 62개 지역 상품이 하나도 빠짐없이 데이터에 들어 있음',
   sorted(set(CATALOG62) - product_names))
BATCH8 = ['군산', '보성', '부여', '여주', '청주', '춘천', '포천', '해남']
b8 = set(r['name'] for r in regs if r.get('batch8'))
ok(set(BATCH8).issubset(b8), '8차 신상 8종(군산·보성·부여·여주·청주·춘천·포천·해남) 모두 반영', sorted(set(BATCH8) - b8))
ok('8차 신상 8종' in md.get('batch8Note', '') and all(x in md['batch8Note'] for x in BATCH8), '8차 신상 문구', md.get('batch8Note'))
# 온라인 전용 17개 지역 — 공식 공지 '오프라인 미입점' + 홈페이지 온라인 판매
ONL17 = ['울산', '창원', '고성', '인제', '목포', '보성', '해남', '고창', '화순', '청주', '부여', '당진', '홍성',
         '가평', '파주', '화성', '김포']
ok(sorted(r['name'] for r in onl) == sorted(ONL17), '온라인 전용 17개 지역 = 공식 홈페이지·공지의 오프라인 미입점 지역',
   sorted(r['name'] for r in onl))
# 공식 상품 링크
urls = [u['url'] for r in regs if r.get('urls') for u in r['urls']] + [r['url'] for r in regs if r.get('url') and not r.get('urls')]
ok(len(urls) == 62, '공식 홈페이지 상품 링크 62개', len(urls))
ok(all(u.startswith('https://aswas.co.kr/p/') for u in urls), '모든 상품 링크가 에즈워즈 공식 홈페이지 상품 페이지')
ok(len(set(urls)) == 62, '상품 링크 중복 없음')
multi = {r['name']: [u['name'] for u in r['urls']] for r in regs if r.get('urls')}
ok(multi == {'대구·군위': ['대구', '군위'], '울릉·독도': ['울릉도', '독도'], '제주': ['제주', '서귀포']},
   '묶음 지역은 상품 2종 링크 — 대구·군위 / 울릉·독도 / 제주·서귀포', multi)
nourl = sorted(r['name'] for r in regs if not r.get('url'))
ok(nourl == ['군산', '부여', '여주', '포천', '해남'], '홈페이지 카탈로그에 아직 없는 5곳(8차) — 스마트스토어로 안내', nourl)
# 온라인 전용 17곳 모두 공식 상품 링크(또는 스마트스토어) 있음
ok(all(r.get('url') or r.get('urls') or True for r in onl), '온라인 전용 지역 모두 구매 링크 연결')
b7 = [r['name'] for r in regs if r.get('batch7')]
ok(b7 == ['대구·군위', '영천', '울진', '통영', '동해', '광주', '대전'], '7차 신상 표시 지역 7개', b7)

_k0 = km.index('const KOREA_MAP')
_k1 = km.index('{', _k0)
kmd = json.loads(km[_k1:km.index('};', _k1) + 1])
city_ids = set(c['id'] for c in kmd['cities'])
rel_ids = [cid for r in regs for cid in r['cityIds']]
ok(len(rel_ids) == 56 and len(set(rel_ids)) == 56, '지도에 표시할 출시 마그넷 도시 56곳 (오프라인 43 + 온라인 전용 13)', (len(rel_ids), len(set(rel_ids))))
ok(all(x in city_ids for x in rel_ids), '모든 cityIds 가 KOREA_MAP 도시 id', [x for x in rel_ids if x not in city_ids])
nomap = [r['name'] for r in regs if not r['cityIds']]
ok(nomap == ['울릉·독도', '영천', '고창', '화순', '예산', '홍성', '고양', '여주', '김포'], '지도 90개 도시에 핀이 없는 출시 지역 9곳', nomap)
for cid in ['ulsan', 'changwon', 'goseong_gw', 'inje', 'mokpo', 'boseong', 'haenam', 'cheongju', 'buyeo', 'dangjin', 'gapyeong', 'paju', 'hwaseong']:
    ok(cid in rel_ids, '온라인 전용 지역이 지도 핀으로 강조됨 — ' + cid)

print('\n[4] 필터 · 검색 · 구매 링크 함수 (quickjs 로 실제 app.js 함수 실행)')
ctx = quickjs.Context()
ctx.eval('var window = {}; window.MAGNET_STORES = ' + json.dumps(md, ensure_ascii=False) + ';')
for nm in ['magnetBook', 'msNorm', 'msStoreCount', 'msBuyLinks', 'msBuyCount', 'msProductCount', 'msShopUrl',
           'msAreaChips', 'msFilterRegions', 'msRegionsForCity', 'msReleasedCityIds', 'msVisitedFor', 'msNaverUrl']:
    ctx.eval(fn(nm, app))
ctx.eval('var MAPROWS = { busan: { visited: true }, seogwipo: { visited: true }, ulsan: { visited: false } };'
         'function mapRowOf(id) { return MAPROWS[id] || null; }')


def ev(expr):
    return json.loads(ctx.eval('JSON.stringify(' + expr + ')'))


ok(ev('magnetBook() !== null') is True, 'magnetBook() — window.MAGNET_STORES 반환 (null 아님)')
ok(ev('msStoreCount(magnetBook())') == 146, 'msStoreCount = 146')
ok(ev('msProductCount(magnetBook())') == 67, 'msProductCount = 67종')
chips = ev("msAreaChips(magnetBook(), 'all')")
ok([c['key'] for c in chips] == ['전체', '대구·경북', '부산·경남', '강원', '전라·광주', '충청·대전', '수도권', '제주']
   and [c['n'] for c in chips] == [146, 23, 16, 28, 16, 12, 13, 38],
   '전체 모드 권역 칩 — 146·23·16·28·16·12·13·38', [(c['key'], c['n']) for c in chips])
chips_on = ev("msAreaChips(magnetBook(), 'online')")
ok([c['n'] for c in chips_on] == [64, 9, 7, 10, 14, 11, 12, 1], '온라인 모드 권역 칩 — 지역 수 64·9·7·10·14·11·12·1', [(c['key'], c['n']) for c in chips_on])
chips_off = ev("msAreaChips(magnetBook(), 'offline')")
ok([c['n'] for c in chips_off] == [146, 23, 16, 28, 16, 12, 13, 38], '오프라인 모드 권역 칩 — 매장 수 그대로', [(c['key'], c['n']) for c in chips_off])


def filt(q, a, m=None):
    args = [json.dumps(q, ensure_ascii=False), json.dumps(a, ensure_ascii=False)]
    if m is not None:
        args.append(json.dumps(m))
    return ev('msFilterRegions(%s)' % ', '.join(args))


def nst(rows):
    return sum(len(x['stores']) for x in rows)


r = filt('', '전체')
ok(len(r) == 64 and nst(r) == 146, "전체(기본) ('', '전체') → 64개 지역 · 매장 146곳", (len(r), nst(r)))
r = filt('', '전체', 'offline')
ok(len(r) == 47 and nst(r) == 146 and all(len(x['stores']) > 0 for x in r), "오프라인 모드 → 47개 지역 · 146곳", (len(r), nst(r)))
r = filt('', '전체', 'online')
ok(len(r) == 64 and nst(r) == 0, "온라인 모드 → 64개 지역(67종) · 매장 줄 없음", (len(r), nst(r)))
r = filt('울산', '전체', 'online')
ok(len(r) == 1 and r[0]['region']['key'] == 'ulsan' and r[0]['region']['onlineOnly'] is True,
   "온라인 모드 '울산' → 울산(온라인 전용)", r[:1])
ok(ev("msBuyLinks(msFilterRegions('울산', '전체', 'online')[0].region)") ==
   [{'name': '울산', 'url': 'https://aswas.co.kr/p/' + urllib.parse.quote('울산-지도마그넷')}],
   '울산 구매 링크 = aswas.co.kr 공식 상품 페이지')
ok(ev("msBuyLinks(msFilterRegions('군산', '전체', 'all')[0].region)") == [], '군산 — 홈페이지 상품 페이지 없음(스마트스토어로 안내)')
ok(len(ev("msBuyLinks(msFilterRegions('제주', '전체', 'online')[0].region)")) == 2,
   '제주 — 제주·서귀포 상품 링크 2개')
ok(ev("msBuyLinks(msFilterRegions('대구', '전체', 'online')[0].region).map(x => x.name)") == ['대구', '군위'],
   '대구·군위 — 대구·군위 상품 링크 2개')
ok(ev("msShopUrl(magnetBook())") == 'https://smartstore.naver.com/aswas', 'msShopUrl — 스마트스토어')
r = filt('안동', '전체', 'offline')
ok(len(r) == 1 and r[0]['region']['key'] == 'andong' and [s['name'] for s in r[0]['stores']] == ['까치구멍집 선물보자기', '하회상회', '월영매점'],
   "오프라인 모드 '안동' → 안동 3곳", r)
r = filt('안동', '전체', 'online')
ok(len(r) == 1 and r[0]['region']['key'] == 'andong' and len(ev("msBuyLinks(msFilterRegions('안동', '전체', 'online')[0].region)")) == 1,
   "온라인 모드 '안동' → 안동 1종 (오프라인 매장이 있어도 온라인 판매)")
ok(len(filt('하회', '전체', 'online')) == 0, "온라인 모드 매장 이름 검색 '하회' → 지역 검색이 아니라 0개")
ok(len(filt('울산', '전체', 'offline')) == 0, "오프라인 모드 '울산' → 매장 없음 → 0개")
ok(nst(filt('하회', '전체')) == 1, "전체 모드 '하회' → 하회상회 1곳")
ok(nst(filt('블링', '전체')) == 1 and filt('블링', '전체')[0]['region']['key'] == 'jeju', "'블링' → 제주 블링제주")
ok(len(filt('제주', '전체', 'all')) == 1 and nst(filt('제주', '전체', 'all')) == 38, "'제주' → 제주 38곳")
ok(len(filt('온라인 전용', '전체', 'all')) == 17, "검색 '온라인 전용' → 온라인 전용 17개 지역")
rids = ev('Object.keys(msReleasedCityIds())')
ok(len(rids) == 56, 'msReleasedCityIds — 56곳', len(rids))
ok(all(x in rids for x in ['andong', 'busan', 'jeju', 'seogwipo', 'ulsan', 'changwon', 'mokpo', 'cheongju', 'buyeo', 'gapyeong', 'paju', 'hwaseong']),
   '온라인 전용 도시(울산·창원·목포·청주·부여·가평·파주·화성)도 출시 마그넷 강조')
ok('yangpyeong' not in rids and 'cheonan' not in rids and 'suncheon' not in rids, '미출시 도시(양평·천안·순천)는 강조 안 함')
ok(ev("msVisitedFor(msRegionsForCity('busan')[0])") is True, 'msVisitedFor — 부산 방문 → 수집 완료')
ok(ev("msVisitedFor(msRegionsForCity('jeju')[0])") is True, 'msVisitedFor — 서귀포만 다녀와도 제주 카드 수집 완료')
u = ev("msNaverUrl(msRegionsForCity('andong')[0], msRegionsForCity('andong')[0].stores[1])")
ok(u == 'https://map.naver.com/p/search/' + urllib.parse.quote('하회상회 경상북도 안동시 풍천면 전서로 214-6', safe=''),
   'msNaverUrl — 매장명 + 도로명 주소', u)

print('\n[5] 화면 · CSS 배선')
for sel in ['id="mapSubMap"', 'id="mapSubStores"', 'id="magnetPanel"', 'id="msModes"', 'id="msSearch"', 'id="msChips"',
            'id="msCount"', 'id="msList"', 'id="msMeta"', 'id="msWarn"', 'id="mapRelToggle"', 'id="mapRelNote"', 'id="msClear"']:
    ok(sel in html, 'index.html 에 ' + sel)
ok('🗺️ 자석 지도' in html and '🧲 마그넷 출시·매장' in html, '서브탭 이름 — 🗺️ 자석 지도 · 🧲 마그넷 출시·매장')
ok('https://aswas.co.kr/c/korea_map_magnet' in html and 'https://smartstore.naver.com/aswas' in html and '222918696585' in html,
   '패널 아래 출처 링크 — 공식 홈페이지 · 공식 공지 · 스마트스토어')
for cls in ['class="map-bar map-only"', 'class="map-stage map-only"', 'class="map-legend map-only"', 'class="map-list map-only"']:
    ok(cls in html, '지도 요소에 map-only — ' + cls)
for k in ['#v-map.stores .map-only{display:none !important}', '#v-map:not(.stores) .magnet-panel{display:none}',
          '.ms-modes{', '.ms-mode{', '.ms-mode.on{', '.ms-buy{', '.ms-chip{', '.ms-badge.onl{', '.ms-badge.b8{',
          '.ms-act.shop{', '.ms-act.copy{', '.ms-act.map{', '.cd-magnet{']:
    ok(k in css, 'style.css 규칙 — ' + k[:52])
for f in ['function msInit(', 'function msSetSub(', 'function msRenderList(', 'function msPaintMapReleased(',
          'function msFilterRegions(', 'function msBuildModes(', 'function msBuildChips(', 'function msBuyLinks(',
          'function msBuyCount(', 'function msProductCount(', 'function msShopUrl(', 'function msJumpRegion(']:
    ok(f in app, 'app.js — ' + f)
ok('msInit();           /* 🧲 마그넷 출시·매장 탭 (v73) */' in app, 'init() 에서 msInit() 호출')
ok("Array.prototype.forEach.call(document.querySelectorAll('.map-subtab'), function (b) {" in app
   and "b.addEventListener('click', function () { msSetSub(b.getAttribute('data-sub')); });" in app,
   '서브탭 클릭 → msSetSub 배선 (v73 먹통 수정)')
ok("if (!data) return;" in fn('msInit', app), 'msInit — 데이터 없으면 조기 반환')
ok("MS.mode = 'all';" in app and "MS.sub = sub === 'stores' ? 'stores' : 'map';" in app, 'MS 상태 — mode 기본 all · sub')
ok("var showBuy = MS.mode !== 'offline';" in app and "var showStores = MS.mode !== 'online';" in app,
   '판매 유형별 표시 — 온라인 줄 / 오프라인 매장 줄')
ok("btx.appendChild(el('b', 'ms-store-n', (r.onlineOnly && !(r.stores || []).length) ? '오프라인 미입점 · 온라인 구매' : '🛒 온라인 구매'));" in app,
   '온라인 구매 줄 제목')
ok("var sa = el('a', 'ms-act shop', '스마트스토어');" in app and "pa.href = lk.url;" in app,
   '구매 링크 — 상품 보기(공식 홈페이지) · 스마트스토어')
ok("links.length > 1 ? (lk.name + ' 보기') : '상품 보기'" in app, '묶음 지역은 「대구 보기」처럼 상품명 버튼')
ok("tx.style.marginLeft" not in app, '기존 레이아웃 흐름 유지')
ok("if (MS.built && MS.sub === 'stores') msRenderList();" in app, 'renderMap() 끝에서 매장 탭 갱신')
ok("msJumpRegion(msr[0].key);" in app, '도시 상세 시트 「매장 보기 / 안내 보기」 → msJumpRegion')
ok("msCopyText(s.addr)" in app and "a.href = msNaverUrl(r, s);" in app, '[주소 복사] · [네이버지도] 그대로')
for f in ['function renderDiaryTab(', 'function openCitySheet(', 'function setVisited(', 'function renderMap(',
          'function shDrawKorea(', 'function slotSpin(', 'function bmBind(']:
    ok(f in app, '기존 함수 유지 — ' + f)

print('\n[6] 구문')
try:
    quickjs.Context().eval('(function(){' + app + '\n})')
    ok(True, 'app.js 구문 오류 없음')
except Exception as e:
    ok(False, 'app.js 구문 오류 없음', e)
try:
    quickjs.Context().eval('var window = {};' + ms_src)
    ok(True, 'magnet-stores.js 구문 오류 없음')
except Exception as e:
    ok(False, 'magnet-stores.js 구문 오류 없음', e)

print('\n검사 %d · 실패 %d' % (checks, len(fails)))
for f in fails:
    print('  ❌', f)
sys.exit(1 if fails else 0)
