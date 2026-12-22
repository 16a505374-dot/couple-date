#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""「토끼와 흑곰」 v72 자체 점검 — 🗓️ 약속/일정 기간(시작일~종료일) 선택 & 달력 연속 띠.

실제 app.js · sw.js 코드를 quickjs 로 그대로 돌려서 확인한다.

검사 항목
  1) 버전 — index.html 의 모든 자원이 ?v=72 · sw.js CACHE 'couple-date-v72' · ?v=71 잔여 0
  2) DB · 배선 — couple_plans.end_date 저장 · end_date 없는 옛 DB 면 그 필드만 빼고 재시도 ·
     마이그레이션 파일(add column if not exists end_date) · color/plan_time 기존 fallback 유지
  3) 기간 풀이(planRange · planCovers · planForEachDay)
       · 예전 단일 약속(end_date 없음/'')는 하루(ranged false, days 1)로 그대로 읽힌다
       · 종료일 == 시작일 → 하루 · 종료일 < 시작일 → 하루(안전) · 망가진 날짜 → 하루(안전)
       · 10일~15일 → 6일간 · 10~15일만 덮고 9·16일은 덮지 않는다
       · 달을 넘는 기간(12/28~1/2) → 6일간 · 라벨 '12월 28일(월) ~ 1월 2일(토)'
       · 최대 1년(366일) 상한
  4) 달력 지도(planDaysMap · planRangeLeads · planSingleDaysMap · authDaysMap · planColorOfDay)
       · 기간 약속은 모든 날에 잡히고, 첫 기간 약속의 id·색이 띠 색이 된다
       · 하루 약속만 달력 점(•) 대상 · 작성자(🐻/🐰)도 기간 내내 표시된다
       · 같은 날 기간 약속 + 하루 약속이 겹치면 약속 수 2 · 작성자 둘 다
  5) D-day 배지 — 기간 안의 오늘은 「진행 중」, 시작 전 D-N, 지난 약속 D+N
  6) 시트 · 달력 · 카드 UI 배선 — 시작일/종료일 두 칸 · 미리보기 · 하루로 · pl-rng/pl-bar ·
     날짜 클릭 시 기간 약속 포함 필터 · 편집/삭제 버튼 그대로 · v70 기간 일기 회귀 없음
  7) 구문 — app.js · sw.js 파싱 오류 없음

실제 브라우저 동작 점검은 test/v72-plan-range-playwright.py 가 한다.
실행: python3 test/v72-logic-sim.py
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
    if src[max(0, start - 6):start] == 'async ':
        start -= 6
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


def var_block(name, src):
    """'  var NAME = ...;' 한 줄(또는 객체 리터럴)을 그대로 뽑는다."""
    start = src.index('  var ' + name + ' = ')
    i = src.index('{', start) if '{' in src[start:src.index('\n', start) + 1] else None
    if i is None:
        return src[start:src.index(';', start) + 1]
    depth = 0
    for j in range(i, len(src)):
        if src[j] == '{':
            depth += 1
        elif src[j] == '}':
            depth -= 1
            if depth == 0:
                return src[start:j + 1] + ';'
    raise AssertionError('unbalanced var: ' + name)


html, sw, app, css = rd('index.html'), rd('sw.js'), rd('app.js'), rd('style.css')

print('[1] 버전')
vers = re.findall(r'\?v=(\d+)', html)
ok(bool(vers) and set(vers) == {'72'}, 'index.html 자원이 전부 ?v=72', sorted(set(vers)))
ok(vers.count('72') >= 14, 'index.html ?v=72 개수', len(vers))
ok('?v=71' not in html, 'index.html 에 ?v=71 잔여 없음')
ok("var CACHE = 'couple-date-v72';" in sw, "sw.js CACHE = 'couple-date-v72'")
ok('app.js?v=72' in html and 'style.css?v=72' in html, 'app.js · style.css 가 ?v=72 으로 로드')

