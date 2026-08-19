begin;

alter table groundtruth.procurement_features
    add column currency text,
    add column award_delay_days integer,
    add column agency_supplier_hhi numeric(8, 6),
    add column agency_bidder_hhi numeric(8, 6),
    add constraint procurement_features_currency_format
        check (currency is null or currency ~ '^[A-Z]{3}$'),
    add constraint procurement_features_supplier_hhi_range
        check (agency_supplier_hhi is null or agency_supplier_hhi between 0 and 1),
    add constraint procurement_features_bidder_hhi_range
        check (agency_bidder_hhi is null or agency_bidder_hhi between 0 and 1);

create table groundtruth.organization_resolution_clusters (
    id uuid primary key,
    pipeline_run_id uuid references groundtruth.pipeline_runs(id),
    resolution_version text not null,
    canonical_organization_id uuid references groundtruth.organizations(id),
    canonical_name text not null,
    confidence numeric(5, 4) not null,
    status text not null,
    member_count integer not null,
    evidence jsonb not null default '{}'::jsonb,
    computed_at timestamptz not null,
    created_at timestamptz not null default now(),
    constraint organization_resolution_clusters_name_not_blank
        check (btrim(canonical_name) <> ''),
    constraint organization_resolution_clusters_confidence_range
        check (confidence between 0 and 1),
    constraint organization_resolution_clusters_status_check
        check (status in ('singleton', 'auto_merged')),
    constraint organization_resolution_clusters_member_count_positive
        check (member_count > 0),
    unique (id, resolution_version)
);

create table groundtruth.organization_resolution_members (
    id uuid primary key,
    cluster_id uuid not null references groundtruth.organization_resolution_clusters(id)
        on delete cascade,
    organization_id uuid not null references groundtruth.organizations(id),
    alias text not null,
    normalized_alias text not null,
    legal_name_key text not null,
    confidence numeric(5, 4) not null,
    evidence jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    constraint organization_resolution_members_alias_not_blank check (btrim(alias) <> ''),
    constraint organization_resolution_members_normalized_not_blank
        check (btrim(normalized_alias) <> ''),
    constraint organization_resolution_members_confidence_range check (confidence between 0 and 1),
    unique (cluster_id, organization_id, normalized_alias)
);

create table groundtruth.organization_resolution_candidates (
    id uuid primary key,
    pipeline_run_id uuid references groundtruth.pipeline_runs(id),
    organization_a_id uuid not null references groundtruth.organizations(id),
    organization_b_id uuid not null references groundtruth.organizations(id),
    resolution_version text not null,
    confidence numeric(5, 4) not null,
    decision text not null,
    review_status text not null,
    evidence jsonb not null default '{}'::jsonb,
    reviewed_by text,
    reviewed_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint organization_resolution_candidates_ordered_pair
        check (organization_a_id < organization_b_id),
    constraint organization_resolution_candidates_confidence_range check (confidence between 0 and 1),
    constraint organization_resolution_candidates_decision_check
        check (decision in ('auto_match', 'manual_review', 'no_match')),
    constraint organization_resolution_candidates_review_status_check
        check (review_status in ('not_required', 'pending', 'accepted', 'rejected')),
    constraint organization_resolution_candidates_review_consistency
        check (
            (decision = 'manual_review' and review_status in ('pending', 'accepted', 'rejected'))
            or (decision <> 'manual_review' and review_status = 'not_required')
        ),
    constraint organization_resolution_candidates_reviewed_consistency
        check (
            (review_status in ('accepted', 'rejected') and reviewed_at is not null)
            or (review_status in ('not_required', 'pending') and reviewed_at is null)
        ),
    unique (organization_a_id, organization_b_id, resolution_version)
);

create table groundtruth.procurement_anomaly_baselines (
    id uuid primary key,
    project_id uuid not null references groundtruth.projects(id) on delete cascade,
    pipeline_run_id uuid references groundtruth.pipeline_runs(id),
    feature_version text not null,
    model_version text not null,
    robust_score numeric(8, 6),
    isolation_forest_raw_score numeric(12, 8),
    isolation_forest_score numeric(8, 6),
    baseline_outlier_score numeric(8, 6),
    robust_feature_z jsonb not null default '{}'::jsonb,
    model_features text[] not null default '{}',
    reasons text[] not null default '{}',
    provenance jsonb not null default '{}'::jsonb,
    computed_at timestamptz not null,
    created_at timestamptz not null default now(),
    constraint procurement_anomaly_baselines_robust_range
        check (robust_score is null or robust_score between 0 and 1),
    constraint procurement_anomaly_baselines_isolation_range
        check (isolation_forest_score is null or isolation_forest_score between 0 and 1),
    constraint procurement_anomaly_baselines_combined_range
        check (baseline_outlier_score is null or baseline_outlier_score between 0 and 1),
    unique (project_id, model_version)
);

create index organization_resolution_clusters_version_idx
    on groundtruth.organization_resolution_clusters (resolution_version, status, confidence desc);
create index organization_resolution_members_organization_idx
    on groundtruth.organization_resolution_members (organization_id, cluster_id);
create index organization_resolution_candidates_review_idx
    on groundtruth.organization_resolution_candidates
        (review_status, confidence desc, resolution_version)
    where review_status = 'pending';
create index procurement_anomaly_baselines_ranking_idx
    on groundtruth.procurement_anomaly_baselines (model_version, baseline_outlier_score desc);

create trigger organization_resolution_candidates_set_updated_at
before update on groundtruth.organization_resolution_candidates
for each row execute function groundtruth.set_updated_at();

alter table groundtruth.organization_resolution_clusters enable row level security;
alter table groundtruth.organization_resolution_members enable row level security;
alter table groundtruth.organization_resolution_candidates enable row level security;
alter table groundtruth.procurement_anomaly_baselines enable row level security;

grant select, insert, update, delete on
    groundtruth.organization_resolution_clusters,
    groundtruth.organization_resolution_members,
    groundtruth.organization_resolution_candidates,
    groundtruth.procurement_anomaly_baselines
to service_role;

comment on table groundtruth.organization_resolution_candidates is
    'Explainable candidate-pair decisions; pending rows form the manual-review queue.';
comment on table groundtruth.procurement_anomaly_baselines is
    'Procurement-only statistical baselines. These are not RGS values or fraud probabilities.';

commit;
