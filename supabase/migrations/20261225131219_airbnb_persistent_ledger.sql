create table if not exists public.airbnb_properties (
 id uuid primary key default gen_random_uuid(),
 owner_id uuid not null references auth.users(id) on delete cascade,
 property_name text not null default 'Lekki Phase 1 — 2BR',
 currency text not null default 'NGN',
 nightly_rate numeric(14,2) not null default 150000 check (nightly_rate >= 0),
 outstanding_obligation numeric(14,2) not null default 0 check (outstanding_obligation >= 0),
 target_monthly_fixed_costs numeric(14,2) not null default 0 check (target_monthly_fixed_costs >= 0),
 created_at timestamptz not null default now(),
 updated_at timestamptz not null default now(),
 unique(owner_id, property_name)
);
create table if not exists public.airbnb_bookings (
 id uuid primary key default gen_random_uuid(),
 owner_id uuid not null references auth.users(id) on delete cascade,
 property_id uuid not null references public.airbnb_properties(id) on delete cascade,
 external_booking_id text not null,
 source text not null default 'manual' check (source in ('manual','airbnb_ical','other')),
 guest_label text,
 check_in date not null,
 check_out date not null,
 nightly_rate numeric(14,2) not null check (nightly_rate >= 0),
 platform_fee numeric(14,2) not null default 0 check (platform_fee >= 0),
 status text not null default 'confirmed' check (status in ('tentative','confirmed','cancelled','completed')),
 raw_payload jsonb not null default '{}'::jsonb,
 created_at timestamptz not null default now(),
 updated_at timestamptz not null default now(),
 check (check_out > check_in),
 unique(owner_id, property_id, external_booking_id),
 unique(id, owner_id)
);
create table if not exists public.airbnb_expenses (
 id uuid primary key default gen_random_uuid(),
 owner_id uuid not null references auth.users(id) on delete cascade,
 property_id uuid not null references public.airbnb_properties(id) on delete cascade,
 external_expense_id text not null,
 category text not null,
 amount numeric(14,2) not null check (amount >= 0),
 expense_date date not null default current_date,
 note text not null default '',
 created_at timestamptz not null default now(),
 unique(owner_id, property_id, external_expense_id)
);
create table if not exists public.airbnb_tasks (
 id uuid primary key default gen_random_uuid(),
 owner_id uuid not null references auth.users(id) on delete cascade,
 property_id uuid not null references public.airbnb_properties(id) on delete cascade,
 kind text not null,
 title text not null,
 due_at timestamptz,
 assignee text,
 note text not null default '',
 status text not null default 'open' check (status in ('open','in_progress','done','cancelled')),
 priority text not null default 'normal' check (priority in ('low','normal','high','urgent')),
 created_at timestamptz not null default now(),
 updated_at timestamptz not null default now()
);
create table if not exists public.airbnb_inventory (
 id uuid primary key default gen_random_uuid(),
 owner_id uuid not null references auth.users(id) on delete cascade,
 property_id uuid not null references public.airbnb_properties(id) on delete cascade,
 item text not null,
 quantity integer not null default 0 check (quantity >= 0),
 reorder_level integer not null default 0 check (reorder_level >= 0),
 updated_at timestamptz not null default now(),
 unique(owner_id, property_id, item)
);
create table if not exists public.airbnb_maintenance (
 id uuid primary key default gen_random_uuid(),
 owner_id uuid not null references auth.users(id) on delete cascade,
 property_id uuid not null references public.airbnb_properties(id) on delete cascade,
 title text not null,
 severity text not null default 'normal' check (severity in ('low','normal','high','urgent')),
 note text not null default '',
 status text not null default 'open' check (status in ('open','in_progress','resolved','cancelled')),
 created_at timestamptz not null default now(),
 updated_at timestamptz not null default now()
);
create index if not exists airbnb_bookings_owner_dates_idx on public.airbnb_bookings(owner_id, property_id, check_in, check_out);
create index if not exists airbnb_expenses_owner_date_idx on public.airbnb_expenses(owner_id, property_id, expense_date);
create index if not exists airbnb_tasks_owner_due_idx on public.airbnb_tasks(owner_id, property_id, status, due_at);
create index if not exists airbnb_maintenance_owner_status_idx on public.airbnb_maintenance(owner_id, property_id, status);
create index if not exists airbnb_bookings_property_fk_idx on public.airbnb_bookings(property_id);
create index if not exists airbnb_expenses_property_fk_idx on public.airbnb_expenses(property_id);
create index if not exists airbnb_tasks_property_fk_idx on public.airbnb_tasks(property_id);
create index if not exists airbnb_inventory_property_fk_idx on public.airbnb_inventory(property_id);
create index if not exists airbnb_maintenance_property_fk_idx on public.airbnb_maintenance(property_id);
alter table public.airbnb_properties enable row level security;
alter table public.airbnb_bookings enable row level security;
alter table public.airbnb_expenses enable row level security;
alter table public.airbnb_tasks enable row level security;
alter table public.airbnb_inventory enable row level security;
alter table public.airbnb_maintenance enable row level security;
create policy "owners manage own Airbnb properties" on public.airbnb_properties for all to authenticated using ((select auth.uid()) = owner_id) with check ((select auth.uid()) = owner_id);
create policy "owners manage own Airbnb bookings" on public.airbnb_bookings for all to authenticated using ((select auth.uid()) = owner_id) with check ((select auth.uid()) = owner_id);
create policy "owners manage own Airbnb expenses" on public.airbnb_expenses for all to authenticated using ((select auth.uid()) = owner_id) with check ((select auth.uid()) = owner_id);
create policy "owners manage own Airbnb tasks" on public.airbnb_tasks for all to authenticated using ((select auth.uid()) = owner_id) with check ((select auth.uid()) = owner_id);
create policy "owners manage own Airbnb inventory" on public.airbnb_inventory for all to authenticated using ((select auth.uid()) = owner_id) with check ((select auth.uid()) = owner_id);
create policy "owners manage own Airbnb maintenance" on public.airbnb_maintenance for all to authenticated using ((select auth.uid()) = owner_id) with check ((select auth.uid()) = owner_id);
grant select, insert, update, delete on public.airbnb_properties, public.airbnb_bookings, public.airbnb_expenses, public.airbnb_tasks, public.airbnb_inventory, public.airbnb_maintenance to authenticated;