print('\n[2] DB · 배선')
ok("end_date: rng.ranged ? rng.end : ''" in app, "저장 시 end_date — 기간이 아니면 ''(하루)")
ok("if (r.error && /end_date/i.test(r.error.message || ''))" in app, 'end_date 없는 옛 DB 면 그 필드만 빼고 재시도')
ok("delete row.end_date;" in app, '재시도 때 end_date 필드 삭제')
ok('/color/i.test(r.error.message' in app and "delete row.color;" in app, 'v42 color fallback 회귀 없음')
ok('/plan_time/i.test(r.error.message' in app and "delete row.plan_time;" in app, 'v51 plan_time fallback 회귀 없음')
ok('function planRange(p)' in app and 'var PLAN_RANGE_MAX = 366;' in app, '기간 풀이 + 1년 상한')
ok('function planCovers(p, ds)' in app and 'function planForEachDay(p, fn)' in app, '기간 포함 판정 · 날짜 순회')
ok('function planRangeLeads()' in app and 'function planSingleDaysMap()' in app, '달력 띠 지도 · 하루 약속 지도')
mig = rd('supabase/migrations/20261222_couple_plans_end_date.sql')
ok('add column if not exists end_date text not null default' in mig, "마이그레이션 — end_date 컬럼 (기본값 '', 기존 행 무변경)", mig[:80])
ok('couple_plans' in mig and 'comment on column' in mig, '마이그레이션 — couple_plans.end_date 주석')
ok(not re.search(r'(?im)^\s*(update|delete|insert)\s+', mig), '마이그레이션에 데이터 UPDATE/DELETE/INSERT 없음(기존 행 무변경)')
# 회귀 — 기존 저장/표시는 그대로
ok("plan_date: rng.start," in app, 'plan_date = 시작일 그대로 저장(기존 컬럼)')
ok("sb.from('couple_plans').update(row).eq('id', p.id)" in app and "sb.from('couple_plans').insert(row)" in app,
   '수정/추가 경로 유지')
ok("sb.from('couple_plans').delete().eq('id', p.id)" in app, '삭제 경로 유지')
ok("plan_time: planTimeKey(inTime.value)" in app and "f-time-row" in css, 'v51 약속 시간 회귀 없음')
ok("PLAN_COLORS" in app and "pc-palette" in app and "pc-sw" in css, 'v42 색상 태그 회귀 없음')

print('\n[3] 기간 풀이 (quickjs 로 실제 함수 실행)')
parts = [var_block('PLAN_RANGE_MAX', app), var_block('DIARY_RANGE_MAX', app), var_block('PLAN_COLORS', app), var_block('PLAN_COLOR_KEYS', app),
         'var S = { diaries: [], plans: [] };']
for name in ['pad2', 'todayStr', 'parseYMD', 'ymd', 'addDays', 'dayDiff', 'diaryDateLabel', 'isYMD',
             'diaryRangeShort', 'diaryRange', 'diaryForEachDay', 'planRange', 'planCovers', 'planForEachDay',
             'planColorKey', 'planColorOfDay', 'planDaysMap', 'planRangeLeads', 'planSingleDaysMap',
             'authDaysMap', 'authSides', 'planDdayLabel', 'mdLabel']:
    parts.append(fn(name, app))
