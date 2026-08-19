begin;

create table groundtruth.organization_project_edges (
    id uuid primary key,
    organization_id uuid not null references groundtruth.organizations(id) on delete cascade,
    project_id uuid not null references groundtruth.projects(id) on delete cascade,
    pipeline_run_id uuid references groundtruth.pipeline_runs(id),
    feature_version text not null,
    relationship text not null,
    occurrence_count integer not null,
    evidence jsonb not null default '{}'::jsonb,
    computed_at timestamptz not null,
    created_at timestamptz not null default now(),
    constraint organization_project_edges_relationship_check
        check (relationship in ('BID_ON', 'AWARDED', 'ISSUED')),
    constraint organization_project_edges_occurrence_positive check (occurrence_count > 0),
    unique (organization_id, project_id, relationship, feature_version)
);

create table groundtruth.organization_cobid_edges (
    id uuid primary key,
    organization_a_id uuid not null references groundtruth.organizations(id) on delete cascade,
    organization_b_id uuid not null references groundtruth.organizations(id) on delete cascade,
    cluster_a_id uuid not null references groundtruth.organization_resolution_clusters(id),
    cluster_b_id uuid not null references groundtruth.organization_resolution_clusters(id),
    pipeline_run_id uuid references groundtruth.pipeline_runs(id),
    feature_version text not null,
    tender_count integer not null,
    repeated_count integer not null,
    project_ids uuid[] not null default '{}',
    evidence jsonb not null default '{}'::jsonb,
    computed_at timestamptz not null,
    created_at timestamptz not null default now(),
    constraint organization_cobid_edges_distinct_organizations
        check (organization_a_id <> organization_b_id),
    constraint organization_cobid_edges_distinct_clusters check (cluster_a_id <> cluster_b_id),
    constraint organization_cobid_edges_tender_count_positive check (tender_count > 0),
    constraint organization_cobid_edges_repeated_count_consistent
        check (repeated_count = greatest(tender_count - 1, 0)),
    unique (cluster_a_id, cluster_b_id, feature_version)
);

create table groundtruth.recurring_bidder_groups (
    id uuid primary key,
    pipeline_run_id uuid references groundtruth.pipeline_runs(id),
    feature_version text not null,
    member_count integer not null,
    tender_count integer not null,
    repeated_edge_count integer not null,
    project_ids uuid[] not null default '{}',
    evidence jsonb not null default '{}'::jsonb,
    computed_at timestamptz not null,
    created_at timestamptz not null default now(),
    constraint recurring_bidder_groups_member_count check (member_count >= 2),
    constraint recurring_bidder_groups_tender_count check (tender_count >= 2),
    constraint recurring_bidder_groups_edge_count check (repeated_edge_count >= 1),
    unique (id, feature_version)
);

create table groundtruth.recurring_bidder_group_members (
    id uuid primary key,
    group_id uuid not null references groundtruth.recurring_bidder_groups(id) on delete cascade,
    organization_id uuid not null references groundtruth.organizations(id) on delete cascade,
    organization_cluster_id uuid not null
        references groundtruth.organization_resolution_clusters(id),
    weighted_degree_within_group numeric(20, 6) not null,
    evidence jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    constraint recurring_bidder_group_members_degree_positive
        check (weighted_degree_within_group > 0),
    unique (group_id, organization_cluster_id)
);

create index organization_project_edges_project_idx
    on groundtruth.organization_project_edges
        (project_id, feature_version, relationship);
create index organization_project_edges_organization_idx
    on groundtruth.organization_project_edges
        (organization_id, feature_version, relationship);
create index organization_cobid_edges_weight_idx
    on groundtruth.organization_cobid_edges
        (feature_version, tender_count desc, repeated_count desc);
create index organization_cobid_edges_organization_a_idx
    on groundtruth.organization_cobid_edges (organization_a_id, feature_version);
create index organization_cobid_edges_organization_b_idx
    on groundtruth.organization_cobid_edges (organization_b_id, feature_version);
create index recurring_bidder_groups_version_idx
    on groundtruth.recurring_bidder_groups
        (feature_version, tender_count desc, member_count desc);
create index recurring_bidder_group_members_organization_idx
    on groundtruth.recurring_bidder_group_members (organization_id, group_id);

alter table groundtruth.organization_project_edges enable row level security;
alter table groundtruth.organization_cobid_edges enable row level security;
alter table groundtruth.recurring_bidder_groups enable row level security;
alter table groundtruth.recurring_bidder_group_members enable row level security;

grant select, insert, update, delete on
    groundtruth.organization_project_edges,
    groundtruth.organization_cobid_edges,
    groundtruth.recurring_bidder_groups,
    groundtruth.recurring_bidder_group_members
to service_role;

comment on table groundtruth.organization_cobid_edges is
    'Tender-local co-appearance counts with source project evidence; not an allegation of coordination.';
comment on table groundtruth.recurring_bidder_groups is
    'Groups connected by repeated same-tender appearances for descriptive human review.';

commit;
