#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""「토끼와 흑곰」 v71 자체 점검 — 🧲 여행 「마그넷 오프라인 매장」 탭 + 출시 마그넷 지도 강조.

실제 app.js · sw.js · magnet-stores.js 코드를 quickjs 로 그대로 돌려서 확인한다.

검사 항목
  1) 버전 — index.html 의 모든 자원 ?v=71 · sw.js CACHE 'couple-date-v71' · ?v=70 잔여 0
  2) 데이터(magnet-stores.js) — 에즈워즈 공식 공지(2026.10.19) 47개 지역 · 146곳
       · 7개 권역(대구·경북 9/23 · 부산·경남 5/16 · 강원 8/28 · 전라·광주 9/16 ·
         충청·대전 7/12 · 수도권 8/13 · 제주 1/38)
       · 7차 신상 7개 지역(대구·군위·영천·울진·통영·동해·광주·대전) · 제주 38곳 매장명
       · 지도(KOREA_MAP)와 이어지는 도시 id 43곳 모두 실제 도시 id · 주소 빠짐은 공식 미표기뿐
  3) 필터 · 검색 · 지도 연동 함수 실행(quickjs) — msNorm · msAreaChips · msFilterRegions ·
     msRegionsForCity · msReleasedCityIds · msVisitedFor · msNaverUrl
  4) 화면 · CSS 배선 — 서브탭 2개 · 지도(map-only) ↔ 매장 패널 전환 · 출시 마그넷 앰버 핀 토글 ·
     범례 칩 · 매장 행 [주소 복사] · [네이버지도] · 배지 · 도시 상세 시트 「매장 보기」
  5) 구문 — app.js · sw.js · magnet-stores.js 파싱 오류 없음