harness = '\n'.join(parts) + r'''
function daysOf(p) {
  var out = [];
  planForEachDay(p, function (ds) { out.push(ds); });
  return out.join(',');
}
var R = {};
R.legacy = planRange({ plan_date: '2026-12-03' });
R.emptyEnd = planRange({ plan_date: '2026-12-03', end_date: '' });
R.nullEnd = planRange({ plan_date: '2026-12-03', end_date: null });
R.sameEnd = planRange({ plan_date: '2026-12-03', end_date: '2026-12-03' });
R.backEnd = planRange({ plan_date: '2026-12-05', end_date: '2026-12-01' });
R.bad = planRange({ plan_date: '2026-12-05', end_date: '2026-13-99' });
R.noDate = planRange({});
R.rng = planRange({ plan_date: '2026-12-10', end_date: '2026-12-15' });
R.rngDays = daysOf({ plan_date: '2026-12-10', end_date: '2026-12-15' });
R.legacyDays = daysOf({ plan_date: '2026-12-10' });
R.short = diaryRangeShort('2026-12-10', '2026-12-15');
R.shortCross = diaryRangeShort('2026-12-28', '2027-01-02');
R.cross = planRange({ plan_date: '2026-12-28', end_date: '2027-01-02' });
R.crossDays = daysOf({ plan_date: '2026-12-28', end_date: '2027-01-02' });
R.huge = planRange({ plan_date: '2026-01-01', end_date: '2030-01-01' });
R.cover = [
  planCovers({ plan_date: '2026-12-10', end_date: '2026-12-15' }, '2026-12-09'),
  planCovers({ plan_date: '2026-12-10', end_date: '2026-12-15' }, '2026-12-10'),
  planCovers({ plan_date: '2026-12-10', end_date: '2026-12-15' }, '2026-12-12'),
  planCovers({ plan_date: '2026-12-10', end_date: '2026-12-15' }, '2026-12-15'),
  planCovers({ plan_date: '2026-12-10', end_date: '2026-12-15' }, '2026-12-16'),
  planCovers({ plan_date: '2026-12-10' }, '2026-12-10'),
  planCovers({ plan_date: '2026-12-10' }, '2026-12-11'),
  planCovers({ plan_date: '2026-12-10' }, ''),
  planCovers({ plan_date: '2026-12-10', end_date: '2026-12-15' }, '2026-12-1')
];
R.rngStr = String(R.rng.start) + '|' + String(R.rng.end) + '|' + String(R.rng.days) + '|' + String(R.rng.ranged);
R.legacyStr = String(R.legacy.days) + '|' + String(R.legacy.ranged) + '|' + R.legacy.start + '|' + R.legacy.end;

/* 지도 함수 — 기간 약속 10~15(파랑, a) + 하루 약속 3일(핑크, b) + 하루 약속 12일(민트, b)
   + 기간 약속 25~28(퍼플, a) + 기간 약속 13~14(오렌지, b) — 13·14일은 겹친다 */
S.plans = [
  { id: 1, plan_date: '2026-12-10', end_date: '2026-12-15', sender: 'a', color: 'blue' },
  { id: 2, plan_date: '2026-12-03', end_date: '', sender: 'b', color: 'pink' },
  { id: 3, plan_date: '2026-12-12', end_date: '', sender: 'b', color: 'mint' },
  { id: 4, plan_date: '2026-12-25', end_date: '2026-12-28', sender: 'a', color: 'purple' },
  { id: 5, plan_date: '2026-12-13', end_date: '2026-12-14', sender: 'b', color: 'orange' }
];
S.diaries = [{ id: 9, entry_date: '2026-12-10', end_date: '2026-12-15', sender: 'a' }];
var pm = planDaysMap(), lead = planRangeLeads(), sm = planSingleDaysMap(), am = authDaysMap();
R.pm = {};
[3, 9, 10, 12, 13, 14, 15, 16, 24, 25, 27, 28, 29].forEach(function (dd) {
  var k = '2026-12-' + ('0' + dd).slice(-2); R.pm[k] = pm[k] || 0;
});
R.lead = {};
Object.keys(lead).sort().forEach(function (k) { R.lead[k] = lead[k].id + ':' + lead[k].color; });
R.sm = JSON.stringify(sm);
R.auth = {};
['2026-12-03', '2026-12-09', '2026-12-10', '2026-12-12', '2026-12-13', '2026-12-15', '2026-12-16', '2026-12-24', '2026-12-27', '2026-12-29'].forEach(function (k) {
  R.auth[k] = authSides(am[k]).join('');
});
R.color = {};
['2026-12-03', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-14', '2026-12-15', '2026-12-16', '2026-12-27', '2026-12-29'].forEach(function (k) {
  R.color[k] = planColorOfDay(k);
});
/* D-day 배지 — 오늘 기준 상대 날짜로 확인 */
var T = todayStr();
R.today = T;
R.dd = {
  singleToday: planDdayLabel({ plan_date: T }),
  singleTomorrow: planDdayLabel({ plan_date: addDays(T, 1) }),
  singleD5: planDdayLabel({ plan_date: addDays(T, 5) }),
  singlePast1: planDdayLabel({ plan_date: addDays(T, -1) }),
  rangeOngoing: planDdayLabel({ plan_date: addDays(T, -2), end_date: addDays(T, 2) }),
  rangeStartsToday: planDdayLabel({ plan_date: T, end_date: addDays(T, 3) }),
  rangeEndsToday: planDdayLabel({ plan_date: addDays(T, -3), end_date: T }),
  rangeUpcoming: planDdayLabel({ plan_date: addDays(T, 4), end_date: addDays(T, 6) }),
  rangeEnded: planDdayLabel({ plan_date: addDays(T, -5), end_date: addDays(T, -3) }),
  strCompat: planDdayLabel(addDays(T, 2)),
  bad: planDdayLabel({})
};
JSON.stringify(R);
'''
ctx = quickjs.Context()
R = json.loads(ctx.eval(harness))
ok(R['legacy']['days'] == 1 and R['legacy']['ranged'] is False and R['legacy']['end'] == '2026-12-03',
   '예전 단일 약속(end_date 없음) → 하루 · ranged false', R['legacy'])
