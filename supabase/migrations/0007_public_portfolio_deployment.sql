begin;

create extension if not exists pg_trgm;

create index projects_public_publication_idx
    on groundtruth.projects (published_at desc, id)
    where is_public and published_at is not null;
create index projects_public_name_trgm_idx
    on groundtruth.projects using gin (name gin_trgm_ops)
    where is_public and published_at is not null;
create index organizations_public_name_trgm_idx
    on groundtruth.organizations using gin (canonical_name gin_trgm_ops);
create index satellite_observations_public_timeline_idx
    on groundtruth.satellite_observations
        (project_id, observation_start desc, pipeline_version, feature_name);
create index temporal_features_public_latest_idx
    on groundtruth.temporal_features (project_id, computed_at desc);

-- A bounded, indexed map query avoids serializing full detail rows or scanning every geometry.
create or replace function public.project_map_points(
    minimum_longitude double precision default -63.0,
    minimum_latitude double precision default -28.0,
    maximum_longitude double precision default -54.0,
    maximum_latitude double precision default -19.0,
    maximum_rows integer default 500
)
returns table (
    project_id uuid,
    external_source_id text,
    name text,
    reality_gap_score numeric,
    longitude double precision,
    latitude double precision
)
language sql
stable
security invoker
set search_path = public, groundtruth
as $$
    select
        project.id,
        project.external_source_id,
        project.name,
        score.score,
        st_x(st_pointonsurface(geometry.geometry)) as longitude,
        st_y(st_pointonsurface(geometry.geometry)) as latitude
    from groundtruth.projects project
    join groundtruth.reality_gap_scores score
        on score.project_id = project.id and score.is_current
    join groundtruth.project_geometries geometry
        on geometry.project_id = project.id
       and geometry.is_primary
       and geometry.validation_status <> 'rejected'
    where project.is_public
      and project.published_at is not null
      and st_intersects(
          geometry.geometry,
          st_makeenvelope(
              least(minimum_longitude, maximum_longitude),
              least(minimum_latitude, maximum_latitude),
              greatest(minimum_longitude, maximum_longitude),
              greatest(minimum_latitude, maximum_latitude),
              4326
          )
      )
    order by score.score desc, project.id
    limit least(greatest(maximum_rows, 1), 1000);
$$;

revoke all on function public.project_map_points(
    double precision, double precision, double precision, double precision, integer
) from public;
grant execute on function public.project_map_points(
    double precision, double precision, double precision, double precision, integer
) to anon, authenticated;

-- These grants are SELECT-only and remain constrained by published-project RLS policies.
grant select on
    groundtruth.graph_features,
    groundtruth.satellite_observations,
    groundtruth.physical_change_events,
    groundtruth.temporal_features,
    groundtruth.spatial_overlap_edges
to anon, authenticated;

create or replace view public.project_details
with (security_invoker = true)
as
select
    ranking.*,
    coalesce((
        select jsonb_agg(
            jsonb_build_object(
                'contractId', contract.id,
                'externalSourceId', contract.external_source_id,
                'title', contract.title,
                'status', contract.contract_status,
                'value', contract.value_amount,
                'currency', contract.currency,
                'awardAt', contract.award_at,
                'executionStartAt', contract.execution_start_at,
                'plannedCompletionAt', contract.planned_completion_at,
                'actualCompletionAt', contract.actual_completion_at
            ) order by contract.award_at desc nulls last, contract.id
        )
        from groundtruth.contracts contract
        where contract.project_id = ranking.project_id
    ), '[]'::jsonb) as contracts,
    coalesce((
        select jsonb_agg(
            jsonb_build_object(
                'code', explanation.code,
                'component', explanation.component,
                'severity', explanation.severity,
                'message', explanation.message,
                'evidence', explanation.evidence
            ) order by explanation.sort_order, explanation.severity desc, explanation.id
        )
        from groundtruth.anomaly_explanations explanation
        join groundtruth.reality_gap_scores score
            on score.id = explanation.reality_gap_score_id
        where score.project_id = ranking.project_id and score.is_current
    ), '[]'::jsonb) as explanations,
    geometry_info.geometry_geojson,
    temporal_info.temporal_evidence,
    coalesce(satellite_info.satellite_frames, '[]'::jsonb) as satellite_frames,
    coalesce(spatial_info.overlap_evidence, '[]'::jsonb) as overlap_evidence,
    relationship_info.relationship_evidence
