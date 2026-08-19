begin;

create schema if not exists raw;
create schema if not exists groundtruth;

comment on schema raw is 'Immutable external source payloads; never exposed through the public API.';
comment on schema groundtruth is 'Normalized canonical and derived GROUNDTRUTH data.';

-- Phase 0 created these ledger tables in public. Move them behind the internal boundary.
alter table public.data_sources set schema groundtruth;
alter table public.pipeline_runs set schema groundtruth;

alter table groundtruth.data_sources
    add column source_type text not null default 'procurement',
    add column license_name text,
    add column license_url text,
    add column is_public boolean not null default false,
    add constraint data_sources_source_type_check
        check (source_type in ('procurement', 'satellite', 'administrative', 'derived', 'demo'));

create or replace function groundtruth.set_updated_at()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
    new.updated_at = now();
    return new;
end;
$$;

create table raw.source_records (
    id uuid primary key default gen_random_uuid(),
    data_source_id uuid not null references groundtruth.data_sources(id),
    pipeline_run_id uuid references groundtruth.pipeline_runs(id),
    external_source_id text not null,
    record_type text not null,
    source_url text,
    retrieved_at timestamptz not null,
    payload jsonb not null,
    payload_hash text not null,
    provenance jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    constraint source_records_external_source_id_not_blank
        check (btrim(external_source_id) <> ''),
    constraint source_records_record_type_not_blank check (btrim(record_type) <> ''),
    constraint source_records_payload_object check (jsonb_typeof(payload) = 'object'),
    constraint source_records_payload_hash_format check (payload_hash ~ '^[a-f0-9]{64}$'),
    unique (data_source_id, record_type, external_source_id, payload_hash)
);

comment on table raw.source_records is
    'Append-only immutable source payloads. A changed payload creates a new hash/version.';

create or replace function raw.prevent_source_record_mutation()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
    raise exception 'raw.source_records is append-only';
end;
$$;

create trigger source_records_immutable
before update or delete on raw.source_records
for each row execute function raw.prevent_source_record_mutation();

create table groundtruth.projects (
    id uuid primary key default gen_random_uuid(),
    data_source_id uuid not null references groundtruth.data_sources(id),
    pipeline_run_id uuid references groundtruth.pipeline_runs(id),
    source_record_id uuid references raw.source_records(id),
    external_source_id text not null,
    name text not null,
    description text,
    country_code text not null,
    administrative_area text,
    locality text,
    sector text not null default 'infrastructure',
    project_status text not null default 'unknown',
    is_synthetic boolean not null default false,
    is_public boolean not null default false,
    published_at timestamptz,
    provenance jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint projects_external_source_id_not_blank check (btrim(external_source_id) <> ''),
    constraint projects_name_not_blank check (btrim(name) <> ''),
    constraint projects_country_code_format check (country_code ~ '^[A-Z]{2}$'),
    constraint projects_publication_consistency check (not is_public or published_at is not null),
    unique (data_source_id, external_source_id)
);

create table groundtruth.organizations (
    id uuid primary key default gen_random_uuid(),
    data_source_id uuid not null references groundtruth.data_sources(id),
    pipeline_run_id uuid references groundtruth.pipeline_runs(id),
    source_record_id uuid references raw.source_records(id),
    external_source_id text not null,
    canonical_name text not null,
    normalized_name text not null,
    organization_type text not null default 'other',
    country_code text,
    registration_id text,
    address_text text,
    provenance jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint organizations_external_source_id_not_blank check (btrim(external_source_id) <> ''),
    constraint organizations_canonical_name_not_blank check (btrim(canonical_name) <> ''),
    constraint organizations_normalized_name_not_blank check (btrim(normalized_name) <> ''),
    constraint organizations_country_code_format
        check (country_code is null or country_code ~ '^[A-Z]{2}$'),
    constraint organizations_type_check
        check (organization_type in ('government', 'company', 'consortium', 'individual', 'other')),
    unique (data_source_id, external_source_id)
);

create table groundtruth.organization_aliases (
    id uuid primary key default gen_random_uuid(),
    organization_id uuid not null references groundtruth.organizations(id) on delete cascade,
    pipeline_run_id uuid references groundtruth.pipeline_runs(id),
    alias text not null,
    normalized_alias text not null,
    confidence numeric(5, 4) not null,
    resolution_method text not null,
    evidence jsonb not null default '{}'::jsonb,
    requires_manual_review boolean not null default false,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint organization_aliases_alias_not_blank check (btrim(alias) <> ''),
    constraint organization_aliases_normalized_not_blank check (btrim(normalized_alias) <> ''),
    constraint organization_aliases_confidence_range check (confidence between 0 and 1),
    unique (organization_id, normalized_alias)
);