ok(R['emptyEnd']['ranged'] is False and R['emptyEnd']['days'] == 1, "end_date '' → 하루", R['emptyEnd'])
ok(R['nullEnd']['ranged'] is False and R['nullEnd']['days'] == 1, 'end_date null → 하루', R['nullEnd'])
ok(R['sameEnd']['ranged'] is False and R['sameEnd']['days'] == 1, '종료일 == 시작일 → 하루', R['sameEnd'])
ok(R['backEnd']['ranged'] is False and R['backEnd']['days'] == 1, '종료일 < 시작일 → 하루로 안전 처리', R['backEnd'])
ok(R['bad']['ranged'] is False, '망가진 종료일 → 하루로 안전 처리', R['bad'])
ok(R['noDate']['ranged'] is False and R['noDate']['days'] == 1, '날짜 없는 행 → 안전', R['noDate'])
ok(R['rngStr'] == '2026-12-10|2026-12-15|6|true', '10일~15일 → 6일간 ranged', R['rngStr'])
ok(R['rngDays'] == ','.join('2026-12-%02d' % d for d in range(10, 16)), '10~15일만 순회한다', R['rngDays'])
ok(R['legacyDays'] == '2026-12-10', '하루 약속은 그날 하루만 순회', R['legacyDays'])
ok(R['short'] == '12월 10일(목) ~ 15일(화)', "라벨 — '12월 10일(목) ~ 15일(화)'", R['short'])
ok(R['cross']['days'] == 6 and R['crossDays'] == '2026-12-28,2026-12-29,2026-12-30,2026-12-31,2027-01-01,2027-01-02',
   '달을 넘는 기간(12/28~1/2) → 6일간', (R['cross'], R['crossDays']))
ok(R['shortCross'] == '12월 28일(월) ~ 1월 2일(토)', "달 넘는 라벨 — '12월 28일(월) ~ 1월 2일(토)'", R['shortCross'])
ok(R['huge']['days'] == 366 and R['huge']['ranged'] is True, '아주 긴 기간은 366일에서 상한', R['huge'])
ok(R['cover'] == [False, True, True, True, False, True, False, False, False],
   'planCovers — 기간 밖(9·16일)·하루 약속·빈 날짜·잘린 날짜 안전', R['cover'])

print('\n[4] 달력 지도 — 기간 약속은 모든 날, 하루 약속만 점(•)')
ok(R['pm']['2026-12-10'] == 1 and R['pm']['2026-12-15'] == 1 and R['pm']['2026-12-16'] == 0,
   'planDaysMap — 10~15일 덮음 · 16일은 아님', R['pm'])
ok(R['pm']['2026-12-12'] == 2 and R['pm']['2026-12-13'] == 2 and R['pm']['2026-12-14'] == 2,
   '겹치는 날(12~14일) 약속 수 2', R['pm'])
ok(R['pm']['2026-12-03'] == 1 and R['pm']['2026-12-25'] == 1 and R['pm']['2026-12-28'] == 1 and R['pm']['2026-12-29'] == 0,
   '하루 약속 3일 · 기간 약속 25~28일', R['pm'])
lead_keys = sorted(R['lead'].keys())
ok(lead_keys == sorted(['2026-12-%02d' % d for d in range(10, 16)] + ['2026-12-%02d' % d for d in range(25, 29)]),
   'planRangeLeads — 기간 약속이 덮는 날만', lead_keys)
ok(R['lead']['2026-12-10'] == '1:blue' and R['lead']['2026-12-15'] == '1:blue', '10~15일 띠 — 첫 기간 약속 id 1 · 파랑', R['lead'])
ok(R['lead']['2026-12-13'] == '1:blue' and R['lead']['2026-12-14'] == '1:blue', '겹치는 날은 먼저 잡힌 첫 기간 약속(1:blue)이 띠 색', R['lead'])
ok(R['lead']['2026-12-27'] == '4:purple', '25~28일 띠 — id 4 · 퍼플', R['lead'])
ok(R['sm'] == '{"2026-12-03":1,"2026-12-12":1}', 'planSingleDaysMap — 하루 약속 3일·12일만', R['sm'])
ok(R['auth']['2026-12-15'] == 'a' and R['auth']['2026-12-16'] == '' and R['auth']['2026-12-09'] == '',
   'authDaysMap — 기간 약속 작성자(a)가 기간 내내 표시', R['auth'])
