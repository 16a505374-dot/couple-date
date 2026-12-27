#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""「토끼와 흑곰」 v76 자체 점검 — 🗺️ 마그넷 지도×사진·일기 연결 · 📚 여행 앨범 · ✨ 부루마불 찬스 카드 · 📅 흑곰팡 주간 미션.

실제 app.js · index.html · sw.js 를 quickjs 로 그대로 확인한다.

검사 항목
  1) 버전 — index.html 모든 자원 ?v=76 (v=75 잔여 0) · sw.js CACHE 'couple-date-v76'
  2) 마크업 — 📚 여행 앨범 버튼·파일 입력(multiple)·다이어리 앨범 버튼 · 📅 주간 미션 버튼·시트(#weekOv·#weekList)
  3) 🗺️ 지역 연결(글 추정) — textHasCity: 지명·가이드 명소 · 앞 글자 한글 거르기(수원화성 속 화성·월아산 속 아산)
       · 흔한 낱말과 겹치는 두 글자 지명은 조사·지명꼴이 붙어야 인정(부여합니다 × · 부여에 ○ · 동해안 × · 동해 바다 ○)
  4) 🗺️ 사진·일기 연결 — 직접 연결(link) 우선 · 글 추정(text) · 다녀온 날(date) · cityMemories 묶음
  5) ✨ 부루마불 찬스 카드 — 11번 칸 = ✨ 찬스 · 찬스 덱 23장(행운 8·불운 6·이동 6·보너스 3) · 황금열쇠 24장
       · bmApplyCard: 돈 정산 · 하트 코인 · 칸 이동(to) · 앞으로 N칸(move) · AI 는 팝업 없이 로그만
  6) 📅 흑곰팡 주간 미션 — 월요일 시작 주차 계산 · 판 기록 · 블록 카운트 · 보상 받기(한 번만) · 일괄 받기 · 주 지나면 초기화
  7) 구문 — app.js 파싱 오류 없음 · 기존 함수 유지

실제 브라우저 점검은 test/v76-playwright.py 가 한다.
실행: python3 test/v76-logic-sim.py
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
    raise ValueError('unbalanced ' + name)


app = rd('app.js')
html = rd('index.html')
sw = rd('sw.js')

print('[1] 버전 v76')
ok('?v=76' in html and '?v=75' not in html, 'index.html 모든 자원 ?v=76 (v=75 잔여 0)',
   re.findall(r'\?v=7[0-9]', html))
ok(len(re.findall(r'\?v=76', html)) >= 15, 'index.html v=76 꼬리표 15곳 이상', len(re.findall(r'\?v=76', html)))
ok("var CACHE = 'couple-date-v76';" in sw, "sw.js CACHE = 'couple-date-v76'")

print('\n[2] v76 마크업')
ok('id="btnNewAlbum"' in html and 'feed-album-btn' in html, '피드에 「📚 여행 앨범」 버튼(#btnNewAlbum)')
ok(re.search(r'<input type="file" id="albumFile"[^>]*multiple', html) is not None, '앨범 파일 입력 #albumFile — multiple')
ok('id="dyAlbumBtn"' in html, '다이어리 탭에 「📚 앨범」 버튼(#dyAlbumBtn)')
ok('id="gameWeekBtn"' in html and 'id="gameWeekCount"' in html and 'id="gameWeekBar"' in html, '흑곰팡 HUD 에 주간 미션 버튼·게이지')
ok('id="weekOv"' in html and 'id="weekList"' in html and 'id="weekClose"' in html and 'id="weekOk"' in html, '주간 미션 시트(#weekOv · #weekList)')
ok('id="dyCity"' not in html and 'city_id' in app, '📍 지역 연결은 시트에서 만든다(교환일기 #dyCity · 앨범 #albumCity · 사진 #photoCity)')
ok("citySelectNode('albumCity'" in app and "inTitle.id = 'albumTitle'" in app and "cap.id = 'albumCaption'" in app and "inDate.id = 'albumDate'" in app,
   '여행 앨범 시트 — 앨범 이름·여행한 날·지역·코멘트 입력')
for f in ['openAlbumSheet(', 'uploadAlbumPhoto(', 'feedInsertRow(', 'albumNode(', 'feedGroups(', 'openCityPick(',
          'updateFeedCity(', 'cityMemoriesBox(', 'openCityDiary(', 'citySelectNode(', 'textHasCity(', 'cityMemories(']:
    ok(('function ' + f) in app, 'app.js 함수 — ' + f)

print('\n[3] 🗺️ 지역 연결(글 추정) — quickjs 실행')
ctx = quickjs.Context()
ctx.eval('var window = this;')
ctx.eval(rd('korea-map.js'))
ctx.eval(rd('city-guides.js'))
region = app[app.index('  /* ══════════════ 🗺️ 마그넷 지도 × 사진·일기 연결 (v76)'):app.index('  function renderMap() {')]
helpers = '\n'.join([fn('pad2', app), fn('parseYMD', app), fn('ymd', app), fn('addDays', app), fn('dayDiff', app),
                     fn('dayKey', app), fn('isYMD', app), fn('diaryRange', app), fn('diaryCovers', app), fn('mapRowOf', app),
                     fn('feedGroups', app)])
