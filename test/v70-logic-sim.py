#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""「토끼와 흑곰」 v70 자체 점검 — 🗓️ 교환일기 기간(시작일~종료일) 선택 & 달력 연속 색칠.

실제 app.js · sw.js 코드를 quickjs 로 그대로 돌려서 확인한다.

검사 항목
  1) 버전 — index.html 의 모든 자원이 ?v=70 · sw.js CACHE 'couple-date-v70' · ?v=69 잔여 0
  2) DB · 배선 — couple_diaries.end_date 저장 · end_date 없는 옛 DB 면 그 필드만 빼고 재시도 ·
     마이그레이션 파일(add column if not exists end_date) · 기존 컬럼/기능 회귀 없음
  3) 기간 풀이(diaryRange · diaryCovers · diaryForEachDay)
       · 예전 단일 일기(end_date 없음/'')는 하루(ranged false, days 1)로 그대로 읽힌다
       · 종료일 == 시작일 → 하루 · 종료일 < 시작일 → 하루(안전)
       · 10일~15일 → 6일간 · 10~15일만 덮고 9·16일은 덮지 않는다
       · 달을 넘는 기간(12/28~1/2) → 6일간 · 라벨 '12월 28일(일) ~ 1월 2일(금)'
       · 최대 1년(366일) 상한
  4) 달력 지도(diaryRangeDaysMap · diaryDaysMap · authDaysMap) — 기간의 모든 날이 잡히고
     하루 일기는 기간 색칠 대상이 아니다 · 작성자(🐻/🐰)도 기간 내내 표시된다
  5) 시트 · 달력 · 카드 UI 배선 — 시작일/종료일 두 칸 · 미리보기 · 하루로 · dy-rng/rng-l/rng-r ·
     날짜 클릭 시 필터된 일기 · 편집/삭제 버튼은 그대로
  6) 구문 — app.js · sw.js 파싱 오류 없음

실제 브라우저 동작 점검은 test/v70-diary-range-playwright.py 가 한다.
실행: python3 test/v70-logic-sim.py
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


html, sw, app, css = rd('index.html'), rd('sw.js'), rd('app.js'), rd('style.css')

print('[1] 버전')
vers = re.findall(r'\?v=(\d+)', html)
ok(bool(vers) and set(vers) == {'70'}, 'index.html 자원이 전부 ?v=70', sorted(set(vers)))
ok(vers.count('70') >= 14, 'index.html ?v=70 개수', len(vers))
ok('?v=69' not in html, 'index.html 에 ?v=69 잔여 없음')
ok("var CACHE = 'couple-date-v70';" in sw, "sw.js CACHE = 'couple-date-v70'")
ok('app.js?v=70' in html and 'style.css?v=70' in html, 'app.js · style.css 가 ?v=70 으로 로드')

print('\n[2] DB · 배선')
ok("end_date: rng.ranged ? rng.end : ''" in app, "저장 시 end_date — 기간이 아니면 ''(하루)")
ok("if (r.error && /end_date/i.test(r.error.message || ''))" in app, 'end_date 없는 옛 DB 면 그 필드만 빼고 재시도')
ok("delete row.end_date;" in app, '재시도 때 end_date 필드 삭제')
ok('function diaryRange(d)' in app and 'var DIARY_RANGE_MAX = 366;' in app, '기간 풀이 + 1년 상한')
ok('function diaryCovers(d, ds)' in app and 'function diaryForEachDay(d, fn)' in app, '기간 포함 판정 · 날짜 순회')
ok('function diaryRangeShort(s, e)' in app, '기간 라벨 함수')
mig = rd('supabase/migrations/20261221_couple_diaries_end_date.sql')
ok('add column if not exists end_date text not null default' in mig, '마이그레이션 — end_date 컬럼 (기본값 \'\', 기존 행 무변경)', mig[:80])
ok('couple_diaries' in mig and 'comment on column' in mig, '마이그레이션 — couple_diaries.end_date 주석')
# 회귀 — 기존 저장/표시는 그대로
ok("entry_date: rng.start," in app, 'entry_date = 시작일 그대로 저장(기존 컬럼)')
ok("sb.from('couple_diaries').update(row).eq('id', d.id)" in app and "sb.from('couple_diaries').insert(row)" in app,
   '수정/추가 경로 유지')