ok(R['auth']['2026-12-12'] == 'ab', '12일 — 기간 약속(a) + 하루 약속(b) → ab', R['auth'])
ok(R['auth']['2026-12-13'] == 'ab' and R['auth']['2026-12-27'] == 'a' and R['auth']['2026-12-29'] == '',
   '13일 — 겹친 두 기간 약속(a·b) → ab · 27일 a · 29일 없음', R['auth'])
ok(R['color']['2026-12-11'] == 'blue' and R['color']['2026-12-03'] == 'pink' and
   R['color']['2026-12-27'] == 'purple' and R['color']['2026-12-16'] == '',
   'planColorOfDay — 기간 안·하루·기간 끝·기간 밖', R['color'])
ok(R['color']['2026-12-12'] == 'blue', 'planColorOfDay — 겹치면 먼저 잡힌 약속 색', R['color'])

print('\n[5] D-day 배지 — 오늘 %s' % R['today'])
dd = R['dd']
ok(dd['singleToday'] == '오늘' and dd['singleTomorrow'] == '내일' and dd['singleD5'] == 'D-5' and dd['singlePast1'] == 'D+1',
   '하루 약속 — 오늘/내일/D-N/D+N 그대로', dd)
ok(dd['rangeOngoing'] == '진행 중' and dd['rangeStartsToday'] == '진행 중' and dd['rangeEndsToday'] == '진행 중',
   '기간 약속이 오늘을 끼면 「진행 중」', dd)
ok(dd['rangeUpcoming'] == 'D-4' and dd['rangeEnded'] == 'D+5', '시작 전 D-N · 끝난 기간 D+N(시작일 기준)', dd)
ok(dd['strCompat'] == 'D-2' and dd['bad'] == '', '문자열 인자 호환 · 날짜 없으면 빈 값', dd)

print('\n[6] 시트 · 달력 · 카드 UI 배선')
ok("'날짜 — 기간으로도 고를 수 있어요'" in app, '날짜 라벨에 기간 안내')
ok("inDate.setAttribute('aria-label', '시작일')" in app, "시작일 입력칸 (aria-label '시작일')")
ok("inEnd.setAttribute('aria-label', '종료일 (선택)')" in app, "종료일 입력칸 (aria-label '종료일 (선택)')")
ok("'하루로'" in app and "fSumClr.addEventListener('click', function () { inEnd.value = '';" in app,
   '「하루로」 버튼 — 종료일 비우기')
ok("fSumTxt.textContent = '🗓️ ' + diaryRangeShort(r.start, r.end) + ' · ' + r.days + '일간';" in app,
   '시트 미리보기 — 기간 · N일간')
ok("toast('종료일은 시작일보다 뒤여야 해요')" in app, '종료일이 더 빠르면 저장 막고 안내')
ok("toast('기간은 최대 1년까지 고를 수 있어요')" in app, '1년 넘는 기간 저장 막고 안내')
ok("inDate.value = (p && p.plan_date) || presetDate || S.dyDate || todayStr();" in app, '새 약속 — 고른 날짜(달력 선택)로 시작일 미리 채움')
ok("inEnd.value = pInit.ranged ? pInit.end : '';" in app and "var pInit = planRange(p || {});" in app,
   '고치기 시트 — 저장된 기간을 시작일·종료일로 복원')
ok("[['오늘', 0], ['내일', 1], ['다음 주', 7]]" in app and "inDate.value = ns;" in app and "inEnd.value = addDays(inEnd.value, delta);" in app,
   '오늘/내일/다음 주 빠른 버튼 — 기간을 고른 상태면 길이 그대로 이동')
ok("toast(p ? '✏️ 약속을 고쳤어요' : (rng.ranged ? '🗓️ ' + rng.days + '일간의 약속을 잡았어요' : '🗓️ 약속을 잡았어요'));" in app,
   '저장 토스트 — 기간이면 N일간 안내')
ok("rows = planSortRows((S.plans || []).filter(function (p) { return planCovers(p, S.dyDate); }));" in app,
   '날짜 클릭 → 그날을 덮는 기간 약속까지 목록에 표시')