create table groundtruth.contracts (
    id uuid primary key default gen_random_uuid(),
    project_id uuid not null references groundtruth.projects(id) on delete cascade,
    data_source_id uuid not null references groundtruth.data_sources(id),
    pipeline_run_id uuid references groundtruth.pipeline_runs(id),
    source_record_id uuid references raw.source_records(id),
    issuing_organization_id uuid references groundtruth.organizations(id),
    external_source_id text not null,
    title text not null,
    description text,
    procurement_method text,
    contract_status text not null default 'unknown',
    value_amount numeric(20, 2),
    currency text,
    tender_start_at timestamptz,
    tender_end_at timestamptz,
    award_at timestamptz,
    signed_at timestamptz,
    execution_start_at timestamptz,
    planned_completion_at timestamptz,
    actual_completion_at timestamptz,
    provenance jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint contracts_external_source_id_not_blank check (btrim(external_source_id) <> ''),
    constraint contracts_title_not_blank check (btrim(title) <> ''),
    constraint contracts_value_nonnegative check (value_amount is null or value_amount >= 0),
    constraint contracts_currency_format check (currency is null or currency ~ '^[A-Z]{3}$'),
    constraint contracts_tender_dates check
        (tender_end_at is null or tender_start_at is null or tender_end_at >= tender_start_at),
    constraint contracts_execution_dates check
        (planned_completion_at is null or execution_start_at is null
            or planned_completion_at >= execution_start_at),
    unique (data_source_id, external_source_id)
);

create table groundtruth.bids (
    id uuid primary key default gen_random_uuid(),
    contract_id uuid not null references groundtruth.contracts(id) on delete cascade,
    bidder_organization_id uuid not null references groundtruth.organizations(id),
    data_source_id uuid not null references groundtruth.data_sources(id),
    pipeline_run_id uuid references groundtruth.pipeline_runs(id),
    external_source_id text not null,
    bid_status text not null default 'unknown',
    amount numeric(20, 2),
    currency text,
    submitted_at timestamptz,
    provenance jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint bids_external_source_id_not_blank check (btrim(external_source_id) <> ''),
    constraint bids_amount_nonnegative check (amount is null or amount >= 0),
    constraint bids_currency_format check (currency is null or currency ~ '^[A-Z]{3}$'),
    unique (data_source_id, external_source_id),
    unique (contract_id, bidder_organization_id, external_source_id)
);

create table groundtruth.awards (
    id uuid primary key default gen_random_uuid(),
    contract_id uuid not null references groundtruth.contracts(id) on delete cascade,
    supplier_organization_id uuid not null references groundtruth.organizations(id),
    data_source_id uuid not null references groundtruth.data_sources(id),
    pipeline_run_id uuid references groundtruth.pipeline_runs(id),
    external_source_id text not null,
    award_status text not null default 'active',
    amount numeric(20, 2),
    currency text,
    awarded_at timestamptz,
    provenance jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint awards_external_source_id_not_blank check (btrim(external_source_id) <> ''),
    constraint awards_amount_nonnegative check (amount is null or amount >= 0),
    constraint awards_currency_format check (currency is null or currency ~ '^[A-Z]{3}$'),
    unique (data_source_id, external_source_id),
    unique (contract_id, supplier_organization_id, external_source_id)
);

create table groundtruth.project_locations (
    id uuid primary key default gen_random_uuid(),
    project_id uuid not null references groundtruth.projects(id) on delete cascade,
    data_source_id uuid references groundtruth.data_sources(id),
    pipeline_run_id uuid references groundtruth.pipeline_runs(id),
    external_source_id text,
    location geography(Point, 4326) not null,
    textual_location text,
    administrative_area text,
    location_method text not null,
    confidence text not null,
    validation_status text not null default 'unverified',
    is_primary boolean not null default false,
    provenance jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint project_locations_confidence_check check (confidence in ('HIGH', 'MEDIUM', 'LOW')),
    constraint project_locations_validation_check
        check (validation_status in ('unverified', 'validated', 'rejected', 'manually_corrected'))
);

