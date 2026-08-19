from groundtruth_analytics.providers import DemoProcurementProvider


def test_demo_provider_is_deterministic_and_covers_required_patterns() -> None:
    provider = DemoProcurementProvider()
    first = provider.normalized_projects()
    second = provider.normalized_projects()

    assert first == second
    assert len(first) == 7
    assert {project.pattern for project in first} == {
        "low-risk",
        "procurement-anomaly",
        "network-anomaly",
        "temporal-anomaly",
        "satellite-mismatch",
        "geographic-overlap",
        "multi-view-high-rgs",
    }
    assert max(first, key=lambda project: project.rgs).id == "demo-py-007"
    assert provider.provenance()["classification"] == "synthetic"


def test_demo_provider_rejects_malformed_record() -> None:
    valid, errors = DemoProcurementProvider().validate({"id": "broken", "rgs": 120})

    assert valid is False
    assert "invalid:rgs" in errors
    assert "missing:coordinates" in errors
