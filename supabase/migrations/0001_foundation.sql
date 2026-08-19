begin;

create extension if not exists pgcrypto;
create extension if not exists postgis;

create table if not exists public.data_sources (
    id uuid primary key default gen_random_uuid(),
    provider_key text not null unique,
    display_name text not null,
    source_url text,
    country_code text,
    provenance jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint data_sources_country_code_format
        check (country_code is null or country_code ~ '^[A-Z]{2}$')
);

create table if not exists public.pipeline_runs (
    id uuid primary key default gen_random_uuid(),
    data_source_id uuid references public.data_sources(id),
    pipeline_name text not null,
    pipeline_version text not null,
    status text not null check (status in ('running', 'succeeded', 'failed', 'partial')),
    started_at timestamptz not null default now(),
    finished_at timestamptz,
    success_count integer not null default 0 check (success_count >= 0),
    skip_count integer not null default 0 check (skip_count >= 0),
    error_count integer not null default 0 check (error_count >= 0),
    warnings jsonb not null default '[]'::jsonb,
    metadata jsonb not null default '{}'::jsonb,
    constraint pipeline_runs_finished_after_start
        check (finished_at is null or finished_at >= started_at)
);

create index if not exists pipeline_runs_source_started_idx
    on public.pipeline_runs (data_source_id, started_at desc);

alter table public.data_sources enable row level security;
alter table public.pipeline_runs enable row level security;

comment on table public.data_sources is
    'Versioned provenance for external procurement and satellite providers.';
comment on table public.pipeline_runs is
    'Restartable batch-run ledger with structured outcome counts.';

commit;