create table groundtruth.project_geometries (
    id uuid primary key default gen_random_uuid(),
    project_id uuid not null references groundtruth.projects(id) on delete cascade,
    data_source_id uuid references groundtruth.data_sources(id),
    pipeline_run_id uuid references groundtruth.pipeline_runs(id),
    external_source_id text,
    geometry geometry(Geometry, 4326) not null,
    geometry_source text not null,
    geometry_method text not null,
    confidence text not null,
    validation_status text not null default 'unverified',
    is_primary boolean not null default false,
    provenance jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint project_geometries_confidence_check check (confidence in ('HIGH', 'MEDIUM', 'LOW')),
    constraint project_geometries_validation_check
        check (validation_status in ('unverified', 'validated', 'rejected', 'manually_corrected')),
    constraint project_geometries_not_empty check (not st_isempty(geometry)),
    constraint project_geometries_valid check (st_isvalid(geometry))
);

create table groundtruth.location_corrections (
    id uuid primary key default gen_random_uuid(),
    project_id uuid not null references groundtruth.projects(id) on delete cascade,
    proposed_location geography(Point, 4326),
    proposed_geometry geometry(Geometry, 4326),
    reason text not null,
    status text not null default 'pending',
    reviewed_by text,
    reviewed_at timestamptz,
    provenance jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint location_corrections_has_geometry
        check (proposed_location is not null or proposed_geometry is not null),
    constraint location_corrections_status_check
        check (status in ('pending', 'accepted', 'rejected')),
    constraint location_corrections_review_consistency
        check ((status = 'pending' and reviewed_at is null)
            or (status <> 'pending' and reviewed_at is not null))
);

create table groundtruth.procurement_features (
    id uuid primary key default gen_random_uuid(),
    project_id uuid not null references groundtruth.projects(id) on delete cascade,
    pipeline_run_id uuid references groundtruth.pipeline_runs(id),
    feature_version text not null,
    contract_value numeric(20, 2),
    tender_duration_days integer,
    bidder_count integer,
    single_bid boolean,
    repeated_supplier_rate numeric(8, 6),
    supplier_agency_share numeric(8, 6),
    completion_delay_days integer,
    amendment_count integer,
    comparable_value_robust_z numeric(12, 6),
    missing_fields text[] not null default '{}',
    provenance jsonb not null default '{}'::jsonb,
    computed_at timestamptz not null default now(),
    created_at timestamptz not null default now(),
    constraint procurement_features_bidder_count_nonnegative
        check (bidder_count is null or bidder_count >= 0),
    constraint procurement_features_amendment_count_nonnegative
        check (amendment_count is null or amendment_count >= 0),
    constraint procurement_features_repeated_supplier_rate_range
        check (repeated_supplier_rate is null or repeated_supplier_rate between 0 and 1),
    constraint procurement_features_supplier_agency_share_range
        check (supplier_agency_share is null or supplier_agency_share between 0 and 1),
    unique (project_id, feature_version)
);

create table groundtruth.graph_features (
    id uuid primary key default gen_random_uuid(),
    project_id uuid references groundtruth.projects(id) on delete cascade,
    organization_id uuid references groundtruth.organizations(id) on delete cascade,
    pipeline_run_id uuid references groundtruth.pipeline_runs(id),
    feature_version text not null,
    degree numeric(20, 6),
    weighted_degree numeric(20, 6),
    pagerank numeric(20, 12),
    betweenness numeric(20, 12),
    community_id text,
    repeated_cobid_count integer,
    agency_concentration numeric(8, 6),
    supplier_concentration numeric(8, 6),
    provenance jsonb not null default '{}'::jsonb,
    computed_at timestamptz not null default now(),
    created_at timestamptz not null default now(),
    constraint graph_features_exactly_one_entity
        check ((project_id is not null)::integer + (organization_id is not null)::integer = 1),
    constraint graph_features_repeated_cobid_nonnegative
        check (repeated_cobid_count is null or repeated_cobid_count >= 0),
    constraint graph_features_agency_concentration_range
        check (agency_concentration is null or agency_concentration between 0 and 1),
    constraint graph_features_supplier_concentration_range
        check (supplier_concentration is null or supplier_concentration between 0 and 1)
);

create unique index graph_features_project_version_uidx
    on groundtruth.graph_features (project_id, feature_version)
    where project_id is not null;
create unique index graph_features_organization_version_uidx
    on groundtruth.graph_features (organization_id, feature_version)
    where organization_id is not null;