stub = r'''
var S = { feed: [], diaries: [], mapRows: [] };
var DIARY_RANGE_MAX = 366;
'''
case = r'''
function C(id) { return cityById(id); }
var T = {};
T.gj1 = textHasCity('경주 한옥마을에서 한복 입고 첨성대 야경 봤다', C('gyeongju'));
T.busan1 = textHasCity('부산 해운대 해수욕장 산책', C('busan'));
T.suwon1 = textHasCity('수원화성에 다녀왔어', C('suwon'));
T.hwaseong_in_suwon = textHasCity('수원화성에 다녀왔어', C('hwaseong'));
T.asan_in_wolasan = textHasCity('진주 월아산에 올랐다', C('asan'));
T.buyeo_verb = textHasCity('권한을 부여하였습니다', C('buyeo'));
T.buyeo_visit = textHasCity('부여에 다녀왔어', C('buyeo'));
T.gongju_nim = textHasCity('공주님 같아', C('gongju'));
T.gongju_visit = textHasCity('공주에서 온천했어', C('gongju'));
T.donghae_sea = textHasCity('동해 바다를 봤다', C('donghae'));
T.donghae_an = textHasCity('동해안 드라이브', C('donghae'));
T.spot_cheomseong = textHasCity('첨성대 야경', C('gyeongju'));
T.spot_hahoe = textHasCity('하회마을 배 타기', C('andong'));
T.none = textHasCity('그냥 평범한 하루였다', C('gyeongju'));
T.auto_jeju = (autoCityByText('제주도 감귤 한 상자') || {}).id || null;
T.auto_none = autoCityByText('그냥 평범한 하루였다') !== null;
T.cities = kmapCities().length;
T.tokens_gyeongju = cityTokens(C('gyeongju')).map(function (x) { return x.t; }).join(',');
T.amb_buyeo = !!CITY_AMBIG['부여'];
T.amb_gyeongju = !!CITY_AMBIG['경주'];

/* 사진·일기 연결 */
S.mapRows = [{ city_id: 'gyeongju', visited: true, visited_at: '2026-12-20' },
             { city_id: 'andong', visited: true, visited_at: '' }];
S.feed = [
  { id: 1, caption: '경주 한옥마을', city_id: '', created_at: '2026-12-01T03:00:00Z' },
  { id: 2, caption: '경주 얘기', city_id: 'busan', created_at: '2026-12-01T03:00:00Z' },
  { id: 3, caption: '그냥 사진', city_id: '', created_at: '2026-12-20T03:00:00Z' },
  { id: 4, caption: '하회마을', city_id: 'andong', created_at: '2026-12-02T03:00:00Z' }
];
S.diaries = [
  { id: 11, entry_date: '2026-12-20', end_date: '', title: '첨성대 야경', body: '예뻤다', city_id: '' },
  { id: 12, entry_date: '2026-12-19', end_date: '2026-12-21', title: '겨울 여행', body: '둘이서', city_id: '' },
  { id: 13, entry_date: '2026-12-25', end_date: '', title: '바다 보러', body: '파도 소리', city_id: 'busan' }
];
var L = {};
L.feed_text = feedCityMatch(S.feed[0], C('gyeongju'));
L.feed_explicit_wins = feedCityMatch(S.feed[1], C('gyeongju'));
L.feed_explicit_own = feedCityMatch(S.feed[1], C('busan'));
L.feed_date = feedCityMatch(S.feed[2], C('gyeongju'));
L.feed_other = feedCityMatch(S.feed[2], C('andong'));
L.feed_link = feedCityMatch(S.feed[3], C('andong'));
L.diary_text = diaryCityMatch(S.diaries[0], C('gyeongju'));
L.diary_date = diaryCityMatch(S.diaries[1], C('gyeongju'));
L.diary_explicit = diaryCityMatch(S.diaries[2], C('busan'));
L.diary_explicit_not_text = diaryCityMatch(S.diaries[2], C('gyeongju'));
var mg = cityMemories(C('gyeongju'));
L.mem_gj_photos = mg.photos.map(function (p) { return p.id; }).join(',');
L.mem_gj_diaries = mg.diaries.map(function (d) { return d.id; }).join(',');
var ma = cityMemories(C('andong'));
L.mem_ad_photos = ma.photos.map(function (p) { return p.id; }).join(',');
L.mem_ad_diaries = ma.diaries.length;
L.feed_city_id = feedCityId(S.feed[1]);
L.feed_city_id_auto = feedCityId(S.feed[0]);
L.diary_city_id_auto = diaryCityId(S.diaries[0]);
L.diary_city_id_link = diaryCityId(S.diaries[2]);

/* 📚 피드 묶음 — 같은 album_id 는 한 카드로(업로드 순), 낱장은 그대로, 처음 나온 순서 유지 */
var FG = feedGroups([
  { id: 10, album_id: 'a1', album_title: '경주', caption: 'c' },
  { id: 11, album_id: '', caption: '낱장' },
  { id: 12, album_id: 'a1', album_title: '경주', caption: 'c' },
  { id: 13, album_id: 'a2', album_title: '부산', caption: 'd' },
  { id: 14, album_id: 'a2', album_title: '부산', caption: 'd' }
]);
L.group_shape = FG.map(function (g) { return (g.album || '-') + ':' + g.items.map(function (p) { return p.id; }).join('+'); }).join(' | ');
L.n_albums = FG.filter(function (g) { return !!g.album; }).length;
L.n_singles = FG.filter(function (g) { return !g.album; }).length;
S.feed = [{ id: 12, album_id: 'a1' }, { id: 10, album_id: 'a1' }, { id: 11, album_id: '' }];
L.peers_a1 = (albumPeers({ id: 10, album_id: 'a1' }) || []).map(function (p) { return p.id; }).join(',');
L.peers_single = albumPeers({ id: 11, album_id: '' });
'''
ctx.eval(stub + '\n' + region + '\n' + helpers + '\n' + case)
T = json.loads(ctx.eval('JSON.stringify(T)'))
L = json.loads(ctx.eval('JSON.stringify(L)'))
ok(T['cities'] == 90, '지도 도시 90곳 그대로', T['cities'])
ok(T['gj1'] is True, '「경주 한옥마을에서 … 첨성대 야경」 → 경주', T['gj1'])
ok(T['busan1'] is True, '「부산 해운대 해수욕장 산책」 → 부산', T['busan1'])
ok(T['suwon1'] is True, '「수원화성에 다녀왔어」 → 수원', T['suwon1'])
ok(T['hwaseong_in_suwon'] is False, '수원화성 속 「화성」 은 화성시로 잡지 않는다', T['hwaseong_in_suwon'])
ok(T['asan_in_wolasan'] is False, '월아산 속 「아산」 은 아산시로 잡지 않는다', T['asan_in_wolasan'])
ok(T['buyeo_verb'] is False, '「권한을 부여하였습니다」 는 부여군이 아니다', T['buyeo_verb'])
ok(T['buyeo_visit'] is True, '「부여에 다녀왔어」 → 부여', T['buyeo_visit'])
ok(T['gongju_nim'] is False and T['gongju_visit'] is True, '「공주님」 × · 「공주에서」 ○', (T['gongju_nim'], T['gongju_visit']))
ok(T['donghae_sea'] is True and T['donghae_an'] is False, '「동해 바다」 ○ · 「동해안」 ×', (T['donghae_sea'], T['donghae_an']))
ok(T['spot_cheomseong'] is True and T['spot_hahoe'] is True, '가이드 명소(첨성대 → 경주 · 하회마을 → 안동)로도 찾는다', (T['spot_cheomseong'], T['spot_hahoe']))
ok(T['none'] is False, '관계없는 글은 어느 도시도 잡지 않는다', T['none'])
ok(T['auto_jeju'] == 'jeju' and T['auto_none'] is False, 'autoCityByText — 「제주도 감귤」 → 제주 · 평범한 하루 → 없음', (T['auto_jeju'], T['auto_none']))
ok(T['amb_buyeo'] is True and T['amb_gyeongju'] is False, '흔한 낱말 겹침 지명만 조사 규칙(부여) · 경주는 아님', (T['amb_buyeo'], T['amb_gyeongju']))
ok('첨성대' in T['tokens_gyeongju'] and '경주' in T['tokens_gyeongju'], '경주 토큰 — 지명 + 가이드 명소', T['tokens_gyeongju'])

