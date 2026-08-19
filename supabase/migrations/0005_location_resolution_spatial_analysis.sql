begin;

alter table groundtruth.project_geometries
    add column textual_location text;

alter table groundtruth.location_corrections
    add column source_geometry_id uuid references groundtruth.project_geometries(id),
    add column proposed_geometry_source text not null default 'manual_correction',
    add column proposed_geometry_method text not null default 'manual_review',
    add column proposed_confidence text not null default 'MEDIUM',
    add column original_location_text text,
    add column review_notes text,
    add constraint location_corrections_confidence_check
        check (proposed_confidence in ('HIGH', 'MEDIUM', 'LOW'));

alter table groundtruth.spatial_overlap_edges
    add column geometry_a_id uuid references groundtruth.project_geometries(id),
    add column geometry_b_id uuid references groundtruth.project_geometries(id),
    add column relation_types text[],
    add column minimum_distance_m numeric,
    add column shared_corridor_length_m numeric,
    add column input_confidence text not null default 'LOW',
    add column review_status text not null default 'unreviewed',
    add column reviewed_by text,
    add column reviewed_at timestamptz,
    add constraint spatial_overlap_edges_distance_nonnegative
        check (minimum_distance_m is null or minimum_distance_m >= 0),
    add constraint spatial_overlap_edges_corridor_length_nonnegative
        check (shared_corridor_length_m is null or shared_corridor_length_m >= 0),
    add constraint spatial_overlap_edges_input_confidence_check
        check (input_confidence in ('HIGH', 'MEDIUM', 'LOW')),
    add constraint spatial_overlap_edges_review_status_check
        check (review_status in ('unreviewed', 'confirmed', 'dismissed')),
    add constraint spatial_overlap_edges_review_consistency
        check (
            (review_status = 'unreviewed' and reviewed_at is null)
            or (review_status in ('confirmed', 'dismissed') and reviewed_at is not null)
        );

update groundtruth.spatial_overlap_edges
set relation_types = array['legacy_unclassified']::text[]
where relation_types is null;

alter table groundtruth.spatial_overlap_edges
    alter column relation_types set default '{}',
    alter column relation_types set not null,
    add constraint spatial_overlap_edges_relation_types_not_empty
        check (cardinality(relation_types) > 0),
    add constraint spatial_overlap_edges_relation_types_check
        check (relation_types <@ array[
            'high_overlap',
            'near_duplicate_footprint',
            'repeated_corridor',
            'nearby_project',
            'legacy_unclassified'
        ]::text[]);

create index location_corrections_pending_idx
    on groundtruth.location_corrections (created_at, project_id)
    where status = 'pending';
create index spatial_overlap_edges_relation_types_gin
    on groundtruth.spatial_overlap_edges using gin (relation_types);
create index spatial_overlap_edges_distance_idx
    on groundtruth.spatial_overlap_edges (minimum_distance_m, feature_version);
create index project_geometries_primary_geography_gix
    on groundtruth.project_geometries using gist ((geometry::geography))
    where is_primary and confidence in ('HIGH', 'MEDIUM')
        and validation_status <> 'rejected';

create view groundtruth.location_correction_queue
with (security_invoker = true)
as
select
    correction.id,
    correction.project_id,
    project.external_source_id as project_external_source_id,
    project.name as project_name,
    correction.source_geometry_id,
    correction.proposed_geometry_source,
    correction.proposed_geometry_method,
    correction.proposed_confidence,
    correction.original_location_text,
    correction.reason,
    correction.status,
    correction.review_notes,
    st_asgeojson(correction.proposed_location::geometry)::jsonb as proposed_location_geojson,
    st_asgeojson(correction.proposed_geometry)::jsonb as proposed_geometry_geojson,
    correction.provenance,
    correction.created_at
from groundtruth.location_corrections correction
join groundtruth.projects project on project.id = correction.project_id
where correction.status = 'pending';