create table groundtruth.satellite_observations (
    id uuid primary key default gen_random_uuid(),
    project_id uuid not null references groundtruth.projects(id) on delete cascade,
    pipeline_run_id uuid references groundtruth.pipeline_runs(id),
    provider_key text not null,
    external_source_id text,
    observation_start date not null,
    observation_end date not null,
    feature_name text not null,
    feature_value numeric not null,
    quality_score numeric(5, 4),
    cloud_fraction numeric(5, 4),
    coverage_fraction numeric(5, 4),
    pipeline_version text not null,
    provenance jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    constraint satellite_observations_period_check check (observation_end >= observation_start),
    constraint satellite_observations_quality_range
        check (quality_score is null or quality_score between 0 and 1),
    constraint satellite_observations_cloud_range
        check (cloud_fraction is null or cloud_fraction between 0 and 1),
    constraint satellite_observations_coverage_range
        check (coverage_fraction is null or coverage_fraction between 0 and 1),
    unique (
        project_id,
        provider_key,
        observation_start,
        observation_end,
        feature_name,
        pipeline_version
    )
);

create table groundtruth.physical_change_events (
    id uuid primary key default gen_random_uuid(),
    project_id uuid not null references groundtruth.projects(id) on delete cascade,
    pipeline_run_id uuid references groundtruth.pipeline_runs(id),
    event_date date not null,
    event_type text not null,
    magnitude numeric,
    confidence numeric(5, 4),
    detection_method text not null,
    pipeline_version text not null,
    evidence jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    constraint physical_change_events_confidence_range
        check (confidence is null or confidence between 0 and 1),
    unique (project_id, event_date, event_type, pipeline_version)
);

create table groundtruth.temporal_features (
    id uuid primary key default gen_random_uuid(),
    project_id uuid not null references groundtruth.projects(id) on delete cascade,
    pipeline_run_id uuid references groundtruth.pipeline_runs(id),
    feature_version text not null,
    first_meaningful_change_at date,
    major_change_point_at date,
    peak_activity_at date,
    stabilization_at date,
    activity_start_offset_days integer,
    change_during_execution numeric(8, 6),
    pre_start_change numeric(8, 6),
    cluster_id text,
    cluster_description text,
    cluster_distance numeric,
    provenance jsonb not null default '{}'::jsonb,
    computed_at timestamptz not null default now(),
    created_at timestamptz not null default now(),
    constraint temporal_features_execution_change_range
        check (change_during_execution is null or change_during_execution between 0 and 1),
    constraint temporal_features_pre_start_change_range
        check (pre_start_change is null or pre_start_change between 0 and 1),
    unique (project_id, feature_version)
);

create table groundtruth.spatial_overlap_edges (
    id uuid primary key default gen_random_uuid(),
    project_a_id uuid not null references groundtruth.projects(id) on delete cascade,
    project_b_id uuid not null references groundtruth.projects(id) on delete cascade,
    pipeline_run_id uuid references groundtruth.pipeline_runs(id),
    feature_version text not null,
    intersection_area_m2 numeric,
    union_area_m2 numeric,
    overlap_ratio numeric(8, 6) not null,
    hausdorff_distance_m numeric,
    semantic_similarity numeric(8, 6),
    provenance jsonb not null default '{}'::jsonb,
    computed_at timestamptz not null default now(),
    created_at timestamptz not null default now(),
    constraint spatial_overlap_edges_ordered_pair check (project_a_id < project_b_id),
    constraint spatial_overlap_edges_overlap_range check (overlap_ratio between 0 and 1),
    constraint spatial_overlap_edges_semantic_range
        check (semantic_similarity is null or semantic_similarity between 0 and 1),
    unique (project_a_id, project_b_id, feature_version)
);

create table groundtruth.anomaly_component_scores (
    id uuid primary key default gen_random_uuid(),
    project_id uuid not null references groundtruth.projects(id) on delete cascade,
    pipeline_run_id uuid references groundtruth.pipeline_runs(id),
    component text not null,
    raw_score numeric,
    normalized_score numeric(6, 3) not null,
    weight numeric(8, 6) not null,
    contribution numeric(6, 3) not null,
    model_version text not null,
    evidence jsonb not null default '{}'::jsonb,
    computed_at timestamptz not null default now(),
    created_at timestamptz not null default now(),
    constraint anomaly_component_scores_component_check
        check (component in ('procurement', 'network', 'temporal', 'physical', 'spatial')),
    constraint anomaly_component_scores_normalized_range check (normalized_score between 0 and 100),
    constraint anomaly_component_scores_weight_range check (weight between 0 and 1),
    constraint anomaly_component_scores_contribution_range check (contribution between 0 and 100),
    unique (project_id, component, model_version)
);

create table groundtruth.reality_gap_scores (
    id uuid primary key default gen_random_uuid(),
    project_id uuid not null references groundtruth.projects(id) on delete cascade,
    pipeline_run_id uuid references groundtruth.pipeline_runs(id),
    score numeric(6, 3) not null,
    scoring_version text not null,
    is_current boolean not null default false,
    methodology jsonb not null default '{}'::jsonb,
    provenance jsonb not null default '{}'::jsonb,
    calculated_at timestamptz not null,
    created_at timestamptz not null default now(),
    constraint reality_gap_scores_score_range check (score between 0 and 100),
    unique (project_id, scoring_version)
);