ok("hearts" in app and "comments" in app and "toggleDiaryHeart" in app, '하트·댓글 회귀 없음')
ok("plan_time" in app and "f-time-row" in css, 'v51 약속 시간 회귀 없음')
ok("dy-cell" in css and ".dy-cell.sel" in css and ".mini-badges i.di" in css, '달력 선택·일기 점 회귀 없음')

print('\n[3] 기간 풀이 (quickjs 로 실제 함수 실행)')
parts = ['var DIARY_RANGE_MAX = 366;', 'var S = { diaries: [], plans: [] };']
for name in ['pad2', 'todayStr', 'parseYMD', 'ymd', 'addDays', 'dayDiff', 'diaryDateLabel', 'isYMD',
             'diaryRange', 'diaryCovers', 'diaryRangeShort', 'diaryForEachDay',
             'diaryDaysMap', 'diaryRangeDaysMap', 'authDaysMap', 'authSides']:
    parts.append(fn(name, app))
harness = '\n'.join(parts) + r'''
function daysOf(d) {
  var out = [];
  diaryForEachDay(d, function (ds) { out.push(ds); });
  return out.join(',');
}
var R = {};
R.legacy = diaryRange({ entry_date: '2026-12-03' });
R.emptyEnd = diaryRange({ entry_date: '2026-12-03', end_date: '' });
R.sameEnd = diaryRange({ entry_date: '2026-12-03', end_date: '2026-12-03' });
R.backEnd = diaryRange({ entry_date: '2026-12-05', end_date: '2026-12-01' });
R.bad = diaryRange({ entry_date: '2026-12-05', end_date: '2026-13-99' });
R.noDate = diaryRange({});
R.rng = diaryRange({ entry_date: '2026-12-10', end_date: '2026-12-15' });
R.rngDays = daysOf({ entry_date: '2026-12-10', end_date: '2026-12-15' });
R.legacyDays = daysOf({ entry_date: '2026-12-10' });
R.short = diaryRangeShort('2026-12-10', '2026-12-15');
R.shortCross = diaryRangeShort('2026-12-28', '2027-01-02');
R.cross = diaryRange({ entry_date: '2026-12-28', end_date: '2027-01-02' });
R.crossDays = daysOf({ entry_date: '2026-12-28', end_date: '2027-01-02' });
R.huge = diaryRange({ entry_date: '2026-01-01', end_date: '2030-01-01' });
R.cover = [
  diaryCovers({ entry_date: '2026-12-10', end_date: '2026-12-15' }, '2026-12-09'),
  diaryCovers({ entry_date: '2026-12-10', end_date: '2026-12-15' }, '2026-12-10'),
  diaryCovers({ entry_date: '2026-12-10', end_date: '2026-12-15' }, '2026-12-12'),
  diaryCovers({ entry_date: '2026-12-10', end_date: '2026-12-15' }, '2026-12-15'),
  diaryCovers({ entry_date: '2026-12-10', end_date: '2026-12-15' }, '2026-12-16'),
  diaryCovers({ entry_date: '2026-12-10' }, '2026-12-10'),
  diaryCovers({ entry_date: '2026-12-10' }, '2026-12-11'),
  diaryCovers({ entry_date: '2026-12-10' }, ''),
  diaryCovers({ entry_date: '2026-12-10', end_date: '2026-12-15' }, '2026-12-1')
];
R.rngDates = String(R.rng.start) + '|' + String(R.rng.end) + '|' + String(R.rng.days) + '|' + String(R.rng.ranged);
R.legacyStr = String(R.legacy.days) + '|' + String(R.legacy.ranged) + '|' + R.legacy.start + '|' + R.legacy.end;

/* 지도 함수 — 기간 일기(10~15, 작성자 a) + 하루 일기(3일, 작성자 b) + 하루 일기(12일, 작성자 b) */
S.diaries = [
  { id: 1, entry_date: '2026-12-10', end_date: '2026-12-15', sender: 'a' },
  { id: 2, entry_date: '2026-12-03', end_date: '', sender: 'b' },
  { id: 3, entry_date: '2026-12-12', end_date: '2026-12-12', sender: 'b' }
];
S.plans = [{ plan_date: '2026-12-20', sender: 'a' }];
var dm = diaryDaysMap(), rm = diaryRangeDaysMap(), am = authDaysMap();
R.rngMap = Object.keys(rm).sort().join(',');
R.dmMap = Object.keys(dm).sort().join(',');
R.am = {};
['2026-12-03', '2026-12-05', '2026-12-09', '2026-12-10', '2026-12-12', '2026-12-15', '2026-12-16', '2026-12-20'].forEach(function (k) {
  R.am[k] = authSides(am[k]).join('');
});
R.am12 = authSides(am['2026-12-12']).join('');
R.am15 = authSides(am['2026-12-15']).join('');
R.am16 = authSides(am['2026-12-16']).join('');
R.am3 = authSides(am['2026-12-03']).join('');
R.am20 = authSides(am['2026-12-20']).join('');
JSON.stringify(R);
'''
ctx = quickjs.Context()
R = json.loads(ctx.eval(harness))
ok(R['legacy']['days'] == 1 and R['legacy']['ranged'] is False and R['legacy']['end'] == '2026-12-03',
   '예전 단일 일기(end_date 없음) → 하루 · ranged false', R['legacy'])