create or replace function groundtruth.spatial_candidate_pairs(
    distance_meters double precision default 2000
)
returns table (
    geometry_a_id uuid,
    geometry_b_id uuid,
    project_a_id uuid,
    project_b_id uuid,
    minimum_distance_m double precision
)
language sql
stable
security invoker
set search_path = groundtruth, public
as $$
    select
        geometry_a.id,
        geometry_b.id,
        geometry_a.project_id,
        geometry_b.project_id,
        st_distance(geometry_a.geometry::geography, geometry_b.geometry::geography)
    from groundtruth.project_geometries geometry_a
    join groundtruth.project_geometries geometry_b
        on geometry_a.project_id < geometry_b.project_id
        and st_dwithin(
            geometry_a.geometry::geography,
            geometry_b.geometry::geography,
            distance_meters
        )
    where geometry_a.is_primary
      and geometry_b.is_primary
      and geometry_a.confidence in ('HIGH', 'MEDIUM')
      and geometry_b.confidence in ('HIGH', 'MEDIUM')
      and geometry_a.validation_status <> 'rejected'
      and geometry_b.validation_status <> 'rejected';
$$;

create or replace function groundtruth.review_location_correction(
    correction_id uuid,
    decision text,
    reviewer text,
    notes text default null
)
returns void
language plpgsql
security invoker
set search_path = groundtruth, public
as $$
declare
    correction groundtruth.location_corrections%rowtype;
begin
    if decision not in ('accepted', 'rejected') then
        raise exception 'Location correction decision must be accepted or rejected';
    end if;
    if reviewer is null or btrim(reviewer) = '' then
        raise exception 'Location correction reviewer is required';
    end if;

    select * into correction
    from groundtruth.location_corrections
    where id = correction_id
    for update;

    if not found then
        raise exception 'Location correction % does not exist', correction_id;
    end if;
    if correction.status <> 'pending' then
        raise exception 'Location correction % has already been reviewed', correction_id;
    end if;

    if decision = 'accepted' then
        if correction.proposed_location is not null then
            update groundtruth.project_locations
            set is_primary = false
            where project_id = correction.project_id and is_primary;

            insert into groundtruth.project_locations (
                project_id,
                external_source_id,
                location,
                textual_location,
                location_method,
                confidence,
                validation_status,
                is_primary,
                provenance
            ) values (
                correction.project_id,
                'manual-correction:' || correction.id::text,
                correction.proposed_location,
                correction.original_location_text,
                correction.proposed_geometry_method,
                correction.proposed_confidence,
                'manually_corrected',
                true,
                correction.provenance || jsonb_build_object(
                    'correction_id', correction.id,
                    'reviewed_by', reviewer
                )
            );
        end if;

        if correction.proposed_geometry is not null or correction.proposed_location is not null then
            update groundtruth.project_geometries
            set is_primary = false
            where project_id = correction.project_id and is_primary;

            insert into groundtruth.project_geometries (
                project_id,
                external_source_id,
                geometry,
                geometry_source,
                geometry_method,
                confidence,
                textual_location,
                validation_status,
                is_primary,
                provenance
            ) values (
                correction.project_id,
                'manual-correction:' || correction.id::text,
                coalesce(correction.proposed_geometry, correction.proposed_location::geometry),
                correction.proposed_geometry_source,
                correction.proposed_geometry_method,
                correction.proposed_confidence,
                correction.original_location_text,
                'manually_corrected',
                true,
                correction.provenance || jsonb_build_object(
                    'correction_id', correction.id,
                    'reviewed_by', reviewer
                )
            );
        end if;
    end if;

    update groundtruth.location_corrections
    set
        status = decision,
        reviewed_by = reviewer,
        reviewed_at = now(),
        review_notes = notes
    where id = correction_id;
end;
$$;

grant select on groundtruth.location_correction_queue to service_role;
grant execute on function groundtruth.review_location_correction(uuid, text, text, text)
to service_role;
grant execute on function groundtruth.spatial_candidate_pairs(double precision)
to service_role;
revoke all on groundtruth.location_correction_queue from anon, authenticated;
revoke all on function groundtruth.review_location_correction(uuid, text, text, text)
from public, anon, authenticated;
revoke all on function groundtruth.spatial_candidate_pairs(double precision)
from public, anon, authenticated;

comment on view groundtruth.location_correction_queue is
    'Admin-development queue for explicit project geometry corrections; never exposed publicly.';
comment on function groundtruth.review_location_correction(uuid, text, text, text) is
    'Applies or rejects a pending correction with reviewer attribution and immutable provenance.';
comment on function groundtruth.spatial_candidate_pairs(double precision) is
    'Indexed PostGIS candidate generation for primary HIGH/MEDIUM project geometries.';

commit;