create table groundtruth.anomaly_explanations (
    id uuid primary key default gen_random_uuid(),
    reality_gap_score_id uuid not null references groundtruth.reality_gap_scores(id) on delete cascade,
    component text not null,
    code text not null,
    severity numeric(5, 4) not null,
    message text not null,
    evidence jsonb not null default '{}'::jsonb,
    sort_order smallint not null default 0,
    created_at timestamptz not null default now(),
    constraint anomaly_explanations_component_check
        check (component in ('procurement', 'network', 'temporal', 'physical', 'spatial', 'multi_view')),
    constraint anomaly_explanations_code_format check (code ~ '^[A-Z][A-Z0-9_]+$'),
    constraint anomaly_explanations_severity_range check (severity between 0 and 1),
    constraint anomaly_explanations_message_not_blank check (btrim(message) <> ''),
    unique (reality_gap_score_id, code)
);

-- Stable uniqueness where upstream registration identifiers are available.
create unique index organizations_registration_uidx
    on groundtruth.organizations (country_code, registration_id)
    where registration_id is not null;
create unique index project_locations_primary_uidx
    on groundtruth.project_locations (project_id)
    where is_primary;
create unique index project_locations_external_uidx
    on groundtruth.project_locations (data_source_id, external_source_id)
    where data_source_id is not null and external_source_id is not null;
create unique index project_geometries_primary_uidx
    on groundtruth.project_geometries (project_id)
    where is_primary;
create unique index project_geometries_external_uidx
    on groundtruth.project_geometries (data_source_id, external_source_id)
    where data_source_id is not null and external_source_id is not null;
create unique index reality_gap_scores_current_uidx
    on groundtruth.reality_gap_scores (project_id)
    where is_current;

-- Spatial indexes.
create index project_locations_location_gix
    on groundtruth.project_locations using gist (location);
create index project_geometries_geometry_gix
    on groundtruth.project_geometries using gist (geometry);
create index location_corrections_location_gix
    on groundtruth.location_corrections using gist (proposed_location);
create index location_corrections_geometry_gix
    on groundtruth.location_corrections using gist (proposed_geometry);

-- Filtering, temporal access, joins, and ranking indexes.
create index source_records_source_retrieved_idx
    on raw.source_records (data_source_id, retrieved_at desc);
create index source_records_external_idx
    on raw.source_records (data_source_id, external_source_id);
create index projects_public_geography_idx
    on groundtruth.projects (country_code, administrative_area, sector)
    where is_public;
create index projects_status_idx on groundtruth.projects (project_status);
create index projects_name_idx on groundtruth.projects (lower(name));
create index organizations_name_idx on groundtruth.organizations (lower(canonical_name));
create index organization_aliases_normalized_idx
    on groundtruth.organization_aliases (normalized_alias);
create index organization_aliases_review_idx
    on groundtruth.organization_aliases (requires_manual_review, confidence)
    where requires_manual_review;
create index contracts_project_idx on groundtruth.contracts (project_id);
create index contracts_issuer_idx on groundtruth.contracts (issuing_organization_id);
create index contracts_award_idx on groundtruth.contracts (award_at desc);
create index bids_contract_idx on groundtruth.bids (contract_id);
create index bids_bidder_idx on groundtruth.bids (bidder_organization_id);
create index awards_contract_idx on groundtruth.awards (contract_id);
create index awards_supplier_idx on groundtruth.awards (supplier_organization_id);
create index procurement_features_single_bid_idx
    on groundtruth.procurement_features (single_bid, comparable_value_robust_z desc);
create index graph_features_pagerank_idx on groundtruth.graph_features (pagerank desc);
create index satellite_observations_project_period_idx
    on groundtruth.satellite_observations (project_id, observation_start, observation_end);
create index physical_change_events_project_date_idx
    on groundtruth.physical_change_events (project_id, event_date);
create index temporal_features_cluster_idx
    on groundtruth.temporal_features (cluster_id, cluster_distance desc);
create index spatial_overlap_edges_project_b_idx
    on groundtruth.spatial_overlap_edges (project_b_id);
create index spatial_overlap_edges_ratio_idx
    on groundtruth.spatial_overlap_edges (overlap_ratio desc);
create index anomaly_component_scores_ranking_idx
    on groundtruth.anomaly_component_scores (component, normalized_score desc);