ok(L['feed_text'] == 'text', '사진 캡션 「경주 한옥마을」 → 경주 text', L['feed_text'])
ok(L['feed_explicit_wins'] == '' and L['feed_explicit_own'] == 'link', '직접 연결한 사진은 글보다 직접 연결이 우선(부산 link · 경주 아님)', (L['feed_explicit_wins'], L['feed_explicit_own']))
ok(L['feed_date'] == 'date' and L['feed_other'] == '', '다녀온 날(2026-12-20)에 올린 사진 → 경주 date · 안동 아님', (L['feed_date'], L['feed_other']))
ok(L['feed_link'] == 'link', '하회마을 사진 → 안동 link', L['feed_link'])
ok(L['diary_text'] == 'text' and L['diary_date'] == 'date', '일기 — 제목·본문 지명(text) · 기간 일기가 다녀온 날을 덮으면 date', (L['diary_text'], L['diary_date']))
ok(L['diary_explicit'] == 'link' and L['diary_explicit_not_text'] == '', '일기 직접 연결(부산 link) · 경주로는 안 잡힘', (L['diary_explicit'], L['diary_explicit_not_text']))
ok(L['mem_gj_photos'] == '3,1' and L['mem_gj_diaries'] == '11,12', 'cityMemories(경주) — 사진 3·1(최신순) · 일기 11(12-20)·12(12-19)', (L['mem_gj_photos'], L['mem_gj_diaries']))
ok(L['mem_ad_photos'] == '4' and L['mem_ad_diaries'] == 0, 'cityMemories(안동) — 사진 4 · 일기 0', (L['mem_ad_photos'], L['mem_ad_diaries']))
ok(L['feed_city_id'] == 'busan' and L['feed_city_id_auto'] == 'gyeongju', 'feedCityId — 직접 연결 우선 · 없으면 글 추정', (L['feed_city_id'], L['feed_city_id_auto']))
ok(L['diary_city_id_auto'] == 'gyeongju' and L['diary_city_id_link'] == 'busan', 'diaryCityId — 글 추정 · 직접 연결', (L['diary_city_id_auto'], L['diary_city_id_link']))
ok(L['group_shape'] == 'a1:10+12 | -:11 | a2:13+14' and L['n_albums'] == 2 and L['n_singles'] == 1,
   'feedGroups — 같은 앨범은 한 카드 · 앨범 안은 업로드 순(id) · 낱장은 그대로 · 나온 순서 유지', L['group_shape'])
