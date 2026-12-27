-- 「토끼와 흑곰」 v76 — 🗺️ 마그넷 지도 × 사진·일기 연결 + 📚 여행 앨범
-- 적용 대상: Supabase 프로젝트 couple-date (njydvqnzdfuecffandoj)
--
-- 1) couple_feed (사진 피드)
--    · city_id     : 이 사진이 찍힌/연결된 지도 지역(시·군) id (korea-map.js 의 KOREA_MAP.cities[].id).
--                    빈 문자열 '' = 연결 안 함(지도 상세에서는 글·날짜로 자동 추정도 함께 본다).
--    · album_id    : 한 번에 올린 「여행 앨범」 묶음 id. 빈 문자열이면 낱장 사진.
--    · album_title : 여행 앨범 이름 (예: 경주 1박 2일). 앨범 사진에만 채운다.
-- 2) couple_diaries (교환일기)
--    · city_id     : 이 일기가 연결된 지도 지역(시·군) id. 빈 문자열 '' = 연결 안 함.
--
-- 새 테이블·새 실시간 발행 없음 — 기존 테이블에 기본값 있는 컬럼만 더한다(기존 행·Realtime·정책 그대로).

alter table public.couple_feed
  add column if not exists city_id text not null default '';
alter table public.couple_feed
  add column if not exists album_id text not null default '';
alter table public.couple_feed
  add column if not exists album_title text not null default '';

alter table public.couple_diaries
  add column if not exists city_id text not null default '';

comment on column public.couple_feed.city_id is 'v76 🗺️ 연결된 지도 지역(시·군) id — 빈 문자열이면 연결 안 함';
comment on column public.couple_feed.album_id is 'v76 📚 한 번에 올린 여행 앨범 묶음 id — 빈 문자열이면 낱장';
comment on column public.couple_feed.album_title is 'v76 📚 여행 앨범 이름';
comment on column public.couple_diaries.city_id is 'v76 🗺️ 연결된 지도 지역(시·군) id — 빈 문자열이면 연결 안 함';

create index if not exists couple_feed_room_city_idx
  on public.couple_feed (room_code, city_id);
create index if not exists couple_diaries_room_city_idx
  on public.couple_diaries (room_code, city_id);

grant select, insert, update, delete on table public.couple_feed to anon, authenticated;
grant select, insert, update, delete on table public.couple_diaries to anon, authenticated;