create index reality_gap_scores_ranking_idx
    on groundtruth.reality_gap_scores (score desc, calculated_at desc)
    where is_current;
create index anomaly_explanations_score_order_idx
    on groundtruth.anomaly_explanations (reality_gap_score_id, sort_order, severity desc);

-- Keep updated_at consistent for mutable normalized records.
create trigger data_sources_set_updated_at before update on groundtruth.data_sources
for each row execute function groundtruth.set_updated_at();
create trigger projects_set_updated_at before update on groundtruth.projects
for each row execute function groundtruth.set_updated_at();
create trigger organizations_set_updated_at before update on groundtruth.organizations
for each row execute function groundtruth.set_updated_at();
create trigger organization_aliases_set_updated_at before update on groundtruth.organization_aliases
for each row execute function groundtruth.set_updated_at();
create trigger contracts_set_updated_at before update on groundtruth.contracts
for each row execute function groundtruth.set_updated_at();
create trigger bids_set_updated_at before update on groundtruth.bids
for each row execute function groundtruth.set_updated_at();
create trigger awards_set_updated_at before update on groundtruth.awards
for each row execute function groundtruth.set_updated_at();
create trigger project_locations_set_updated_at before update on groundtruth.project_locations
for each row execute function groundtruth.set_updated_at();
create trigger project_geometries_set_updated_at before update on groundtruth.project_geometries
for each row execute function groundtruth.set_updated_at();
create trigger location_corrections_set_updated_at before update on groundtruth.location_corrections
for each row execute function groundtruth.set_updated_at();

-- RLS is enabled on every internal table. Raw/run data has no public policy.
alter table raw.source_records enable row level security;
alter table groundtruth.data_sources enable row level security;
alter table groundtruth.pipeline_runs enable row level security;
alter table groundtruth.projects enable row level security;
alter table groundtruth.organizations enable row level security;
alter table groundtruth.organization_aliases enable row level security;
alter table groundtruth.contracts enable row level security;
alter table groundtruth.bids enable row level security;
alter table groundtruth.awards enable row level security;
alter table groundtruth.project_locations enable row level security;
alter table groundtruth.project_geometries enable row level security;
alter table groundtruth.location_corrections enable row level security;
alter table groundtruth.procurement_features enable row level security;
alter table groundtruth.graph_features enable row level security;
alter table groundtruth.satellite_observations enable row level security;
alter table groundtruth.physical_change_events enable row level security;
alter table groundtruth.temporal_features enable row level security;
alter table groundtruth.spatial_overlap_edges enable row level security;
alter table groundtruth.anomaly_component_scores enable row level security;
alter table groundtruth.reality_gap_scores enable row level security;
alter table groundtruth.anomaly_explanations enable row level security;

create policy "Public sources are readable"
on groundtruth.data_sources for select to anon, authenticated
using (is_public);

create policy "Published projects are readable"
on groundtruth.projects for select to anon, authenticated
using (is_public and published_at is not null);

create policy "Organizations on published projects are readable"
on groundtruth.organizations for select to anon, authenticated
using (
    exists (
        select 1
        from groundtruth.contracts c
        join groundtruth.projects p on p.id = c.project_id
        where p.is_public
          and p.published_at is not null
          and c.issuing_organization_id = organizations.id
    )
    or exists (
        select 1
        from groundtruth.awards a
        join groundtruth.contracts c on c.id = a.contract_id
        join groundtruth.projects p on p.id = c.project_id
        where p.is_public
          and p.published_at is not null
          and a.supplier_organization_id = organizations.id
    )
);

create policy "Aliases of visible organizations are readable"
on groundtruth.organization_aliases for select to anon, authenticated
using (
    exists (
        select 1 from groundtruth.organizations o
        where o.id = organization_aliases.organization_id
    )
);

create policy "Contracts for published projects are readable"
on groundtruth.contracts for select to anon, authenticated
using (
    exists (
        select 1 from groundtruth.projects p
        where p.id = contracts.project_id and p.is_public and p.published_at is not null
    )
);

create policy "Bids for published projects are readable"
on groundtruth.bids for select to anon, authenticated
using (
    exists (
        select 1
        from groundtruth.contracts c
        join groundtruth.projects p on p.id = c.project_id
        where c.id = bids.contract_id and p.is_public and p.published_at is not null
    )
);

create policy "Awards for published projects are readable"
on groundtruth.awards for select to anon, authenticated
using (
    exists (
        select 1
        from groundtruth.contracts c
        join groundtruth.projects p on p.id = c.project_id
        where c.id = awards.contract_id and p.is_public and p.published_at is not null
    )
);