from public.project_rankings ranking
left join lateral (
    select st_asgeojson(geometry.geometry)::jsonb as geometry_geojson
    from groundtruth.project_geometries geometry
    where geometry.project_id = ranking.project_id
    order by geometry.is_primary desc, geometry.id
    limit 1
) geometry_info on true
left join lateral (
    select jsonb_build_object(
        'firstMeaningfulChange', temporal.first_meaningful_change_at,
        'majorChange', temporal.major_change_point_at,
        'stabilization', temporal.stabilization_at,
        'activityStartOffsetDays', temporal.activity_start_offset_days,
        'activityMagnitude', temporal.activity_magnitude,
        'activityDurationDays', temporal.activity_duration_days,
        'changeDuringExecution', temporal.change_during_execution,
        'preStartChange', temporal.pre_start_change,
        'featureVersion', temporal.feature_version,
        'normalizationVersion', temporal.normalization_version,
        'changePoints', coalesce(temporal.provenance -> 'change_points', '[]'::jsonb)
    ) as temporal_evidence
    from groundtruth.temporal_features temporal
    where temporal.project_id = ranking.project_id
    order by temporal.computed_at desc, temporal.id
    limit 1
) temporal_info on true
left join lateral (
    select jsonb_agg(frame.frame order by frame.observation_start) as satellite_frames
    from (
        select
            observation.observation_start,
            jsonb_build_object(
                'date', observation.observation_start,
                'endDate', max(observation.observation_end),
                'quality', max(observation.quality_score),
                'cloudFraction', max(observation.cloud_fraction),
                'coverageFraction', max(observation.coverage_fraction),
                'features', jsonb_object_agg(observation.feature_name, observation.feature_value)
            ) as frame
        from groundtruth.satellite_observations observation
        where observation.project_id = ranking.project_id
        group by observation.observation_start, observation.pipeline_version
        order by observation.observation_start desc
        limit 12
    ) frame
) satellite_info on true
left join lateral (
    select jsonb_agg(jsonb_build_object(
        'relatedProjectId', related.id,
        'relatedProjectName', related.name,
        'types', edge.relation_types,
        'overlapRatio', edge.overlap_ratio,
        'minimumDistanceM', edge.minimum_distance_m,
        'sharedCorridorLengthM', edge.shared_corridor_length_m,
        'confidence', edge.input_confidence,
        'reviewStatus', edge.review_status
    ) order by edge.overlap_ratio desc, edge.id) as overlap_evidence
    from groundtruth.spatial_overlap_edges edge
    join groundtruth.projects related on related.id = case
        when edge.project_a_id = ranking.project_id then edge.project_b_id
        else edge.project_a_id
    end
    where (edge.project_a_id = ranking.project_id or edge.project_b_id = ranking.project_id)
      and related.is_public and related.published_at is not null
) spatial_info on true
left join lateral (
    select jsonb_build_object(
        'degree', graph.degree,
        'weightedDegree', graph.weighted_degree,
        'pagerank', graph.pagerank,
        'communityId', graph.community_id,
        'repeatedCobidCount', graph.repeated_cobid_count,
        'agencyConcentration', graph.agency_concentration,
        'featureVersion', graph.feature_version
    ) as relationship_evidence
    from groundtruth.graph_features graph
    where graph.project_id = ranking.project_id
    order by graph.computed_at desc, graph.id
    limit 1
) relationship_info on true;

comment on function public.project_map_points(
    double precision, double precision, double precision, double precision, integer
) is 'Bounded, GiST-assisted public project map query. Returns at most 1000 precomputed score points.';
comment on view public.project_details is
    'Curated public investigation detail with bounded aggregate evidence; RGS is not a finding of wrongdoing.';

revoke insert, update, delete, truncate, references, trigger
on public.project_details from anon, authenticated;
grant select on public.project_details to anon, authenticated;

commit;
