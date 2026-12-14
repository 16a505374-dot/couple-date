-- 「토끼와 흑곰」 v39 — 📖 커플 교환일기 + 🎮 미니게임 최고점
-- 적용 대상: Supabase 프로젝트 couple-date (njydvqnzdfuecffandoj)
--
-- 1) couple_diaries : 두 사람이 하루 한 장씩 쓰는 교환일기.
--    - entry_date(YYYY-MM-DD) : 일기장의 날짜
--    - sender('a'|'b')        : 쓴 사람 (유진 a · 은지 b)
--    - mood / weather         : 🥰 설렘 · 😊 행복 · 😴 피곤 · 🥺 서운 · 🔥 열정 / ☀️ ⛅ 🌧️ ❄️
--    - hearts jsonb           : { "a": true, "b": true } 사람별 하트 하나
--    - comments jsonb         : [ { "id": 1699999999999, "sender": "b", "text": "…", "at": "ISO" } ]
--      (댓글은 일기 행에 함께 담아 UPDATE 한 번으로 양쪽에 실시간 전달 — 방 인원이 둘뿐이라 안전)
-- 2) couple_rooms.score_a / score_b : 「토끼와 흑곰 팡!」 개인 최고점 (실시간 대결 보드)

create table if not exists public.couple_diaries (
  id bigserial primary key,
  room_code text not null,
  sender text not null default 'a',
  entry_date text not null default '',
  mood text not null default '',
  weather text not null default '',
  title text not null default '',
  body text not null default '',
  hearts jsonb not null default '{}'::jsonb,
  comments jsonb not null default '[]'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists couple_diaries_room_idx
  on public.couple_diaries (room_code, entry_date desc, id desc);

alter table public.couple_diaries enable row level security;

drop policy if exists "couple_diaries anon all" on public.couple_diaries;
create policy "couple_diaries anon all" on public.couple_diaries
  for all to public using (true) with check (true);

grant select, insert, update, delete on table public.couple_diaries to anon, authenticated;
grant usage, select on sequence public.couple_diaries_id_seq to anon, authenticated;

comment on table public.couple_diaries is '📖 커플 교환일기 — 하루 한 장, 둘이 서로 읽고 하트·댓글';

-- 실시간(양쪽 폰 즉시 동기화) 발행에 등록
do $$
begin
  if not exists (
    select 1 from pg_publication_tables
    where pubname = 'supabase_realtime' and schemaname = 'public' and tablename = 'couple_diaries'
  ) then
    alter publication supabase_realtime add table public.couple_diaries;
  end if;
end $$;

-- 🎮 팡! 최고점
alter table public.couple_rooms
  add column if not exists score_a integer not null default 0;
alter table public.couple_rooms
  add column if not exists score_b integer not null default 0;

comment on column public.couple_rooms.score_a is '🎮 「토끼와 흑곰 팡!」 유진(a) 최고점';
comment on column public.couple_rooms.score_b is '🎮 「토끼와 흑곰 팡!」 은지(b) 최고점';

-- couple_rooms 는 이미 supabase_realtime 발행에 들어 있어 점수 UPDATE 가 상대 화면에 바로 간다.
grant select, insert, update, delete on public.couple_rooms to anon, authenticated;