create policy "Locations for published projects are readable"
on groundtruth.project_locations for select to anon, authenticated
using (
    exists (
        select 1 from groundtruth.projects p
        where p.id = project_locations.project_id and p.is_public and p.published_at is not null
    )
);

create policy "Geometries for published projects are readable"
on groundtruth.project_geometries for select to anon, authenticated
using (
    exists (
        select 1 from groundtruth.projects p
        where p.id = project_geometries.project_id and p.is_public and p.published_at is not null
    )
);

create policy "Procurement features for published projects are readable"
on groundtruth.procurement_features for select to anon, authenticated
using (
    exists (
        select 1 from groundtruth.projects p
        where p.id = procurement_features.project_id and p.is_public and p.published_at is not null
    )
);

create policy "Graph features for published entities are readable"
on groundtruth.graph_features for select to anon, authenticated
using (
    (project_id is not null and exists (
        select 1 from groundtruth.projects p
        where p.id = graph_features.project_id and p.is_public and p.published_at is not null
    ))
    or (organization_id is not null and exists (
        select 1 from groundtruth.organizations o where o.id = graph_features.organization_id
    ))
);

create policy "Satellite observations for published projects are readable"
on groundtruth.satellite_observations for select to anon, authenticated
using (
    exists (
        select 1 from groundtruth.projects p
        where p.id = satellite_observations.project_id and p.is_public and p.published_at is not null
    )
);

create policy "Physical events for published projects are readable"
on groundtruth.physical_change_events for select to anon, authenticated
using (
    exists (
        select 1 from groundtruth.projects p
        where p.id = physical_change_events.project_id and p.is_public and p.published_at is not null
    )
);

create policy "Temporal features for published projects are readable"
on groundtruth.temporal_features for select to anon, authenticated
using (
    exists (
        select 1 from groundtruth.projects p
        where p.id = temporal_features.project_id and p.is_public and p.published_at is not null
    )
);

create policy "Spatial edges between published projects are readable"
on groundtruth.spatial_overlap_edges for select to anon, authenticated
using (
    exists (
        select 1 from groundtruth.projects a
        join groundtruth.projects b on b.id = spatial_overlap_edges.project_b_id
        where a.id = spatial_overlap_edges.project_a_id
          and a.is_public and a.published_at is not null
          and b.is_public and b.published_at is not null
    )
);

create policy "Component scores for published projects are readable"
on groundtruth.anomaly_component_scores for select to anon, authenticated
using (
    exists (
        select 1 from groundtruth.projects p
        where p.id = anomaly_component_scores.project_id
          and p.is_public and p.published_at is not null
    )
);

create policy "RGS for published projects is readable"
on groundtruth.reality_gap_scores for select to anon, authenticated
using (
    exists (
        select 1 from groundtruth.projects p
        where p.id = reality_gap_scores.project_id
          and p.is_public and p.published_at is not null
    )
);

create policy "Explanations for published projects are readable"
on groundtruth.anomaly_explanations for select to anon, authenticated
using (
    exists (
        select 1
        from groundtruth.reality_gap_scores r
        join groundtruth.projects p on p.id = r.project_id
        where r.id = anomaly_explanations.reality_gap_score_id
          and p.is_public and p.published_at is not null
    )
);

-- Public roles can invoke curated views, but cannot mutate canonical data.
revoke all on schema raw from anon, authenticated;
revoke all on all tables in schema raw from anon, authenticated;
revoke all on schema groundtruth from anon, authenticated;
revoke all on all tables in schema groundtruth from anon, authenticated;

grant usage on schema groundtruth to anon, authenticated;
grant select on groundtruth.data_sources,
    groundtruth.projects,
    groundtruth.organizations,
    groundtruth.contracts,
    groundtruth.awards,
    groundtruth.project_locations,
    groundtruth.project_geometries,
    groundtruth.anomaly_component_scores,
    groundtruth.reality_gap_scores,
    groundtruth.anomaly_explanations
to anon, authenticated;

-- The batch role is intentionally separate from browser roles.
grant usage on schema raw, groundtruth to service_role;
grant select, insert on raw.source_records to service_role;
grant select, insert, update, delete on all tables in schema groundtruth to service_role;
grant usage, select on all sequences in schema raw, groundtruth to service_role;

