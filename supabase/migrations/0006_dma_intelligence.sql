begin;

alter table groundtruth.temporal_features
    add column normalization_version text,
    add column activity_magnitude numeric,
    add column activity_duration_days integer,
    add column change_point_count integer,
    add column signature jsonb not null default '{}'::jsonb,
    add constraint temporal_features_activity_magnitude_nonnegative
        check (activity_magnitude is null or activity_magnitude >= 0),
    add constraint temporal_features_activity_duration_nonnegative
        check (activity_duration_days is null or activity_duration_days >= 0),
    add constraint temporal_features_change_count_nonnegative
        check (change_point_count is null or change_point_count >= 0);

create table groundtruth.physical_signature_cluster_interpretations (
    id uuid primary key,
    cluster_id text not null,
    clustering_version text not null,
    interpretation_version text not null,
    member_count integer not null,
    summary text not null,
    evidence jsonb not null default '{}'::jsonb,
    computed_at timestamptz not null,
    created_at timestamptz not null default now(),
    constraint physical_signature_cluster_interpretations_member_count_positive
        check (member_count > 0),
    constraint physical_signature_cluster_interpretations_summary_not_blank
        check (btrim(summary) <> ''),
    unique (cluster_id, clustering_version, interpretation_version)
);

create index physical_signature_cluster_interpretations_version_idx
    on groundtruth.physical_signature_cluster_interpretations
        (clustering_version, interpretation_version, cluster_id);

alter table groundtruth.physical_signature_cluster_interpretations enable row level security;

grant select, insert, update, delete on
    groundtruth.physical_signature_cluster_interpretations
to service_role;

comment on column groundtruth.temporal_features.cluster_description is
    'Deprecated for generated output. Cluster interpretations are stored separately after clustering.';
comment on table groundtruth.physical_signature_cluster_interpretations is
    'Post-clustering comparative interpretations; cluster assignments are not pre-labeled.';

commit;