ok(L['peers_a1'] == '10,12' and L['peers_single'] is None, 'albumPeers — 앨범 사진 2장(id 순) · 낱장은 null', (L['peers_a1'], L['peers_single']))

print('\n[4] ✨ 부루마블 찬스 카드')
base = app[app.index('  var BM_N = 28;'):app.index('  function bmEsc(s) {')]
helpers2 = '\n'.join([fn('bmEsc', app), fn('bmNum', app), fn('bmWon', app), fn('bmSleep', app)])
bm_case = r'''
var H = { settles: [], coins: [], walks: [], lands: [], logs: [], places: 0, syncs: 0, renders: 0, asks: [], sleeps: 0 };
function bmLog(t) { H.logs.unshift(String(t)); }
function bmRender() { H.renders++; }
function bmPlaceTokens() { H.places++; }
function bmOnlineSync() { H.syncs++; }
function bmSettle(p, amt, why) { H.settles.push([p, amt, why]); return Promise.resolve(); }
function bmCharge() { return Promise.resolve(); }
function bmWalk(p, n) { H.walks.push([p, n]); BM.players[p].pos += n; return Promise.resolve(); }
function bmLand(p) { H.lands.push(p); return Promise.resolve(); }
function lotAddCoins(n) { H.coins.push(n); }
function bmSfx() {}
function bmAsk(title, body, btns) { H.asks.push({ title: title, body: body, btns: btns }); return Promise.resolve(0); }
var BM = { phase: 'play', mode: 'local', players: [{ name: '유진', em: '🐻', ai: false, cash: 10000000, pos: 11 }, { name: '은지', em: '🐰', ai: false, cash: 10000000, pos: 12 }], owners: {}, log: [], forceCard: null };
var S = { me: 'a' };
var ON = { active: false };
function setTimeout(fn, ms) { if (typeof fn === 'function') fn(); return 1; }
'''
bm_js = bm_case + '\n' + base + '\n' + helpers2 + '\n' + fn('bmInfo', app) + '\n' + fn('bmCardModal', app) + '\n' + fn('bmApplyCard', app) + r'''
var B = {};
B.n = BM_N;
B.def11 = BM_DEF[11].t;
B.info11 = bmInfo(11);
B.keys = BM_KEYS.length;
B.chance = BM_CHANCE.length;
B.kinds = {};
BM_CHANCE.forEach(function (c) { B.kinds[c.k || '?'] = (B.kinds[c.k || '?'] || 0) + 1; });
B.badPlus = BM_CHANCE.filter(function (c) { return c.k === 'plus' && !(c.amt > 0 && c.d && c.t); }).length;
B.badMinus = BM_CHANCE.filter(function (c) { return c.k === 'minus' && !(c.amt < 0 && c.d && c.t); }).length;
B.badCoin = BM_CHANCE.filter(function (c) { return c.k === 'coin' && !(c.coin > 0 && c.d && c.t); }).length;
B.badMove = BM_CHANCE.filter(function (c) { return c.k === 'move' && !((typeof c.to === 'number') || (typeof c.move === 'number')); }).length;
B.keyHasMove = BM_KEYS.filter(function (c) { return c.to != null || c.move || c.coin; }).length;
B.keyBad = BM_KEYS.filter(function (c) { return !(c.t && c.d && typeof c.amt === 'number' && c.amt !== 0); }).length;
B.chanceHasAmt = BM_CHANCE.filter(function (c) { return c.amt != null; }).length;
B.toTargets = BM_CHANCE.filter(function (c) { return c.to != null; }).map(function (c) { return c.to; }).join(',');
B.steps = BM_CHANCE.filter(function (c) { return c.move != null; }).map(function (c) { return c.move; }).join(',');
B.titles = BM_CHANCE.length - new Set(BM_CHANCE.map(function (c) { return c.t; })).size;
B.keyTitles = BM_KEYS.length - new Set(BM_KEYS.map(function (c) { return c.t; })).size;
B.keyChars = BM_KEYS.map(function (c) { return c.amt; }).filter(function (a) { return a > 0; }).length;

var plus = BM_CHANCE.filter(function (c) { return c.k === 'plus'; })[0];
var coin = BM_CHANCE.filter(function (c) { return c.k === 'coin'; })[0];
var to14 = BM_CHANCE.filter(function (c) { return c.to === 14; })[0];
var to7 = BM_CHANCE.filter(function (c) { return c.to === 7; })[0];
var mv5 = BM_CHANCE.filter(function (c) { return c.move === 5; })[0];

B.run = function () {
  var out = {};
  /* 1. 돈 카드 */
  H.logs = []; H.settles = []; BM.players[0].pos = 11; BM.players[0].ai = false; BM.mode = 'local';
  bmApplyCard(0, plus, '찬스 카드');
  out.plusSettle = H.settles.length === 1 ? H.settles[0] : null;
  /* 2. 코인 카드 */
  H.coins = []; H.logs = [];
  bmApplyCard(0, coin, '찬스 카드');
  out.coins = H.coins.slice(); out.coinLog = H.logs[0] || '';
  /* 3. 이동(to 14) */
  H.logs = []; H.lands = []; H.places = 0; H.syncs = 0;
  BM.players[0].pos = 11;
  var pr1 = bmApplyCard(0, to14, '찬스 카드');
  out.afterTo14Imm = BM.players[0].pos;
  /* 4. 이동(to 7) · 5. 앞으로 5칸 · 6. AI 는 카드 팝업 없이 로그만 */
  return pr1.then(function () {
    out.to14Land = H.lands.slice(); out.to14Log = H.logs[0] || ''; out.to14Sync = H.syncs; out.to14Places = H.places;
    H.logs = []; H.lands = [];
    BM.players[0].pos = 11;
    return bmApplyCard(0, to7, '찬스 카드');
  }).then(function () {
    out.to7Pos = BM.players[0].pos; out.to7Land = H.lands.slice();
    H.logs = []; H.lands = []; H.walks = [];
    BM.players[0].pos = 11;
    return bmApplyCard(0, mv5, '찬스 카드');
  }).then(function () {
    out.mvWalk = H.walks.slice(); out.mvPos = BM.players[0].pos; out.mvLand = H.lands.slice();
    /* 온라인 모드 — 이동 뒤 state 동기화 */
    H.syncs = 0; BM.mode = 'online'; ON.active = true; BM.players[0].pos = 11; H.lands = [];
    return bmApplyCard(0, to14, '찬스 카드').then(function () { out.onlineSync = H.syncs; BM.mode = 'local'; ON.active = false; });
  }).then(function () {
    /* AI 가 찬스 카드를 뽑으면 — 카드 팝업 없이 로그 1줄 + sleep */
    BM.mode = 'ai'; BM.players[0].ai = true; H.logs = []; H.asks = []; H.sleeps = 0;
    var r = bmCardModal(0, '✨ 찬스 카드', plus);
    out.aiReturn = r && typeof r.then === 'function';
    return r.then(function () {
      out.aiAsks = H.asks.length; out.aiLog = H.logs[0] || ''; out.aiSleeps = H.sleeps; out.aiLogs = H.logs.length;
      BM.mode = 'local'; BM.players[0].ai = false;
    });
  }).then(function () {
    /* 사람 — 찬스 카드 팝업 본문(행운 이벤트 배지 · 카드 제목 · 설명) */
    H.asks = []; H.sleeps = 0;
    return bmCardModal(0, '✨ 찬스 카드', plus).then(function () {
      out.askTitle = H.asks[0] ? H.asks[0].title : '';
      out.askBody = H.asks[0] ? H.asks[0].body : '';
      var mv = BM_CHANCE.filter(function (c) { return c.k === 'move'; })[0];
      H.asks = [];
      return bmCardModal(0, '✨ 찬스 카드', mv).then(function () { out.askMoveBody = H.asks[0] ? H.asks[0].body : ''; });
    });
  }).then(function () { R = out; }).catch(function (e) { R = { err: String(e) + ' / ' + (e && e.stack ? e.stack : '') }; });
};
var R = {};
B.run();
'''
ctx2 = quickjs.Context()
ctx2.eval(bm_js)
_guard = 0
while ctx2.execute_pending_job() and _guard < 2000:
    _guard += 1