ok("return isYMD(rg.start) && rg.end >= today;" in app, '다가오는 약속 — 오늘 이후 시작 + 진행 중 기간 약속')
ok("prng.appendChild(el('span', 'pc-range-txt', rtxt));" in app and ".plan-card .pc-range-txt{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}" in css,
   '약속 카드 — 기간 배지 텍스트 랩(잘림 대응)')
ok("rtxt += ' · ' + (dayDiff(rgP.start, S.dyDate) + 1) + '일째';" in app, '약속 카드 — 날짜 선택 시 N일째')
ok("if (lbl) top.appendChild(el('span', 'pc-dd' + ((lbl === '오늘' || lbl === '진행 중') ? ' today' : ''), lbl));" in app,
   '약속 카드 — 진행 중 배지 강조')
ok("cls += ' pl-rng' + (pConnL ? ' pl-l' : '') + (pConnR ? ' pl-r' : '');" in app, '달력 — pl-rng + 앞/뒤 연결(pl-l/pl-r)')
ok("var pLead = !c.out ? plLead[key] : null;" in app, '달력 — 기간 약속 덮인 날 pl-rng')
ok("pConnL = !!pPrev && String(pPrev.id) === String(pLead.id);" in app and "pConnR = !!pNext && String(pNext.id) === String(pLead.id);" in app,
   '달력 — 같은 주줄에서 같은 약속일 때만 이어 붙인다')
ok("var pbar = el('span', 'pl-bar' + (pConnL ? ' pl-l' : '') + (pConnR ? ' pl-r' : ''));" in app and
   "pbar.style.background = PLAN_COLORS[pLead.color || 'pink'].hex;" in app,
   '달력 — 선택한 색상 태그 색 띠(pl-bar)')
ok("if (psm[key] || dm[key]) {" in app and "if (psm[key]) {" in app, '달력 — 하루 약속만 점(•) · 일기 점 그대로')
ok("(S.plans || []).forEach(function (p) { planForEachDay(p, function (ds) { add(ds, p.sender); }); });" in app,
   'authDaysMap — 약속 작성자도 기간 내내 표시')
ok(".dy-cell .pl-bar{position:absolute;" in css and ".dy-cell .pl-bar.pl-l{" in css and ".dy-cell .pl-bar.pl-r{" in css,
   'CSS — 기간 약속 띠 · 3px 틈 이어 칠하기')
ok(".dy-cell.pl-rng .mini-badges{bottom:11px}" in css, 'CSS — 띠가 있으면 점을 살짝 위로')
ok(".dy-cal-foot i.rp{" in css and '<i class="rp"></i>기간 약속' in html, '달력 범례 — 기간 약속')
ok(".plan-card .pc-range{" in css and ".plan-card .pc-range-ic{" in css, 'CSS — 약속 카드 기간 배지')
ok(".dy-cell.dy-rng{background:#ede4ff;color:#5b21b6}" in css and "cls += ' dy-rng' + (prevOn ? ' rng-l' : '') + (nextOn ? ' rng-r' : '');" in app,
   'v70 기간 일기 연속 색칠 회귀 없음')
ok("var inRange = !c.out && !!rgm[key];" in app and ".dy-cell.dy-rng.sel{" in css, 'v70 기간 일기 선택 표시 회귀 없음')
ok("var isTab = list.id === 'tabDiaryList';" in app and "rows.filter(function (d) { return diaryCovers(d, sel); })" in app,
   'v70 일기 날짜 필터 회귀 없음')

print('\n[7] 구문')
try:
    quickjs.Context().eval('new Function(' + json.dumps(app) + ')')
    ok(True, 'app.js 구문 오류 없음 (quickjs Function 파싱)')
except Exception as e:
    ok(False, 'app.js 구문 오류 없음', str(e)[:300])
try:
    quickjs.Context().eval('new Function(' + json.dumps(sw) + ')')
    ok(True, 'sw.js 구문 오류 없음')
except Exception as e:
    ok(False, 'sw.js 구문 오류 없음', str(e)[:300])

print('\n총 %d검사 · 실패 %d' % (checks, len(fails)))
if fails:
    for f in fails:
        print('  ❌', f)
    sys.exit(1)
print('✅ v72 정적·로직 점검 모두 통과')
