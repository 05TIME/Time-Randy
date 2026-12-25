-- Link a CHAMBER simulation run to its immutable HAUNTRACE trace.
alter table public.timeoe_execution_traces
  add constraint timeoe_execution_traces_trace_id_unique unique (trace_id);

alter table public.timeoe_simulation_runs
  add column if not exists hauntrace_trace_id uuid null;

alter table public.timeoe_simulation_runs
  add constraint timeoe_simulation_runs_hauntrace_trace_fk
  foreign key (hauntrace_trace_id)
  references public.timeoe_execution_traces(trace_id)
  on delete set null;

create unique index if not exists timeoe_simulation_runs_hauntrace_trace_idx
  on public.timeoe_simulation_runs (hauntrace_trace_id)
  where hauntrace_trace_id is not null;