B = json.loads(ctx2.eval('JSON.stringify({n:B.n, def11:B.def11, info11:B.info11, keys:B.keys, chance:B.chance, kinds:B.kinds, badPlus:B.badPlus, badMinus:B.badMinus, badCoin:B.badCoin, badMove:B.badMove, keyHasMove:B.keyHasMove, keyBad:B.keyBad, chanceHasAmt:B.chanceHasAmt, toTargets:B.toTargets, steps:B.steps, titles:B.titles, keyTitles:B.keyTitles, keyChars:B.keyChars})'))
ok(B['n'] == 28 and B['def11'] == 'chance', '28칸 보드 그대로 · 11번 칸 = ✨ 찬스', (B['n'], B['def11']))
ok(B['info11'].get('kind') == 'chance' and B['info11'].get('em') == '✨' and '찬스' in B['info11'].get('short', ''),
   'bmInfo(11) — ✨ 찬스 카드 칸', B['info11'])
ok(B['chance'] == 23, '찬스 덱 23장', B['chance'])
ok(B['kinds'] == {'plus': 8, 'minus': 6, 'move': 6, 'coin': 3}, '찬스 덱 구성 — 행운 8 · 불운 6 · 이동 6 · 보너스 3', B['kinds'])
ok(B['badPlus'] == 0 and B['badMinus'] == 0 and B['badCoin'] == 0 and B['badMove'] == 0,
   '찬스 카드마다 알맞은 효과값(plus>0 · minus<0 · coin>0 · move 는 to 또는 move)', (B['badPlus'], B['badMinus'], B['badCoin'], B['badMove']))