ok(R['emptyEnd']['ranged'] is False and R['emptyEnd']['days'] == 1, "end_date '' → 하루", R['emptyEnd'])
ok(R['sameEnd']['ranged'] is False and R['sameEnd']['days'] == 1, '종료일 == 시작일 → 하루', R['sameEnd'])
ok(R['backEnd']['ranged'] is False and R['backEnd']['days'] == 1, '종료일 < 시작일 → 하루로 안전 처리', R['backEnd'])
ok(R['bad']['ranged'] is False, '망가진 종료일 → 하루로 안전 처리', R['bad'])
ok(R['noDate']['ranged'] is False and R['noDate']['days'] == 1, '날짜 없는 행 → 안전', R['noDate'])
ok(R['rngDates'] == '2026-12-10|2026-12-15|6|true', '10일~15일 → 6일간 ranged', R['rngDates'])
ok(R['rngDays'] == ','.join('2026-12-%02d' % d for d in range(10, 16)), '10~15일만 순회한다', R['rngDays'])
ok(R['legacyDays'] == '2026-12-10', '하루 일기는 그날 하루만 순회', R['legacyDays'])
ok(R['short'] == '12월 10일(목) ~ 15일(화)', "라벨 — '12월 10일(목) ~ 15일(화)'", R['short'])
ok(R['cross']['days'] == 6 and R['crossDays'] == '2026-12-28,2026-12-29,2026-12-30,2026-12-31,2027-01-01,2027-01-02',
   '달을 넘는 기간(12/28~1/2) → 6일간', (R['cross'], R['crossDays']))

ok(R['shortCross'] == '12월 28일(월) ~ 1월 2일(토)', "달 넘는 라벨 — '12월 28일(월) ~ 1월 2일(토)'", R['shortCross'])
ok(R['huge']['days'] == 366 and R['huge']['ranged'] is True, '아주 긴 기간은 366일에서 상한', R['huge'])
ok(R['cover'] == [False, True, True, True, False, True, False, False, False],
   'diaryCovers — 기간 밖(9·16일)·하루 일기·빈 날짜·잘린 날짜 안전', R['cover'])

print('\n[4] 달력 지도 — 기간 일기는 모든 날, 하루 일기는 기간 색칠 대상 아님')
ok(R['rngMap'] == ','.join('2026-12-%02d' % d for d in range(10, 16)),
   'diaryRangeDaysMap = 12/10~12/15만 (하루 일기 3일·12일 제외)', R['rngMap'])
exp_dm = ['2026-12-03'] + ['2026-12-%02d' % d for d in range(10, 16)]
ok(R['dmMap'] == ','.join(exp_dm), 'diaryDaysMap — 기간 날 + 하루 일기 날', R['dmMap'])
ok(R['am15'] == 'a' and R['am16'] == '' and R['am3'] == 'b' and R['am20'] == 'a',
   'authDaysMap — 기간 내내 작성자(a) 표시, 기간 밖·약속 작성자 그대로', R['am'])
ok(R['am12'] == 'ab', '12일 — 기간 일기(a)와 그날 하루 일기(b) 둘 다 → ab', R['am12'])

print('\n[5] 시트 · 달력 · 카드 UI 배선')
ok("inDate.setAttribute('aria-label', '시작일')" in app, "시작일 입력칸 (aria-label '시작일')")
ok("inEnd.setAttribute('aria-label', '종료일 (선택)')" in app, "종료일 입력칸 (aria-label '종료일 (선택)')")
ok("'날짜 — 기간으로도 고를 수 있어요'" in app, '날짜 라벨에 기간 안내')
ok("'하루로'" in app and "fSumClr.addEventListener('click', function () { inEnd.value = '';" in app,
   '「하루로」 버튼 — 종료일 비우기')
