-- 「토끼와 흑곰」 주기 탭 — 🌸 실제 생리한 날 직접 기록 (v33)
-- couple_rooms.period_days: { "YYYY-MM-DD": true }
--   키가 있는 날짜 = 사용자가 직접 '생리했어요'로 남긴 실제 생리일.
--   예상(자동 계산)과 구분해서 지난 날짜에도 그대로 보인다.
--   default '{}'::jsonb 이므로 기존 방은 빈 기록으로 시작한다.

alter table public.couple_rooms
  add column if not exists period_days jsonb not null default '{}'::jsonb;

comment on column public.couple_rooms.period_days is
  '🌸 실제 생리한 날 직접 기록 — { "YYYY-MM-DD": true } (양쪽 실시간 동기화)';

-- anon/authenticated 는 테이블 단위 권한을 이미 갖고 있으므로 새 컬럼도 함께 열린다.
grant select, insert, update, delete on public.couple_rooms to anon, authenticated;
