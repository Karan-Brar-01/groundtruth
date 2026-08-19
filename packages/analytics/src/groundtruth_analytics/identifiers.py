"""Stable identifiers shared by database-ready pipeline stages."""

from __future__ import annotations

from uuid import NAMESPACE_URL, UUID, uuid5

PROVIDER_KEY = "paraguay-dncp-ocds"


def stable_provider_id(kind: str, external_source_id: str) -> UUID:
    """Return the same deterministic UUID for a provider-scoped entity."""

    return uuid5(NAMESPACE_URL, f"groundtruth:{PROVIDER_KEY}:{kind}:{external_source_id}")


def stable_analysis_id(kind: str, version: str, identity: str) -> UUID:
    """Return a deterministic UUID for a versioned derived artifact."""

    return uuid5(NAMESPACE_URL, f"groundtruth:{kind}:{version}:{identity}")
