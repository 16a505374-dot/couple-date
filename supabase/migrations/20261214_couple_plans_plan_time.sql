-- 「토끼와 흑곰」 v51 — ⏰ 약속 시간
-- 적용 대상: Supabase 프로젝트 couple-date (njydvqnzdfuecffandoj)
--
-- 1) couple_plans.plan_time — 다이어리 탭 약속의 시간.
--    - 'HH:MM' (24시간, 예: '18:30') 한 가지 형식으로만 저장한다.
--    - 빈 문자열('') 또는 NULL = 종일·미정. 화면에는 시간이 있는 약속만 '⏰ 오후 6:30' 로 나온다.
--    - DEFAULT 를 두지 않고 NULL 을 허용해서 v50 이전 행은 손대지 않는다
--      (옛 행은 NULL 로 남고 앱이 「시간 없음」으로 읽는다). 데이터 UPDATE 없음.

alter table public.couple_plans
  add column if not exists plan_time text;

comment on column public.couple_plans.plan_time is
  '⏰ 약속 시간 HH:MM (24시간, 예: 18:30) — 빈 값/NULL 이면 종일·미정';

-- 새 컬럼도 테이블 단위 권한을 그대로 따라간다 (anon/authenticated 는 이미 전체 권한 보유).
grant select, insert, update, delete on public.couple_plans to anon, authenticated;