ok(B['chanceHasAmt'] == 14, '돈 카드 14장은 amt · 이동·보너스 9장은 amt 없음', B['chanceHasAmt'])
ok(B['toTargets'] == '7,14,21,3,0' and B['steps'] == '5', '이동 카드 — to 7(무인도)·14(KTX)·21(적금)·3(황금열쇠)·0(출발) · 5칸 앞으로', (B['toTargets'], B['steps']))
ok(B['titles'] == 0, '찬스 카드 제목 모두 다름(중복 0)', B['titles'])
ok(B['keys'] == 24 and B['keyTitles'] == 0, '여행 황금열쇠 24장(중복 0)', (B['keys'], B['keyTitles']))
ok(B['keyBad'] == 0 and B['keyHasMove'] == 0, '황금열쇠는 모두 돈 카드(amt)만 — 이동 카드 없음(카드 연쇄 없음)', (B['keyBad'], B['keyHasMove']))
ok('if (info.kind === \'chance\')' in fn('bmLand', app) and "bmApplyCard(p, cc, '찬스 카드')" in fn('bmLand', app)
   and 'BM.forceCard' in fn('bmLand', app), 'bmLand — ✨ 찬스 칸에서 찬스 덱 뽑기 → bmCardModal → bmApplyCard')

# 비동기 결과는 quickjs 가 마이크로태스크를 흘려보낸 뒤 읽는다 (위 B.run 체인이 모두 끝난 시점)
R = json.loads(ctx2.eval('JSON.stringify(R)'))
ok(R.get('plusSettle') == [0, 150000, '찬스 카드'], '행운 카드 → bmSettle(+15만원 · 찬스 카드)', R.get('plusSettle'))
ok(R.get('coins') == [5] and '하트 코인 +5개' in R.get('coinLog', ''), '보너스 카드 → lotAddCoins(+5) · 로그 「하트 코인 +5개」', (R.get('coins'), R.get('coinLog')))
ok(R.get('afterTo14Imm') == 14 and R.get('to14Land') == [0] and 'KTX 환승역' in R.get('to14Log', ''),
   '이동 카드(to 14) → 14번 KTX 환승역으로 이동 후 착지 처리', (R.get('afterTo14Imm'), R.get('to14Land'), R.get('to14Log')))
ok(R.get('to14Places', 0) == 1 and R.get('to14Sync', 0) == 0, '이동 뒤 토큰 다시 놓기(bmPlaceTokens 1회) · 한 폰 모드에서는 동기화 0회', (R.get('to14Places'), R.get('to14Sync')))
ok(R.get('to7Pos') == 7 and R.get('to7Land') == [0], '이동 카드(to 7) → 무인도 7번 착지 처리', (R.get('to7Pos'), R.get('to7Land')))
ok(R.get('mvWalk') == [[0, 5]] and R.get('mvPos') == 16 and R.get('mvLand') == [0], '앞으로 5칸 카드 → bmWalk(5) 11→16 · 착지 처리', (R.get('mvWalk'), R.get('mvPos'), R.get('mvLand')))
ok(R.get('onlineSync', 0) >= 1, '온라인 모드에서 이동 카드 뒤 bmOnlineSync 호출', R.get('onlineSync'))
ok(R.get('aiReturn') is True and R.get('aiAsks') == 0 and R.get('aiLogs') == 1 and '(+15만원)' in R.get('aiLog', ''),
   'AI 가 찬스 카드를 뽑으면 팝업 없이 로그 한 줄(+15만원)', (R.get('aiReturn'), R.get('aiAsks'), R.get('aiLogs'), R.get('aiLog')))
ok(R.get('askTitle') == '✨ 찬스 카드' and '행운 이벤트' in R.get('askBody', '') and 'KTX 조기 예매 성공' in R.get('askBody', ''),
   '사람이 뽑으면 「✨ 찬스 카드」 팝업 — 행운 이벤트 배지 · 카드 제목', (R.get('askTitle'), R.get('askBody', '')[:80]))
ok('이동 이벤트' in R.get('askMoveBody', ''), '이동 카드 팝업에는 🚌 이동 이벤트 배지', R.get('askMoveBody', '')[:80])