ok("fSumTxt.textContent = '🗓️ ' + diaryRangeShort(r.start, r.end) + ' · ' + r.days + '일간';" in app,
   '시트 미리보기 — 기간 · N일간')
ok("toast('종료일은 시작일보다 뒤여야 해요')" in app, '종료일이 더 빠르면 저장 막고 안내')
ok("toast('기간은 최대 1년까지 고를 수 있어요')" in app, '1년 넘는 기간 저장 막고 안내')
ok("inDate.value = (d && d.entry_date) || presetDate || todayStr();" in app, '새 일기 — 고른 날짜(달력 선택)로 시작일 미리 채움')
ok("openDiarySheet(null, S.dyDate || '')" in app, '「✍️ 일기 쓰기」가 달력에서 고른 날짜를 넘긴다')
ok("var dInit = diaryRange(d || {});" in app and "inEnd.value = dInit.ranged ? dInit.end : '';" in app,
   '고치기 시트 — 저장된 기간을 시작일·종료일로 복원')
ok("var rgD = diaryRange(d);" in app and "art.appendChild(rng);" in app, '일기 카드 — 기간 배지 🗓️')
ok("var inRange = !c.out && !!rgm[key];" in app, '달력 — 기간 덮인 날 색칠 대상')
ok("cls += ' dy-rng' + (prevOn ? ' rng-l' : '') + (nextOn ? ' rng-r' : '');" in app,
   '달력 — dy-rng + 앞/뒤 연결(rng-l/rng-r)')
ok("var prevOn = col > 0 && !cells[ci - 1].out && !!rgm[ymd(cells[ci - 1].d)];" in app and
   "var nextOn = col < 6 && ci + 1 < cells.length && !cells[ci + 1].out && !!rgm[ymd(cells[ci + 1].d)];" in app,
   '주줄(일→토 / 월→일)을 넘어 이어 붙이지 않는다')
ok("(dm[key] ? (inRange ? ' 기간 일기' : ' 일기') : '')" in app, 'aria-label — 기간 일기')
ok("S.dyDate = (S.dyDate === key) ? '' : key;" in app and 'renderPlanCalendar(); renderPlanList(); renderDiary();' in app,
   '날짜 클릭 → 달력 · 약속 · 일기 필터 모두 갱신')
ok("var isTab = list.id === 'tabDiaryList';" in app and "var sel = isTab ? (S.dyDate || '') : '';" in app,
   '날짜 필터는 다이어리 탭 교환일기에만 적용(사진 피드 일기는 전체 유지)')
ok("rows.filter(function (d) { return diaryCovers(d, sel); })" in app, '선택한 날을 덮는 기간 일기까지 조회')
ok("'↩️ 전체 일기 보기'" in app, '필터 해제 버튼 「↩️ 전체 일기 보기」')
ok("if (d.sender === S.me)" in app and "aria-label', '일기 고치기'" in app and "aria-label', '일기 지우기'" in app,
   '필터된 카드에서도 내 일기 수정 ✏️ · 삭제 🗑 그대로')
ok(".dy-cell.dy-rng{background:#ede4ff;color:#5b21b6}" in css, 'CSS — 기간 색칠 배경')
ok(".dy-cell.dy-rng.rng-l{" in css and ".dy-cell.dy-rng.rng-r{" in css, 'CSS — 연결된 쪽 모서리 펴기')
ok(".dy-cell.dy-rng.rng-l::after{" in css and ".dy-cell.dy-rng.rng-r::after{" in css, 'CSS — 3px 틈 이어 칠하기')
ok(".dy-cell.dy-rng.sel{background:#dfd0ff;box-shadow:0 0 0 2px #7c3aed inset}" in css, 'CSS — 기간 칸 선택 표시')
ok('<i class="rg"></i>기간 일기' in html and '.dy-cal-foot i.rg{' in css, '달력 범례 — 기간 일기')
ok('.sheet .f .f-date-row{' in css and '.fd-cell{' in css and '.f-date-sum{' in css and '.fds-clear{' in css,
   'CSS — 시트 날짜 두 칸 · 미리보기 · 하루로')
ok('.diary .d-range{' in css and '.diary-selbar{' in css and '.dsb-txt{' in css, 'CSS — 카드 기간 배지 · 필터 바')

print('\n[6] 구문')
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
print('✅ v70 정적·로직 점검 모두 통과')
