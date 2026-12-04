-- ═══════════════════════════════════════════════════════════════
--  my finance · Supabase 스키마
--  데이터가 아닌 '구조'만 있습니다. 그대로 커밋해도 안전합니다.
--
--  실행 위치: Supabase 대시보드 → SQL Editor → 붙여넣고 Run
--  실행하면 이 앱은 저장 위치를 자동으로
--    "내 계정 · finance_state (RLS)" 로 바꿉니다.
--  (실행 전에도 앱은 auth.users.user_metadata 로 동작합니다.
--   다만 그 경로는 테이블 단위 RLS가 아니라 계정 메타데이터 보호에 의존합니다.)
-- ═══════════════════════════════════════════════════════════════

-- 1) 사용자 1명당 1행. 모든 금융 기록은 jsonb 배열로 이 행 안에만 존재한다.
create table if not exists public.finance_state (
  user_id       uuid primary key references auth.users(id) on delete cascade,
  accounts      jsonb       not null default '[]'::jsonb,  -- 계좌·카드
  transactions  jsonb       not null default '[]'::jsonb,  -- 입출금(가계부)
  fixed_costs   jsonb       not null default '[]'::jsonb,  -- 월 고정비
  subscriptions jsonb       not null default '[]'::jsonb,  -- 구독
  revenue       jsonb       not null default '[]'::jsonb,  -- 채널별 매출·정산
  goals         jsonb       not null default '{}'::jsonb,  -- 월 수익/저축 목표
  updated_at    timestamptz not null default now()
);

comment on table public.finance_state is 'my finance 개인 재산관리 상태. 행은 auth.uid() 본인만 접근.';

-- 2) RLS 강제
alter table public.finance_state enable row level security;
alter table public.finance_state force  row level security;

-- 3) 본인 행만 select/insert/update/delete
drop policy if exists "own finance select" on public.finance_state;
create policy "own finance select" on public.finance_state
  for select to authenticated
  using (auth.uid() = user_id);

drop policy if exists "own finance insert" on public.finance_state;
create policy "own finance insert" on public.finance_state
  for insert to authenticated
  with check (auth.uid() = user_id);

drop policy if exists "own finance update" on public.finance_state;
create policy "own finance update" on public.finance_state
  for update to authenticated
  using (auth.uid() = user_id)
  with check (auth.uid() = user_id);

drop policy if exists "own finance delete" on public.finance_state;
create policy "own finance delete" on public.finance_state
  for delete to authenticated
  using (auth.uid() = user_id);

-- 4) 권한: 로그인 사용자에게만 테이블 권한, 비로그인(anon)은 전부 회수
revoke all on public.finance_state from anon;
revoke all on public.finance_state from public;
grant select, insert, update, delete on public.finance_state to authenticated;

-- 5) updated_at 자동 갱신
create or replace function public.finance_touch_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at := now();
  return new;
end;
$$;

drop trigger if exists trg_finance_state_updated on public.finance_state;
create trigger trg_finance_state_updated
  before update on public.finance_state
  for each row execute function public.finance_touch_updated_at();

-- 6) 확인용(선택): 아래를 실행하면 정책이 보인다.
--    select tablename, policyname, cmd, qual from pg_policies where tablename = 'finance_state';
