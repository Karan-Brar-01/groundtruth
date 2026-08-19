import re
from pathlib import Path

from pglast import parse_sql

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
MIGRATION_PATH = REPOSITORY_ROOT / "supabase/migrations/0002_canonical_domain.sql"
ANALYTICS_MIGRATION_PATH = (
    REPOSITORY_ROOT / "supabase/migrations/0003_entity_resolution_procurement_baselines.sql"
)
NETWORK_MIGRATION_PATH = REPOSITORY_ROOT / "supabase/migrations/0004_network_mining.sql"
SPATIAL_MIGRATION_PATH = (
    REPOSITORY_ROOT / "supabase/migrations/0005_location_resolution_spatial_analysis.sql"
)
DEPLOYMENT_MIGRATION_PATH = (
    REPOSITORY_ROOT / "supabase/migrations/0007_public_portfolio_deployment.sql"
)
SEED_PATH = REPOSITORY_ROOT / "supabase/seed.sql"


def _normalized(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").lower().split())


def test_migrations_and_seed_parse_as_postgresql() -> None:
    sql_paths = sorted((REPOSITORY_ROOT / "supabase/migrations").glob("*.sql")) + [SEED_PATH]

    for path in sql_paths:
        assert parse_sql(path.read_text(encoding="utf-8")), path


def test_canonical_schema_has_expected_normalized_tables_and_rls() -> None:
    migration = _normalized(MIGRATION_PATH)
    tables = {
        "projects",
        "organizations",
        "organization_aliases",
        "contracts",
        "bids",
        "awards",
        "project_locations",
        "project_geometries",
        "location_corrections",
        "procurement_features",
        "graph_features",
        "satellite_observations",
        "physical_change_events",
        "temporal_features",
        "spatial_overlap_edges",
        "anomaly_component_scores",
        "reality_gap_scores",
        "anomaly_explanations",
    }

    assert "create table raw.source_records" in migration
    assert "alter table public.data_sources set schema groundtruth" in migration
    assert "alter table public.pipeline_runs set schema groundtruth" in migration
    for table in tables:
        assert f"create table groundtruth.{table}" in migration
        assert f"alter table groundtruth.{table} enable row level security" in migration


def test_canonical_schema_separates_public_views_and_uses_spatial_indexes() -> None:
    migration = _normalized(MIGRATION_PATH)

    assert "create view public.project_rankings with (security_invoker = true)" in migration
    assert "create view public.project_details with (security_invoker = true)" in migration
    assert (
        "grant select on public.project_rankings, public.project_details to anon, authenticated"
        in migration
    )
    assert "create table public.projects" not in migration
    assert "using gist (location)" in migration
    assert "using gist (geometry)" in migration
    assert "where is_current" in migration
    assert "revoke all on schema raw from anon, authenticated" in migration
    assert "grant select, insert on raw.source_records to service_role" in migration
    assert (
        re.search(
            r"grant\s+[^;]*\b(insert|update|delete|truncate)\b[^;]*\bto\s+anon\b",
            migration,
        )
        is None
    )


def test_seed_is_deterministic_synthetic_and_covers_public_rankings() -> None:
    seed = _normalized(SEED_PATH)

    assert "synthetic, synthetic portfolio data" not in seed
    assert "deterministic, synthetic portfolio data" in seed
    assert "insert into groundtruth.projects" in seed
    assert "insert into groundtruth.project_locations" in seed
    assert "insert into groundtruth.reality_gap_scores" in seed
    assert "insert into groundtruth.anomaly_component_scores" in seed
    assert "insert into groundtruth.anomaly_explanations" in seed
    assert seed.count("'demo-py-00") >= 7
    assert seed.count("'demo-authored-v1'") >= 7
    assert '"synthetic":true' in seed


def test_web_source_never_reads_elevated_database_credentials() -> None:
    web_source = "\n".join(
        path.read_text(encoding="utf-8")
        for path in (REPOSITORY_ROOT / "apps/web").rglob("*")
        if path.suffix in {".ts", ".tsx"} and ".next" not in path.parts
    )

    assert "SUPABASE_SECRET_KEY" not in web_source
    assert "SUPABASE_DB_PASSWORD" not in web_source
    assert "DATABASE_URL" not in web_source
    assert "GOOGLE_APPLICATION_CREDENTIALS" not in web_source


def test_public_portfolio_surface_is_bounded_indexed_and_read_only() -> None:
    migration = _normalized(DEPLOYMENT_MIGRATION_PATH)

    assert "create or replace function public.project_map_points" in migration
    assert "security invoker" in migration
    assert "st_intersects(" in migration
    assert "st_makeenvelope(" in migration
    assert "limit least(greatest(maximum_rows, 1), 1000)" in migration
    assert (
        "create or replace view public.project_details with (security_invoker = true)"
        in migration
    )
    assert "limit 12" in migration
    assert "revoke insert, update, delete, truncate, references, trigger" in migration
    assert (
        re.search(
            r"grant\s+[^;]*\b(insert|update|delete|truncate)\b[^;]*\bto\s+(anon|authenticated)\b",
            migration,
        )
        is None
    )


def test_resolution_and_procurement_baseline_schema_is_internal_and_versioned() -> None:
    migration = _normalized(ANALYTICS_MIGRATION_PATH)

    for table in {
        "organization_resolution_clusters",
        "organization_resolution_members",
        "organization_resolution_candidates",
        "procurement_anomaly_baselines",
    }:
        assert f"create table groundtruth.{table}" in migration
        assert f"alter table groundtruth.{table} enable row level security" in migration
    assert "resolution_version text not null" in migration
    assert "model_version text not null" in migration
    assert "where review_status = 'pending'" in migration
    assert "baseline_outlier_score" in migration
    assert "reality_gap_scores" not in migration
    assert "to anon" not in migration


def test_network_schema_persists_edges_groups_and_evidence_internally() -> None:
    migration = _normalized(NETWORK_MIGRATION_PATH)

    for table in {
        "organization_project_edges",
        "organization_cobid_edges",
        "recurring_bidder_groups",
        "recurring_bidder_group_members",
    }:
        assert f"create table groundtruth.{table}" in migration
        assert f"alter table groundtruth.{table} enable row level security" in migration
    assert "relationship in ('bid_on', 'awarded', 'issued')" in migration
    assert "tender_count integer not null" in migration
    assert "project_ids uuid[]" in migration
    assert "evidence jsonb" in migration
    assert "to anon" not in migration


def test_spatial_schema_extends_provenance_relations_and_manual_review_tools() -> None:
    migration = _normalized(SPATIAL_MIGRATION_PATH)

    assert (
        "alter table groundtruth.project_geometries add column textual_location text"
        in migration
    )
    assert "proposed_geometry_source text not null" in migration
    assert "proposed_geometry_method text not null" in migration
    assert "proposed_confidence text not null" in migration
    assert "original_location_text text" in migration
    assert "add column relation_types text[]" in migration
    assert "alter column relation_types set not null" in migration
    assert "minimum_distance_m numeric" in migration
    assert "shared_corridor_length_m numeric" in migration
    assert "using gin (relation_types)" in migration
    assert "using gist ((geometry::geography))" in migration
    assert "create view groundtruth.location_correction_queue" in migration
    assert "create or replace function groundtruth.spatial_candidate_pairs" in migration
    assert "st_dwithin(" in migration
    assert "create or replace function groundtruth.review_location_correction" in migration
    assert "grant select on groundtruth.location_correction_queue to service_role" in migration
    assert (
        "revoke all on groundtruth.location_correction_queue from anon, authenticated"
        in migration
    )