create view public.project_rankings
with (security_invoker = true)
as
with component_scores as (
    select
        s.project_id,
        s.model_version,
        max(s.normalized_score) filter (where s.component = 'procurement') as procurement_score,
        max(s.normalized_score) filter (where s.component = 'network') as network_score,
        max(s.normalized_score) filter (where s.component = 'temporal') as temporal_score,
        max(s.normalized_score) filter (where s.component = 'physical') as physical_score,
        max(s.normalized_score) filter (where s.component = 'spatial') as spatial_score
    from groundtruth.anomaly_component_scores s
    group by s.project_id, s.model_version
)
select
    p.id as project_id,
    p.external_source_id,
    p.name,
    p.description,
    p.country_code,
    p.administrative_area,
    p.locality,
    p.sector,
    p.project_status,
    p.is_synthetic,
    ds.provider_key as source_provider,
    contract_info.contract_id,
    contract_info.contract_value,
    contract_info.currency,
    contract_info.contractor_name,
    location_info.longitude,
    location_info.latitude,
    location_info.location_confidence,
    score.score as reality_gap_score,
    score.scoring_version,
    score.calculated_at,
    case
        when score.score >= 70 then 'high-priority-review'
        when score.score >= 45 then 'review'
        else 'low-review-priority'
    end as review_status,
    components.procurement_score,
    components.network_score,
    components.temporal_score,
    components.physical_score,
    components.spatial_score,
    explanation.code as primary_pattern,
    explanation.message as primary_reason
from groundtruth.projects p
join groundtruth.data_sources ds on ds.id = p.data_source_id
join groundtruth.reality_gap_scores score
    on score.project_id = p.id and score.is_current
left join component_scores components
    on components.project_id = p.id and components.model_version = score.scoring_version
left join lateral (
    select
        c.id as contract_id,
        coalesce(a.amount, c.value_amount) as contract_value,
        coalesce(a.currency, c.currency) as currency,
        o.canonical_name as contractor_name
    from groundtruth.contracts c
    left join groundtruth.awards a on a.contract_id = c.id and a.award_status = 'active'
    left join groundtruth.organizations o on o.id = a.supplier_organization_id
    where c.project_id = p.id
    order by a.awarded_at desc nulls last, c.award_at desc nulls last, c.id
    limit 1
) contract_info on true
left join lateral (
    select
        st_x(l.location::geometry) as longitude,
        st_y(l.location::geometry) as latitude,
        l.confidence as location_confidence
    from groundtruth.project_locations l
    where l.project_id = p.id
    order by l.is_primary desc, l.confidence asc, l.id
    limit 1
) location_info on true
left join lateral (
    select e.code, e.message
    from groundtruth.anomaly_explanations e
    where e.reality_gap_score_id = score.id
    order by e.sort_order, e.severity desc, e.id
    limit 1
) explanation on true
where p.is_public and p.published_at is not null;

comment on view public.project_rankings is
    'Curated public project ranking surface. RGS is review prioritization, never a fraud probability.';

create view public.project_details
with (security_invoker = true)
as
select
    ranking.*,
    coalesce((
        select jsonb_agg(
            jsonb_build_object(
                'contractId', c.id,
                'externalSourceId', c.external_source_id,
                'title', c.title,
                'status', c.contract_status,
                'value', c.value_amount,
                'currency', c.currency,
                'awardAt', c.award_at,
                'executionStartAt', c.execution_start_at,
                'plannedCompletionAt', c.planned_completion_at,
                'actualCompletionAt', c.actual_completion_at
            ) order by c.award_at desc nulls last, c.id
        )
        from groundtruth.contracts c
        where c.project_id = ranking.project_id
    ), '[]'::jsonb) as contracts,
    coalesce((
        select jsonb_agg(
            jsonb_build_object(
                'code', e.code,
                'component', e.component,
                'severity', e.severity,
                'message', e.message,
                'evidence', e.evidence
            ) order by e.sort_order, e.severity desc, e.id
        )
        from groundtruth.anomaly_explanations e
        join groundtruth.reality_gap_scores r on r.id = e.reality_gap_score_id
        where r.project_id = ranking.project_id and r.is_current
    ), '[]'::jsonb) as explanations,
    geometry_info.geometry_geojson
from public.project_rankings ranking
left join lateral (
    select st_asgeojson(g.geometry)::jsonb as geometry_geojson
    from groundtruth.project_geometries g
    where g.project_id = ranking.project_id
    order by g.is_primary desc, g.id
    limit 1
) geometry_info on true;

comment on view public.project_details is
    'Curated public investigation detail surface with structured evidence and geometry.';

grant select on public.project_rankings, public.project_details to anon, authenticated;
revoke insert, update, delete, truncate, references, trigger
on public.project_rankings, public.project_details from anon, authenticated;

commit;