print('\n[5] 📅 흑곰팡 주간 목표 미션 — quickjs 실행')
wk_txt = app[app.index('  var WK_MISSIONS = ['):app.index('  function wkOpen() {')]
wk_stub = r'''
var H2 = { coins: [], toasts: [], paints: 0, store: {} };
var localStorage = { getItem: function (k) { return Object.prototype.hasOwnProperty.call(H2.store, k) ? H2.store[k] : null; },
  setItem: function (k, v) { H2.store[k] = String(v); }, removeItem: function (k) { delete H2.store[k]; } };
function safeRoomKey(c) { return String(c).replace(/[^a-zA-Z0-9_-]/g, '_'); }
function todayStr() { return H2.today || '2026-12-27'; }
function toast(m) { H2.toasts.push(String(m)); }
function lotAddCoins(n) { H2.coins.push(n); }
function lotEnsure() {}
var LOT = { coins: 0 };
var S = { code: 'v76room', me: 'a' };
var G = { on: true, started: true };
function setTimeout(fn, ms) { return 1; }
function clearTimeout(id) {}
'''
wk_helpers = '\n'.join([fn('pad2', app), fn('parseYMD', app), fn('ymd', app), fn('addDays', app), fn('fmtNum', app)])
wk_js = wk_stub + '\n' + wk_helpers + '\n' + wk_txt + r'''
function wkPaint() { H2.paints++; }
var W = {};
W.mon_sun = wkMonday('2026-12-27');
W.mon_mon = wkMonday('2026-12-21');
W.mon_next = wkMonday('2026-12-28');
W.mon_jan3 = wkMonday('2027-01-03');
W.mon_jan4 = wkMonday('2027-01-04');
W.range = wkRangeText();
W.week = wkMonday(todayStr());
W.missN = WK_MISSIONS.length;
W.goals = WK_MISSIONS.map(function (m) { return m.id + ':' + m.goal + ':' + m.coin; }).join(' ');
wkEnsure();
W.zero = wkClaimable().length;
W.c1 = wkRecordRun(1500, 3);
W.s1 = { plays: WK.plays, best: WK.best, total: WK.total, maxLv: WK.maxLv, cleared: WK.cleared, cl: wkClaimable().length };
wkRecordRun(600, 1);
W.s2 = { plays: WK.plays, best: WK.best, total: WK.total, maxLv: WK.maxLv };
W.c3 = wkRecordRun(5000, 2);
W.s3 = { plays: WK.plays, best: WK.best, total: WK.total, maxLv: WK.maxLv, cl: wkClaimable().length };
G.on = false; wkAddCleared(120); W.clearedOff = WK.cleared;
G.on = true; G.started = true; wkAddCleared(70); W.clearedMid = WK.cleared; wkAddCleared(60); W.cleared = WK.cleared;
W.clAfterClear = wkClaimable().length;
W.claim1 = wkClaim('play3'); W.coins1 = H2.coins.slice();
W.claim1again = wkClaim('play3'); W.coins1again = H2.coins.slice();
W.claimAll = wkClaimAll(); W.coinsAll = H2.coins.slice();
W.claimAllAgain = wkClaimAll(); W.coinsAllAgain = H2.coins.slice();
W.claimedIds = Object.keys(WK.claimed).filter(function (k) { return WK.claimed[k]; }).sort().join(',');
W.doneClear = wkDone(wkMission('clear120'));
W.saved = JSON.parse(H2.store[wkKey()] || '{}');
/* 다음 주 — 저장된 주차가 다르면 초기화 */
H2.store[wkKey()] = JSON.stringify({ week: '2026-12-14', plays: 7, best: 9999, total: 20000, maxLv: 9, cleared: 500, claimed: { play3: true } });
WK.key = ''; wkEnsure();
W.nextWeek = { week: WK.week, plays: WK.plays, best: WK.best, total: WK.total, maxLv: WK.maxLv, cleared: WK.cleared, cl: wkClaimable().length, claimed: Object.keys(WK.claimed).length };
/* 같은 주 저장값은 그대로 되살린다 */
H2.store[wkKey()] = JSON.stringify({ week: W.week, plays: 2, best: 1600, total: 3000, maxLv: 2, cleared: 40, claimed: { best1500: true } });
WK.key = ''; wkEnsure();
W.restore = { plays: WK.plays, best: WK.best, total: WK.total, cleared: WK.cleared, claimedBest: !!WK.claimed.best1500, cl: wkClaimable().length };
/* 내 쪽/상대 쪽 저장 키가 다르다 */
W.me = S.me; S.me = 'b'; W.keyB = wkKey(); S.me = 'a'; W.keyA = wkKey();
'''
ctx3 = quickjs.Context()
ctx3.eval(wk_js)
W = json.loads(ctx3.eval('JSON.stringify(W)'))
ok(W['mon_sun'] == '2026-12-21' and W['mon_mon'] == '2026-12-21', '일요일(12-27)이 속한 주의 월요일 = 12-21', (W['mon_sun'], W['mon_mon']))
ok(W['mon_next'] == '2026-12-28' and W['mon_jan3'] == '2026-12-28' and W['mon_jan4'] == '2027-01-04',
   '월요일(12-28)·다음 주 일요일(1-3) → 12-28 · 1-4 → 1-4', (W['mon_next'], W['mon_jan3'], W['mon_jan4']))