실제 브라우저 동작 점검은 test/v71-magnet-stores-playwright.py 가 한다.
실행: python3 test/v71-logic-sim.py
"""
import json
import os
import re
import sys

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
ok(bool(vers) and set(vers) == {'71'}, 'index.html 자원이 전부 ?v=71', sorted(set(vers)))
ok(vers.count('71') >= 15, 'index.html ?v=71 개수', len(vers))
ok('?v=70' not in html, 'index.html 에 ?v=70 잔여 없음')
ok("var CACHE = 'couple-date-v71';" in sw, "sw.js CACHE = 'couple-date-v71'")
ok('app.js?v=71' in html and 'style.css?v=71' in html, 'app.js · style.css 가 ?v=71 로 로드')
ok('<script src="magnet-stores.js?v=71"></script>' in html, 'index.html 이 magnet-stores.js?v=71 로드')
ok(html.index('magnet-stores.js?v=71') < html.index('app.js?v=71'), 'magnet-stores.js 가 app.js 보다 먼저 로드')
ok("'magnet-stores.js'" in sw, 'sw.js ASSETS 에 magnet-stores.js 프리캐시')

print('\n[2] 데이터 — magnet-stores.js')
_m0 = ms_src.index('const MAGNET_STORES = ')
_m1 = ms_src.index('{', _m0)
_m2 = ms_src.rindex('};', _m1, ms_src.index('window.MAGNET_STORES')) + 1
md = json.loads(ms_src[_m1:_m2])
ok('window.MAGNET_STORES = MAGNET_STORES;' in ms_src, 'classic script 전역 노출 (window.MAGNET_STORES)')
ok(md['updated'] == '2026.10.19' and 'aswas777/222918696585' in md['source'],
   '공식 공지 기준일 2026.10.19 · 출처 링크', (md['updated'], md['source']))
ok('재고' in md['sourceNote'] and '전화' in md['sourceNote'], '재고는 방문 전 전화 확인 안내 문구', md['sourceNote'])
ok(md['areas'] == ['대구·경북', '부산·경남', '강원', '전라·광주', '충청·대전', '수도권', '제주'], '권역 7개', md['areas'])
regs = md['regions']
stores = [s for r in regs for s in r['stores']]
ok(len(regs) == 47, '지역 47개', len(regs))
ok(len(stores) == 146, '매장 146곳', len(stores))
ok(len(set(r['key'] for r in regs)) == 47, '지역 key 중복 없음')
ok(all(s.get('name') for s in stores), '모든 매장에 이름')
ok(all(r['area'] in md['areas'] for r in regs), '모든 지역이 지정 권역에 속함')
ok(all(len(r['stores']) >= 1 for r in regs), '모든 지역에 매장 최소 1곳')

want = {
    '대구·경북': (9, 23, ['daegu', 'gyeongju', 'mungyeong', 'ulleung', 'andong', 'pohang', 'yeongdeok', 'yeongcheon', 'uljin']),
    '부산·경남': (5, 16, ['busan', 'geoje', 'namhae', 'jinju', 'tongyeong']),
    '강원': (8, 28, ['sokcho', 'gangneung', 'yeongwol', 'pyeongchang', 'yangyang', 'jeongseon', 'donghae', 'chuncheon']),
    '전라·광주': (9, 16, ['jeonju', 'namwon', 'gunsan', 'gwangju', 'yeosu', 'gurye', 'goheung', 'jindo', 'wando']),
    '충청·대전': (7, 12, ['daejeon', 'chungju', 'danyang', 'jecheon', 'gongju', 'taean', 'yesan']),
    '수도권': (8, 13, ['seoul', 'incheon', 'ganghwa', 'suwon', 'goyang', 'yongin', 'yeoju', 'pocheon']),
    '제주': (1, 38, ['jeju']),
}
for area, (nr, ns, keys) in want.items():
    rr = [r for r in regs if r['area'] == area]
    ok(len(rr) == nr and [r['key'] for r in rr] == keys and sum(len(r['stores']) for r in rr) == ns,
       '%s — %d개 지역 · %d곳 (순서 포함)' % (area, nr, ns),
       ([r['key'] for r in rr], sum(len(r['stores']) for r in rr)))

b7 = [r['name'] for r in regs if r.get('batch7')]
ok(b7 == ['대구·군위', '영천', '울진', '통영', '동해', '광주', '대전'], '7차 신상 표시 지역 7개 (광주·군위·대구·대전·동해·영천·울진·통영)', b7)
ok('7차 신상 8종' in md['batch7Note'] and all(x in md['batch7Note'] for x in ['광주', '군위', '대구', '대전', '동해', '영천', '울진', '통영']),
   '7차 신상 8종 문구 완비', md['batch7Note'])

# 제주 38곳 매장명
jeju = [r for r in regs if r['key'] == 'jeju'][0]
jnames = [s['name'] for s in jeju['stores']]
for nm in ['안녕성산', '아쿠아플라넷', '블루베이', '블링제주', '하이제주', '제주신화월드', '카멜리아힐', '들령가게',
           '헬로우제주', '화목원', '마트로', '한국기념품백화점', '선물가게바나나', '오달콤', '덕산', '한담몰', '아꼬미',
           '제주규리', '기억해제주', '제주고래', '중정로73', '곶자왈카페', '바이제주', '사계절제주', '세잎클로버',
           '대포마을회', '제주소품', '에이치인제주', '웨이뷰', '선물고팡 함덕점', '조랑말을탄돈키호테공항점',
           '올레파머스월정', '해녀커피', '오달콤제주', '펠롱잡화점', '웰컴제주', '88스토어', '제스토리']:
    if nm not in jnames:
        ok(False, '제주 매장명 누락: ' + nm)
        break
else:
    ok(len(jnames) == 38, '제주 공식 매장명 38곳 모두', len(jnames))
ok(jnames.count('한담몰') == 1, '제주 한담몰 중복(공지에 두 번) 1곳으로 정리')
ok(all(not s.get('addr') for s in jeju['stores']), '제주는 공식 공지에 도로명 주소가 없어 addr 비움(지어내지 않음)')
hinted = {s['name']: s.get('hint') for s in jeju['stores'] if s.get('hint')}
ok(hinted.get('블링제주') == '동문로 4 신협상가 2호' and hinted.get('헬로우제주') == '월정 & 함덕' and hinted.get('중정로73') == '올레시장',
   '제주 괄호 위치 힌트를 hint 로 보존 (블링제주·헬로우제주·중정로73)', hinted)

# 지역별 대표 매장 · 도로명 주소 스팟 체크 (공식 공지 그대로)
spot = {
    '신기루잡화점': '대구광역시 중구 서성로14길 92',
    '하회상회': '경상북도 안동시 풍천면 전서로 214-6',
    '서점 오브덕': '경상북도 울진군 울진읍 읍내8길 5 5층',
    '독도문방구': '경상북도 울릉군 울릉읍 울릉순환로 164-4 1층',
    '까치구멍집 선물보자기': '경상북도 안동시 석주로 203',
    '월영매점': '경상북도 안동시 민속촌길 23',
    '와이공작소': '경상북도 영천시 백신애길 2',
    '강구항소품샵': '경상북도 영덕군 강구면 강구대게2길 8',
    '배건네공작소': '경상남도 진주시 강남로325번길 7-1 1층',
    '몽돌상점': '경상남도 거제시 장목면 복항길 22',
    '초록스토어': '경상남도 남해군 삼동면 동부대로1876번길 38',
    '동피랑그림가게 그러나': '경상남도 통영시 동피랑2길 30',
    '부산엑스더스카이': '부산광역시 해운대구 달맞이길 30',
    '해동상회': '부산광역시 기장군 기장읍 용궁길 62-9 1층',
    '속양고': '강원특별자치도 속초시 대포항길 186 지하1층',
    '디글디글 속초 호텔점': '강원특별자치도 속초시 중앙로 149',
    '라미상점': '강원특별자치도 강릉시 강릉대로 186 2층',
    '대관령 하늘목장': '강원특별자치도 평창군 대관령면 횡계리 470-5',
    '다희마켓': '강원특별자치도 정선군 사북읍 사북2길 10 사북시장 청년몰 103호',
    '무코야 선물가게': '강원특별자치도 동해시 등대오름길 24-5',
    '붓이야기박물관': '강원특별자치도 춘천시 서면 박사로 906',
    '소풍': '전북특별자치도 전주시 완산구 경기전길 151 (교동)',
    '루원소품샵': '전북특별자치도 남원시 광한서로 41-1 1층',
    '아토마켓 군산점': '전북특별자치도 군산시 구영6길 85',
    '파파샵': '광주광역시 동구 장동로 2 1층',
    '올굿띵스': '전라남도 여수시 중앙로 66-1 2층',
    '고흥 만남의광장': '전라남도 고흥군 동강면 고흥로 4797',
    '남도전통미술관': '전라남도 진도군 의신면 운림산방로 315',
    '완도네시아': '전라남도 완도군 완도읍 장보고대로 262',
    '텃밭 카페와소품': '전라남도 구례군 구례읍 봉성로 55 1층',
    '활옥동굴 기프트숍': '충청북도 충주시 목벌동 322-2',
    '단양노트': '충청북도 단양군 단양읍 도전4길 22-1',
    '눈바래다': '충청북도 제천시 의림대로16길 10 (중앙로2가)',
    '하솜공방 & 고마스토리 무인샵': '충청남도 공주시 감영길 19 1층',
    '서담상회': '충청남도 태안군 안면읍 안면대로 2703 1층',
    '꼼지락 이야기': '충청남도 예산군 예산읍 예산로194번길 24 1층 101호',
    '아이쿠딩 (롯데백화점 대전점 1층)': '대전광역시 서구 계룡로 598 롯데백화점대전점',
    '남산 N서울타워 N기프트': '서울특별시 용산구 남산공원길 105',
    '롯데월드 아쿠아리움 기념품숍': '서울특별시 송파구 올림픽로 300 롯데월드몰 B1',
    '인천국제공항 제2여객터미널 북앤스토어': '인천광역시 중구 제2터미널대로 446',
    '팔팔에스티': '인천광역시 중구 차이나타운로 11-2',
    '우물옆그집': '인천광역시 제물포구 동화마을길 49 1층',
    '마켓섬강화': '인천광역시 강화군 강화읍 신문길18번길 15',
    '달빛행궁 장안문점': '경기도 수원시 팔달구 정조로 893 B동 102호',
    '아쿠아플라넷 일산': '경기도 고양시 일산서구 한류월드로 282',
    '한국민속촌': '경기도 용인시 기흥구 민속촌로 90',
    '씽씽스튜디오': '경기도 여주시 청심로132번길 7 103호',
    '지오샵': '경기도 포천시 영북면 비둘기낭길 161',
}
byname = {}
for s in stores:
    byname.setdefault(s['name'], []).append(s.get('addr', ''))
bad = [(k, byname.get(k), v) for k, v in spot.items() if v not in byname.get(k, [])]
ok(not bad, '대표 매장 %d곳 공식 도로명 주소 일치' % len(spot), bad[:3])
ok(byname.get('삼봉이네') == ['충청북도 단양군 단양읍 수변로 69 1층', '충청북도 단양군 매포읍 삼봉로 644-13 도담삼봉휴게소 1층'],
   '단양 삼봉이네 2곳 (수변로 · 도담삼봉휴게소)', byname.get('삼봉이네'))
ok(byname.get('작은별') == ['', '전북특별자치도 전주시 완산구 한지길 84'], '작은별 — 부산(주소 미표기) · 전주(한지길 84) 2곳', byname.get('작은별'))
no_addr = [(r['name'], s['name']) for r in regs if r['key'] != 'jeju' for s in r['stores'] if not s.get('addr')]
ok(no_addr == [('부산', '작은별')], '주소 없는 곳은 제주 38곳 + 부산 작은별뿐 (공식 공지에 주소 미표기)', no_addr)
ok('인천국제공항 제2여객터미널 북앤스토어' in [s['name'] for s in [r for r in regs if r['key'] == 'incheon'][0]['stores']]
   and '인천국제공항 제2여객터미널 북앤스토어' not in [s['name'] for s in [r for r in regs if r['key'] == 'seoul'][0]['stores']],
   '공지에 서울·인천 두 번 나온 인천공항 T2 · 우물옆그집은 인천에 한 번만')
ok(byname.get('우물옆그집') == ['인천광역시 제물포구 동화마을길 49 1층'], '우물옆그집 한 번만 · 2026.7.1 제물포구 주소', byname.get('우물옆그집'))

# 지도(KOREA_MAP) 도시 id 검증
_k0 = km.index('const KOREA_MAP')
_k1 = km.index('{', _k0)
kmd = json.loads(km[_k1:km.index('};', _k1) + 1])
city_ids = set(c['id'] for c in kmd['cities'])
rel_ids = [cid for r in regs for cid in r['cityIds']]
ok(len(rel_ids) == 43 and len(set(rel_ids)) == 43, '지도에 표시할 출시 마그넷 도시 43곳 (중복 없음)', (len(rel_ids), len(set(rel_ids))))
ok(all(x in city_ids for x in rel_ids), '모든 cityIds 가 KOREA_MAP 도시 id', [x for x in rel_ids if x not in city_ids])
nomap = [r['name'] for r in regs if not r['cityIds']]
ok(nomap == ['울릉·독도', '영천', '예산', '고양', '여주'], '지도 90개 도시에 핀이 없는 출시 지역 5곳', nomap)
ok('jeju' in rel_ids and 'seogwipo' in rel_ids, '제주 지역은 제주·서귀포 두 핀 모두 강조')
ok(sum(len(r['stores']) for r in regs) == sum(len(r['stores']) for r in md['regions']), '매장 합계 일관성')

print('\n[3] 필터 · 검색 · 지도 연동 함수 (quickjs 로 실제 app.js 함수 실행)')
ctx = quickjs.Context()
ctx.eval('var window = {}; window.MAGNET_STORES = ' + json.dumps(md, ensure_ascii=False) + ';')
for nm in ['magnetBook', 'msNorm', 'msStoreCount', 'msAreaChips', 'msFilterRegions', 'msRegionsForCity',
           'msReleasedCityIds', 'msVisitedFor', 'msNaverUrl']:
    ctx.eval(fn(nm, app))
ctx.eval('var MAPROWS = { busan: { visited: true }, seogwipo: { visited: true }, andong: { visited: false } };'
         'function mapRowOf(id) { return MAPROWS[id] || null; }')


def ev(expr):
    return json.loads(ctx.eval('JSON.stringify(' + expr + ')'))


ok(ev("msNorm(' 안동 ')" ) == '안동' and ev("msNorm('주소 복사')") == '주소복사', "msNorm — 공백·대소문자 정리")
ok(ev("msStoreCount(magnetBook())") == 146, 'msStoreCount = 146')
chips = ev('msAreaChips(magnetBook())')
ok([c['key'] for c in chips] == ['전체', '대구·경북', '부산·경남', '강원', '전라·광주', '충청·대전', '수도권', '제주']
   and [c['n'] for c in chips] == [146, 23, 16, 28, 16, 12, 13, 38],
   'msAreaChips — 8개 칩 · 매장 수 (146·23·16·28·16·12·13·38)', [(c['key'], c['n']) for c in chips])
ok(sum(c['n'] for c in chips[1:]) == 146, '권역별 합 = 전체 146')


def filt(q, a):
    return ev('msFilterRegions(%s, %s)' % (json.dumps(q, ensure_ascii=False), json.dumps(a, ensure_ascii=False)))


def nst(rows):
    return sum(len(x['stores']) for x in rows)


r = filt('', '전체')
ok(len(r) == 47 and nst(r) == 146, "('', '전체') → 47개 지역 · 146곳", (len(r), nst(r)))
for a, nreg, nstt in [('대구·경북', 9, 23), ('부산·경남', 5, 16), ('강원', 8, 28), ('전라·광주', 9, 16),
                      ('충청·대전', 7, 12), ('수도권', 8, 13), ('제주', 1, 38)]:
    rr = filt('', a)
    ok(len(rr) == nreg and nst(rr) == nstt, '권역 필터 %s → %d개 지역 · %d곳' % (a, nreg, nstt), (len(rr), nst(rr)))
r = filt('안동', '전체')
ok(len(r) == 1 and r[0]['region']['key'] == 'andong' and [s['name'] for s in r[0]['stores']] == ['까치구멍집 선물보자기', '하회상회', '월영매점'],
   "'안동' → 안동 3곳 (까치구멍집·하회상회·월영매점)", r)
r = filt('하회', '전체')
ok(len(r) == 1 and nst(r) == 1 and r[0]['stores'][0]['name'] == '하회상회', "'하회' → 하회상회 1곳(안동 카드 안)")
r = filt('구룡포', '전체')
ok(len(r) == 1 and r[0]['region']['key'] == 'pohang' and nst(r) == 3, "주소 검색 '구룡포' → 포항 3곳")
r = filt('서점', '전체')
ok(len(r) == 1 and nst(r) == 1 and r[0]['stores'][0]['name'] == '서점 오브덕', "'서점' → 서점 오브덕")
r = filt('블링', '전체')
ok(len(r) == 1 and r[0]['region']['key'] == 'jeju' and r[0]['stores'][0]['hint'] == '동문로 4 신협상가 2호', "'블링' → 제주 블링제주(힌트 포함)")
r = filt('제주', '전체')
ok(len(r) == 1 and nst(r) == 38, "'제주' → 제주 38곳")
r = filt('경주', '전체')
ok(len(r) == 1 and nst(r) == 9, "'경주' → 경주 9곳")
r = filt('작은별', '전체')
ok(len(r) == 2 and nst(r) == 2, "'작은별' → 부산·전주 2곳")
r = filt('라미', '강원')
ok(len(r) == 1 and nst(r) == 1 and r[0]['stores'][0]['name'] == '라미상점', "강원 + '라미' → 라미상점 1곳")
ok(nst(filt('커피', '강원')) == 0, "강원 + '커피' → 0곳")
ok(nst(filt('없는매장zzz', '전체')) == 0, "없는 검색어 → 0곳")
ok(nst(filt('대구·경북', '전체')) == 23 and len(filt('대구·경북', '전체')) == 9, "권역 이름 검색 '대구·경북' → 9개 지역 23곳")
ok(nst(filt('안동', '부산·경남')) == 0, '권역과 검색어가 안 맞으면 0곳 (안동 + 부산·경남)')
r = filt('전남광주통합특별시', '전체')
ok(len(r) == 1 and r[0]['region']['key'] == 'jindo', "주소(진도 파도 경양&분식의 전남광주통합특별시)도 검색됨")

ok(ev("msRegionsForCity('andong').map(r => r.key)") == ['andong'], "msRegionsForCity('andong') → 안동")
ok(ev("msRegionsForCity('daegu').map(r => r.key)") == ['daegu'], "msRegionsForCity('daegu') → 대구·군위")
ok(ev("msRegionsForCity('jeju').map(r => r.key)") == ['jeju'] and ev("msRegionsForCity('seogwipo').map(r => r.key)") == ['jeju'],
   '제주·서귀포는 제주 지역 하나로 연결')
ok(ev("msRegionsForCity('cheongju').length") == 0 and ev("msRegionsForCity('ulsan').length") == 0 and ev("msRegionsForCity('').length") == 0,
   '미출시 도시(청주·울산)·빈 값 → 매장 없음')
rids = ev('Object.keys(msReleasedCityIds())')
ok(len(rids) == 43 and 'andong' in rids and 'jeju' in rids and 'seogwipo' in rids and 'busan' in rids and 'chungju' in rids
   and 'cheongju' not in rids and 'ulsan' not in rids, 'msReleasedCityIds — 43곳 (청주·울산 없음)', len(rids))
ok(ev("msVisitedFor(msRegionsForCity('busan')[0])") is True, 'msVisitedFor — 부산 방문 → 수집 완료')
ok(ev("msVisitedFor(msRegionsForCity('jeju')[0])") is True, 'msVisitedFor — 서귀포만 다녀와도 제주 카드 수집 완료')
ok(ev("msVisitedFor(msRegionsForCity('andong')[0])") is False, 'msVisitedFor — 안동 visited=false → 미수집')
ok(ev("msVisitedFor(msRegionsForCity('geoje')[0])") is False, 'msVisitedFor — 거제 기록 없음 → 미수집')
u = ev("msNaverUrl(msRegionsForCity('andong')[0], msRegionsForCity('andong')[0].stores[1])")
import urllib.parse
ok(u == 'https://map.naver.com/p/search/' + urllib.parse.quote('하회상회 경상북도 안동시 풍천면 전서로 214-6', safe=''),
   'msNaverUrl — 주소 있으면 매장명 + 도로명 주소', u)
u = ev("msNaverUrl(msRegionsForCity('jeju')[0], msRegionsForCity('jeju')[0].stores[3])")
ok(u == 'https://map.naver.com/p/search/' + urllib.parse.quote('제주 블링제주', safe=''),
   'msNaverUrl — 주소 없으면 지역명 + 매장명', u)

print('\n[4] 화면 · CSS 배선')
for sel in ['id="mapSubMap"', 'id="mapSubStores"', 'id="magnetPanel"', 'id="msSearch"', 'id="msChips"', 'id="msCount"',
            'id="msList"', 'id="msMeta"', 'id="msWarn"', 'id="mapRelToggle"', 'id="mapRelNote"', 'id="msClear"']:
    ok(sel in html, 'index.html 에 ' + sel)
ok('🗺️ 자석 지도' in html and '🧲 오프라인 매장' in html, '서브탭 이름 — 🗺️ 자석 지도 · 🧲 오프라인 매장')
for cls in ['class="map-bar map-only"', 'class="slot-acts map-only"', 'class="slot-guide map-only"',
            'class="slot-hint map-only"', 'class="map-stage map-only"', 'class="map-legend map-only"',
            'class="map-list map-only"']:
    ok(cls in html, '지도 요소에 map-only — ' + cls)
ok('<section id="v-map" class="view rel-on">' in html, '#v-map 기본 rel-on (출시 마그넷 강조 켜짐)')
ok('id="mapRelToggle"' in html and 'aria-pressed="true"' in html, '범례에 출시 마그넷 토글 칩 (aria-pressed)')
for k in ['#v-map.stores .map-only{display:none !important}', '#v-map:not(.stores) .magnet-panel{display:none}',
          '#v-map.rel-on .city.released:not(.visited) .halo{fill:#ffe4a3;stroke:#e79400',
          '#v-map.rel-on .city.released.visited .halo{stroke:#ffd166', '.map-subtabs{', '.map-subtab{',
          '.ms-chip{', '.ms-chip.on{', '.ms-badge.rel{', '.ms-badge.new{', '.ms-badge.got{', '.ms-act.copy{',
          '.ms-act.map{', '.ms-empty{', '.cd-magnet{', '.cd-magnet-btn{']:
    ok(k in css, 'style.css 규칙 — ' + k[:58])
for f in ['function msInit(', 'function msSetSub(', 'function msRenderList(', 'function msPaintMapReleased(',
          'function msFilterRegions(', 'function msRegionsForCity(', 'function msReleasedCityIds(', 'function msNaverUrl(',
          'function msJumpRegion(', 'function msCopyText(']:
    ok(f in app, 'app.js — ' + f)
ok('msInit();           /* 🧲 마그넷 오프라인 매장 탭 (v71) */' in app, 'init() 에서 msInit() 호출')
ok('msPaintMapReleased();          /* v71 — 에즈워즈 출시 마그넷 지역 강조 */' in app, 'renderMap() 맨 앞에서 출시 마그넷 강조')
ok("if (MS.built && MS.sub === 'stores') msRenderList();" in app, 'renderMap() 끝에서 매장 탭 수집 배지 갱신')
ok("mb.appendChild(el('span', 'cd-magnet-tx', '🧲 에즈워즈 지도 마그넷 출시 지역 · 오프라인 매장 ' + mcnt + '곳'));" in app,
   '도시 상세 시트 — 출시 지역 오프라인 매장 안내 배너')
ok("msJumpRegion(msr[0].key);" in app, '도시 상세 시트 「매장 보기」 → msJumpRegion')
ok("msCopyText(s.addr)" in app, '[주소 복사] — 도로명 주소만 클립보드로')
ok("a.href = msNaverUrl(r, s);" in app and "a.target = '_blank';" in app, '[네이버지도] 새 창 링크')
ok("tx.appendChild(el('span', 'ms-store-a hint', '위치 힌트: '" in app and "· 도로명 주소는 공식 공지에 미표기'" in app,
   '제주 — 위치 힌트 + 도로명 주소 미표기 안내')
ok("'주소는 공식 공지에 미표기 — 매장명으로 지도에서 검색돼요'" in app, '주소 없는 매장(부산 작은별) — 미표기 안내')
ok("head.appendChild(el('span', 'ms-badge rel', '🧲 출시'));" in app and "head.appendChild(el('span', 'ms-badge new', '🆕 7차 신상'));" in app
   and "head.appendChild(el('span', 'ms-badge got', '✅ 수집 완료'));" in app, '지역 머리말 배지 — 🧲 출시 · 🆕 7차 신상 · ✅ 수집 완료')
ok("'⚠️ 매장별 재고는 방문 전 전화 확인을 권장해요'" in app, '매장별 재고 방문 전 전화 확인 권장 안내')
ok("msSetSub(b.getAttribute('data-sub'))" in app and "MS.rel = !MS.rel;" in app, '서브탭 · 출시 마그넷 토글 이벤트 배선')
ok("MS.q = inp.value || '';" in app and "if (e.key === 'Escape')" in app, '실시간 검색 input · Escape 지우기 배선')
ok("addEventListener('input'" in app, '검색창 input 이벤트')

# 기존 기능 회귀 (v70 다이어리 기간 등 주요 함수 그대로)
for f in ['function renderDiaryTab(', 'function openCitySheet(', 'function setVisited(', 'function renderMap(',
          'function shDrawKorea(', 'function slotSpin(', 'function bmBind(']:
    ok(f in app, '기존 함수 유지 — ' + f)
ok("if (tab === 'map') { renderMap(); }" in app, 'setTab(map) → renderMap 그대로')

print('\n[5] 구문')
try:
    quickjs.Context().eval('new Function(' + json.dumps(app) + ')')
    ok(True, 'app.js 구문 오류 없음 (quickjs Function 파싱)')
except Exception as e:
    ok(False, 'app.js 구문 오류', e)
try:
    quickjs.Context().eval('new Function(' + json.dumps(sw) + ')')
    ok(True, 'sw.js 구문 오류 없음')
except Exception as e:
    ok(False, 'sw.js 구문 오류', e)
try:
    quickjs.Context().eval('var window = {}; new Function(' + json.dumps(ms_src) + ')')
    ok(True, 'magnet-stores.js 구문 오류 없음')
except Exception as e:
    ok(False, 'magnet-stores.js 구문 오류', e)

print('\n검사 %d개 · 실패 %d' % (checks, len(fails)))
for f in fails:
    print('  ❌', f)
raise SystemExit(1 if fails else 0)
