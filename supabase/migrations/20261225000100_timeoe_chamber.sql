-- TIMEŒ CHAMBER persistence: chambers, scenarios and simulation run records.
-- Apply through the project's Supabase migration process before enabling these routes.

create table if not exists public.timeoe_chambers (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null references auth.users(id) on delete cascade,
  business_id uuid null references public.businesses(id) on delete cascade,
  title text not null check (char_length(title) between 1 and 160),
  description text not null default '',
  status text not null default 'draft' check (status in ('draft','active','archived')),
  version integer not null default 1 check (version > 0),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.timeoe_scenarios (
  id uuid primary key default gen_random_uuid(),
  chamber_id uuid not null references public.timeoe_chambers(id) on delete cascade,
  owner_id uuid not null references auth.users(id) on delete cascade,
  name text not null check (char_length(name) between 1 and 160),
  mode text not null check (mode in ('historical','forecast','causal','counterfactual')),
  time_range jsonb not null default '{}'::jsonb,
  events jsonb not null default '[]'::jsonb,
  variables jsonb not null default '[]'::jsonb,
  assumptions jsonb not null default '[]'::jsonb,
  evidence jsonb not null default '[]'::jsonb,
  version integer not null default 1 check (version > 0),
  status text not null default 'draft' check (status in ('draft','ready','archived')),
  created_at timestamptz not null default now()
);

create table if not exists public.timeoe_simulation_runs (
  id uuid primary key default gen_random_uuid(),
  scenario_id uuid not null references public.timeoe_scenarios(id) on delete cascade,
  owner_id uuid not null references auth.users(id) on delete cascade,
  mode text not null check (mode in ('historical','forecast','causal','counterfactual')),
  status text not null default 'QUEUED' check (status in ('QUEUED','RUNNING','WAITING','VERIFIED','FAILED','RETRY','COMPLETED')),
  inputs jsonb not null default '{}'::jsonb,
  provenance jsonb not null default '[]'::jsonb,
  assumptions jsonb not null default '[]'::jsonb,
  model_version text not null default 'unspecified',
  result jsonb null,
  uncertainty jsonb null,
  limitations jsonb not null default '[]'::jsonb,
  error text null,
  created_at timestamptz not null default now(),
  started_at timestamptz null,
  completed_at timestamptz null
);

create index if not exists timeoe_chambers_owner_updated_idx on public.timeoe_chambers(owner_id, updated_at desc);
create index if not exists timeoe_scenarios_chamber_created_idx on public.timeoe_scenarios(chamber_id, created_at desc);
create index if not exists timeoe_runs_scenario_created_idx on public.timeoe_simulation_runs(scenario_id, created_at desc);

alter table public.timeoe_chambers enable row level security;
alter table public.timeoe_scenarios enable row level security;
alter table public.timeoe_simulation_runs enable row level security;

drop policy if exists "owners manage own chambers" on public.timeoe_chambers;
create policy "owners manage own chambers" on public.timeoe_chambers
  for all to authenticated using (owner_id = auth.uid()) with check (owner_id = auth.uid());

drop policy if exists "owners manage own scenarios" on public.timeoe_scenarios;
create policy "owners manage own scenarios" on public.timeoe_scenarios
  for all to authenticated using (owner_id = auth.uid()) with check (owner_id = auth.uid());

drop policy if exists "owners manage own simulation runs" on public.timeoe_simulation_runs;
create policy "owners manage own simulation runs" on public.timeoe_simulation_runs
  for all to authenticated using (owner_id = auth.uid()) with check (owner_id = auth.uid());

grant select, insert, update, delete on public.timeoe_chambers to authenticated;
grant select, insert, update, delete on public.timeoe_scenarios to authenticated;
grant select, insert, update, delete on public.timeoe_simulation_runs to authenticated;