ok(W['range'] == '12/21 ~ 12/27' and W['week'] == '2026-12-21', '주간 범위 표시 「12/21 ~ 12/27」', (W['range'], W['week']))
ok(W['missN'] == 5 and W['goals'] == 'play3:3:15 best1500:1500:20 total6000:6000:30 lv3:3:25 clear120:120:20',
   '주간 목표 5개 — 판 3 · 한 판 1,500점 · 누적 6,000점 · Lv.3 · 블록 120개 (보상 15/20/30/25/20)', W['goals'])
ok(W['zero'] == 0, '새 주에는 받을 보상 0', W['zero'])
ok(W['c1'] == 2 and W['s1'] == {'plays': 1, 'best': 1500, 'total': 1500, 'maxLv': 3, 'cleared': 0, 'cl': 2},
   '한 판(1,500점 · Lv.3) → 판 1 · 최고 1500 · 누적 1500 · Lv.3 · 보상 2개(1,500점·Lv.3)', W['s1'])
ok(W['s2'] == {'plays': 2, 'best': 1500, 'total': 2100, 'maxLv': 3}, '두 번째 판(600점) — 최고점 유지 · 누적 2,100', W['s2'])
ok(W['c3'] == 4 and W['s3'] == {'plays': 3, 'best': 5000, 'total': 7100, 'maxLv': 3, 'cl': 4},
   '세 번째 판(5,000점) → 판 3 · 누적 7,100 · 보상 4개', W['s3'])
ok(W['clearedOff'] == 0 and W['clearedMid'] == 70 and W['cleared'] == 130 and W['clAfterClear'] == 5,
   '블록 터뜨리기 — 게임 중일 때만 세고 70+60=130 · 120개 넘어 보상 5개', (W['clearedOff'], W['clearedMid'], W['cleared'], W['clAfterClear']))
ok(W['claim1'] is True and W['coins1'] == [15], '「받기」 → 🪙 하트 코인 +15', (W['claim1'], W['coins1']))
ok(W['claim1again'] is False and W['coins1again'] == [15], '같은 보상은 두 번 받지 않는다', (W['claim1again'], W['coins1again']))
ok(W['claimAll'] == 95 and W['coinsAll'] == [15, 95], '남은 4개 일괄 받기 → 🪙 +95 (20+30+25+20)', (W['claimAll'], W['coinsAll']))
ok(W['claimAllAgain'] == 0 and W['coinsAllAgain'] == [15, 95], '이미 다 받은 뒤 일괄 받기 → 0 · 코인 그대로', (W['claimAllAgain'], W['coinsAllAgain']))
ok(W['claimedIds'] == 'best1500,clear120,lv3,play3,total6000', '받은 보상 5개 모두 claimed', W['claimedIds'])
ok(W['saved'].get('week') == '2026-12-21' and W['saved'].get('plays') == 3 and W['saved'].get('claimed', {}).get('play3') is True,
   'localStorage 저장 — week · plays · claimed', W['saved'])
ok(W['nextWeek'] == {'week': '2026-12-21', 'plays': 0, 'best': 0, 'total': 0, 'maxLv': 0, 'cleared': 0, 'cl': 0, 'claimed': 0},
   '저장된 주차가 지난주면 새 주로 초기화(진행도·받은 보상 0)', W['nextWeek'])
ok(W['restore'] == {'plays': 2, 'best': 1600, 'total': 3000, 'cleared': 40, 'claimedBest': True, 'cl': 0},
   '같은 주 저장값은 그대로 되살린다(이미 받은 best1500 은 claimed · 받을 보상 0)', W['restore'])
ok(W['keyA'] != W['keyB'] and W['keyA'].endswith('_a') and W['keyB'].endswith('_b'), '저장 키 — 방·사람별로 다르다', (W['keyA'], W['keyB']))
ok(W['doneClear'] is True, 'clear120 은 120개에서 목표 달성', W['doneClear'])

print('\n[6] 구문 · 기존 함수')
try:
    quickjs.Context().eval('(function(){' + app + '\n})')
    ok(True, 'app.js 구문 오류 없음')
except Exception as e:
    ok(False, 'app.js 구문 오류 없음', e)
for f in ['function bmOnlineConnect(', 'function bmOnlineOnMsg(', 'function bmRender(', 'function bmPlayHtml(',
          'function bmOpen(', 'function bmClose(', 'function bmBind(', 'function bmStart(', 'function onBmState(',
          'function onBmRoll(', 'function bmDiceShow(', 'function bmLand(', 'function bmWalk(', 'function bmNextTurn(',
          'function openCitySheet(', 'function renderMap(', 'function renderFeed(', 'function openDiarySheet(',
          'function openLightbox(', 'function openPhotoSheet(', 'function uploadPhoto(', 'function renderDiary(']:
    ok(f in app, '기존 함수 유지 — ' + f)
ok('window.__bmForceCard' in app and 'window.__wk' in app and 'window.__wkSet' in app and 'window.__v76' in app,
   '점검용 훅 — __bmForceCard · __wk · __wkSet · __v76')
ok('isSoloCode' in app and 'btnSoloTest' in html, '🧪 혼자 테스트하기(1인 체험) 그대로')

print('\n검사 %d · 실패 %d' % (checks, len(fails)))
for f in fails:
    print('  ❌', f)
sys.exit(1 if fails else 0)
