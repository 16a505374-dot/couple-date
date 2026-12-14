-- 「토끼와 흑곰」 v42 — 🎮 팡! 레벨 시스템 (최고 레벨 저장)
-- 적용 대상: Supabase 프로젝트 couple-date (njydvqnzdfuecffandoj)
--
-- couple_rooms.level_a / level_b
--   - 유진(a)·은지(b)가 「토끼와 흑곰 팡!」에서 도달한 최고 레벨 (Lv.1 부터).
--   - 점수(score_a/score_b)와 함께 저장해 게임 카드·결과 화면에서 「최고점 · Lv.」 로 보여 준다.
--   - 기본값 1 → 기존 행도 그대로 동작. 컬럼이 없는 DB 에서는 앱이 레벨 없이 저장한다(폴백).

alter table public.couple_rooms
  add column if not exists level_a integer not null default 1;
alter table public.couple_rooms
  add column if not exists level_b integer not null default 1;

comment on column public.couple_rooms.level_a is
  '🎮 유진(a) 「팡!」 최고 레벨 (1부터)';
comment on column public.couple_rooms.level_b is
  '🎮 은지(b) 「팡!」 최고 레벨 (1부터)';

grant select, insert, update, delete on public.couple_rooms to anon, authenticated;
