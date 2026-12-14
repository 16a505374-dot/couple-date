-- 「토끼와 흑곰」 v40 — 📅 다이어리 탭(약속/일정) · 생년월일 · ↩️ 답장
-- 적용 대상: Supabase 프로젝트 couple-date (njydvqnzdfuecffandoj)
--
-- 1) couple_plans — 다이어리 탭의 둘의 데이트 약속/일정.
--    - plan_date(YYYY-MM-DD) : 약속 날
--    - title / place / memo   : 제목(필수) · 장소 · 메모
--    - sender('a'|'b')        : 만든 사람 (유진 a · 은지 b)
-- 2) couple_rooms.birth_a / birth_b — 유진·은지의 생년월일(YYYY-MM-DD, 빈 값 = 미입력).
--    띠(12간지) · 별자리 궁합과 생일 D-day 를 계산하는 데 쓴다.
-- 3) couple_messages.reply_to — 카톡식 인용 답장.
--    { "id": 123, "sender": "b", "text": "원본 미리보기" } / 답장이 아니면 null.

create table if not exists public.couple_plans (
  id bigserial primary key,
  room_code text not null,
  sender text not null default 'a',
  plan_date text not null default '',
  title text not null default '',
  place text not null default '',
  memo text not null default '',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists couple_plans_room_idx
  on public.couple_plans (room_code, plan_date asc, id asc);

alter table public.couple_plans enable row level security;

drop policy if exists "couple_plans anon all" on public.couple_plans;
create policy "couple_plans anon all" on public.couple_plans
  for all to public using (true) with check (true);

grant select, insert, update, delete on table public.couple_plans to anon, authenticated;
grant usage, select on sequence public.couple_plans_id_seq to anon, authenticated;

comment on table public.couple_plans is '📅 커플 다이어리 — 둘의 데이트 약속/일정';

do $$
begin
  if not exists (
    select 1 from pg_publication_tables
    where pubname = 'supabase_realtime' and schemaname = 'public' and tablename = 'couple_plans'
  ) then
    alter publication supabase_realtime add table public.couple_plans;
  end if;
end $$;

-- 🎂 생년월일
alter table public.couple_rooms add column if not exists birth_a text not null default '';
alter table public.couple_rooms add column if not exists birth_b text not null default '';
comment on column public.couple_rooms.birth_a is '🎂 유진(a) 생년월일 YYYY-MM-DD — 띠·별자리 궁합, 생일 D-day';
comment on column public.couple_rooms.birth_b is '🎂 은지(b) 생년월일 YYYY-MM-DD — 띠·별자리 궁합, 생일 D-day';

-- ↩️ 카톡식 답장 (원본 id·보낸사람·미리보기 스냅샷)
alter table public.couple_messages add column if not exists reply_to jsonb;
comment on column public.couple_messages.reply_to is '↩️ 답장 원본 — {"id":123,"sender":"b","text":"미리보기"} / null 이면 일반 톡';

grant select, insert, update, delete on public.couple_rooms to anon, authenticated;
grant select, insert, update, delete on public.couple_messages to anon, authenticated;
