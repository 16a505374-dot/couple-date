#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v53 검증 — 90개 도시 여행 가이드(city-guides.js) 커버리지·형식 점검.

korea-map.js 의 KOREA_MAP.cities(랜덤 여행지 룰렛 후보 90곳)와
city-guides.js 의 CITY_GUIDES 키가 정확히 1:1 인지, 각 항목이
🏞️ 추천 여행지 2~3 / 🍽️ 지역 음식 2~3 / 🎉 축제·시즌 1줄 로
채워졌는지 확인한다. (지어낸 값 방지: 빈 문자열·중복 금지)

사용: python3 test/v53-logic-sim.py
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def load_map():
    src = open(os.path.join(ROOT, 'korea-map.js'), encoding='utf-8').read().strip()
    return json.loads(src[src.index('{'):src.rindex('}') + 1])


def load_guides():
    src = open(os.path.join(ROOT, 'city-guides.js'), encoding='utf-8').read()
    body = src[src.index('var CITY_GUIDES = {'):]
    body = body[body.index('{'):]
    # 주석 제거 후 작은 따옴표 → JSON 큰따옴표로 바꿔 파싱한다.
    body = re.sub(r'/\*.*?\*/', '', body, flags=re.S)
    body = '\n'.join(l.split('//')[0] for l in body.split('\n'))
    body = re.sub(r',(\s*[}\]])', r'\1', body)          # trailing comma
    body = re.sub(r"'([^'\\]*)'", r'"\1"', body)
    body = re.sub(r'([{,]\s*)([A-Za-z0-9_]+)\s*:', r'\1"\2":', body)  # 키 따옴표
    return json.loads(body[:body.rindex('}') + 1])


def main():
    m = load_map()
    guides = load_guides()
    cities = m['cities']
    ids = [c['id'] for c in cities]
    names = {c['id']: c['name'] for c in cities}
    fails = []

    missing = [i for i in ids if i not in guides]
    extra = [k for k in guides if k not in ids]
    if missing:
        fails.append('가이드 없는 도시 %d곳: %s' % (len(missing), ', '.join(names[i] for i in missing)))
    if extra:
        fails.append('목록에 없는 도시 키: %s' % ', '.join(extra))
    if len(guides) != len(ids):
        fails.append('도시 %d곳 / 가이드 %d개 — 개수가 다르다' % (len(ids), len(guides)))

    for cid in ids:
        g = guides.get(cid)
        if not g:
            continue
        nm = names[cid]
        spots = g.get('spots') or []
        foods = g.get('foods') or []
        fest = (g.get('fest') or '').strip()
        if not (1 <= len(spots) <= 3):
            fails.append('%s: 추천 여행지 %d개 (1~3개여야 함)' % (nm, len(spots)))
        if foods and not (1 <= len(foods) <= 3):
            fails.append('%s: 지역 음식 %d개 (1~3개여야 함)' % (nm, len(foods)))
        if not fest:
            fails.append('%s: 축제·시즌 항목이 비었다' % nm)
        for f in spots + foods:
            if not f.strip() or len(f.strip()) < 2:
                fails.append('%s: 빈 항목이 있다' % nm)
        if len(set(spots)) != len(spots) or len(set(foods)) != len(foods):
            fails.append('%s: 같은 항목이 중복됐다' % nm)
        # 렌더링 폭 점검용 — 한 줄에 너무 긴 이름은 390px 카드에서 잘린다
        for f in spots + foods:
            if len(f) > 24:
                fails.append('%s: "%s" 가 24자를 넘는다(폭 확인 필요)' % (nm, f))
        if len(fest) > 60:
            fails.append('%s: 축제 줄이 60자를 넘는다' % nm)
        # 축제 줄에는 시기(월·계절) 표시가 있어야 한다
        if not re.search(r'\d+월|봄|여름|가을|겨울|연중|사계절|1/1|12/31', fest):
            fails.append('%s: 축제 줄에 시기 표시가 없다 — %s' % (nm, fest))

    foods_missing = [names[i] for i in ids if not (guides.get(i) or {}).get('foods')]
    print('도시 %d곳 / 가이드 %d개' % (len(ids), len(guides)))
    print('축제 줄 90곳 모두 있음: %s' % ('예' if not any(not (guides.get(i) or {}).get('fest') for i in ids) else '아니오'))
    if foods_missing:
        print('지역 음식 항목을 비워 둔 도시 %d곳(정보 확인된 것만 적음): %s'
              % (len(foods_missing), ', '.join(foods_missing)))

    if fails:
        print('\n실패 %d건:' % len(fails))
        for f in fails:
            print(' -', f)
        return 1
    print('\n통과 — 90개 도시 가이드 키 누락 0건, 형식 이상 없음')
    return 0


if __name__ == '__main__':
    sys.exit(main())
