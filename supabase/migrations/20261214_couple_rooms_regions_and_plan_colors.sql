-- 「토끼와 흑곰」 v42 — ☀️ 동네 실시간 날씨 · 🗓️ 약속 색상 태그
-- 적용 대상: Supabase 프로젝트 couple-date (njydvqnzdfuecffandoj)
--
-- 1) couple_rooms.region_a / region_b
--    - 유진(a)·은지(b)의 동네. 값은 korea-map.js 의 도시 id (예: 'daegu', 'pohang').
--    - 빈 문자열('') = 아직 고르지 않음 → 홈 카드가 「📍 동네 설정하기」를 보여 준다.
--    - 앱은 이 id 로 위도·경도를 찾아 Open-Meteo 에서 현재 기온·최저/최고·강수확률을 받아 온다.
--    - 두 사람 폰이 같은 방 행을 쓰므로 값이 바뀌면 realtime UPDATE 로 양쪽 카드가 함께 갱신된다.
--
-- 2) couple_plans.color
--    - 약속/일정 색상 태그 키: 'pink' | 'blue' | 'mint' | 'amber' | 'purple' | 'orange'
--    - ''(기본값)이거나 모르는 값이면 앱이 'pink' 로 안전하게 대체한다 (옛 행·옛 화면 호환).

alter table public.couple_rooms
  add column if not exists region_a text not null default '';
alter table public.couple_rooms
  add column if not exists region_b text not null default '';

comment on column public.couple_rooms.region_a is
  '☀️ 유진(a) 동네 — korea-map.js 도시 id (예: daegu). 빈 값 = 미설정';
comment on column public.couple_rooms.region_b is
  '☀️ 은지(b) 동네 — korea-map.js 도시 id (예: pohang). 빈 값 = 미설정';

alter table public.couple_plans
  add column if not exists color text not null default '';

comment on column public.couple_plans.color is
  '🗓️ 약속 색상 태그 — pink|blue|mint|amber|purple|orange ('' = pink 로 표시)';

-- 새 컬럼도 테이블 단위 권한을 그대로 따라간다 (anon/authenticated 는 이미 전체 권한 보유).
grant select, insert, update, delete on public.couple_rooms to anon, authenticated;
grant select, insert, update, delete on public.couple_plans to anon, authenticated;
