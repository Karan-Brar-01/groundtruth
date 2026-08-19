from pathlib import Path


def test_foundation_migration_enables_spatial_extension_and_rls() -> None:
    repository_root = Path(__file__).resolve().parents[3]
    migration = (repository_root / "supabase/migrations/0001_foundation.sql").read_text(
        encoding="utf-8"
    )
    normalized = " ".join(migration.lower().split())

    assert "create extension if not exists postgis" in normalized
    assert "create table if not exists public.data_sources" in normalized
    assert "create table if not exists public.pipeline_runs" in normalized
    assert "alter table public.data_sources enable row level security" in normalized
    assert "alter table public.pipeline_runs enable row level security" in normalized
