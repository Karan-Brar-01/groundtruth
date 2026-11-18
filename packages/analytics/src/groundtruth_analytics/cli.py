"""Development and public-procurement ingestion commands."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from groundtruth_analytics.analysis.artifacts import write_analysis_artifacts
from groundtruth_analytics.analysis.demo import demo_analysis_records
from groundtruth_analytics.analysis.procurement import analyze_procurement
from groundtruth_analytics.dma.artifacts import write_dma_artifacts
from groundtruth_analytics.dma.evaluation import (
    evaluate_demo_intelligence,
    write_evaluation_artifacts,
)
from groundtruth_analytics.network.artifacts import write_network_artifacts
from groundtruth_analytics.network.mining import analyze_network
from groundtruth_analytics.procurement.input import LoadedInput, ProcurementInputAdapter
from groundtruth_analytics.procurement.models import normalized_to_dict
from groundtruth_analytics.procurement.paraguay import ParaguayOCDSProvider
from groundtruth_analytics.procurement.pipeline import run_ingestion
from groundtruth_analytics.procurement.provider import ProcurementProvider
from groundtruth_analytics.procurement.punjab import PunjabEprocProvider
from groundtruth_analytics.procurement.serialization import load_normalized_bundle
from groundtruth_analytics.procurement.storage import (
    FilesystemRawRecordStore,
    PostgreSQLProcurementStore,
)
from groundtruth_analytics.providers import DemoProcurementProvider
from groundtruth_analytics.satellite.artifacts import write_satellite_artifacts
from groundtruth_analytics.satellite.earth_engine import (
    EarthEngineBackend,
    EarthEngineConfigurationError,
    EarthEngineDependencyError,
    EarthEngineSettings,
)
from groundtruth_analytics.satellite.models import SatelliteConfig, SatelliteRequest
from groundtruth_analytics.satellite.pipeline import analyze_satellite
from groundtruth_analytics.satellite.provider import DemoSatelliteBackend, SatelliteBackend
from groundtruth_analytics.spatial.artifacts import write_spatial_artifacts
from groundtruth_analytics.spatial.mining import analyze_spatial_relations
from groundtruth_analytics.spatial.provider import DemoLocationProvider, GeoJSONLocationProvider
from groundtruth_analytics.spatial.resolution import resolve_locations


def _demo_summary() -> int:
    projects = DemoProcurementProvider().normalized_projects()
    highest = max(projects, key=lambda project: project.rgs)
    print("GROUNDTRUTH deterministic demo fixture")
    print(f"projects={len(projects)} synthetic=true")
    print(f"highest_rgs={highest.rgs} project={highest.id}")
    return 0


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2, default=str) + "\n",
        encoding="utf-8",
    )
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def _looks_like_punjab(source: LoadedInput) -> bool:
    for doc in source.documents:
        if any(k in doc for k in ("tenders", "portal", "state")) or "punjab" in str(doc).lower():
            return True
        tenders = doc.get("tenders")
        if isinstance(tenders, list) and tenders:
            return True
    return False


def _procurement(args: argparse.Namespace) -> int:
    try:
        source = ProcurementInputAdapter(
            str(args.input),
            access_token_env=str(args.access_token_env),
            timeout_seconds=float(args.timeout),
        ).load()
        provider_name = getattr(args, "provider", "auto")
        provider: ProcurementProvider
        if provider_name == "punjab-eproc" or (
            provider_name == "auto" and _looks_like_punjab(source)
        ):
            provider = PunjabEprocProvider()
        else:
            provider = ParaguayOCDSProvider()
        result = run_ingestion(provider, source)
    except (OSError, ValueError) as error:
        print(json.dumps({"valid": False, "input_error": str(error)}), file=sys.stderr)
        return 2

    report = result.quality.to_dict()
    if args.action == "validate":
        report["issues"] = [
            asdict(issue) for outcome in result.outcomes for issue in outcome.issues
        ]
    if args.report is not None:
        _write_json(Path(args.report), report)

    if args.action in {"normalize", "load"}:
        raw_result = FilesystemRawRecordStore(Path(args.raw_dir)).write_all(
            tuple(outcome.raw for outcome in result.outcomes)
        )
        normalized_payload = {
            "provider": provider.provider_key,
            "schema_version": "1.0.0",
            "records": [normalized_to_dict(record) for record in result.normalized_records],
        }
        _write_json(Path(args.output), normalized_payload)
        report["raw_storage"] = {
            "created": raw_result.created,
            "existing": raw_result.existing,
            "directory": str(Path(args.raw_dir)),
        }
        report["normalized_output"] = str(Path(args.output))

    if args.action == "load":
        try:
            load_result = PostgreSQLProcurementStore.from_environment(
                str(args.database_url_env)
            ).load(result)
        except (RuntimeError, ValueError) as error:
            print(json.dumps({"load_error": str(error)}), file=sys.stderr)
            return 2
        report["database_load"] = {
            "pipeline_run_id": load_result.pipeline_run_id,
            "normalized_records": load_result.normalized_records,
            "raw_records": load_result.raw_records,
            "skipped_relationships": load_result.skipped_relationships,
        }

    print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2, default=str))
    if args.action == "validate" and not result.quality.valid:
        return 1
    return 0


def _analyze_procurement(args: argparse.Namespace) -> int:
    if bool(args.demo) and args.input is not None:
        print(
            json.dumps({"analysis_input_error": "Use either INPUT or --demo, not both"}),
            file=sys.stderr,
        )
        return 2
    if bool(args.demo):
        records = demo_analysis_records()
        synthetic = True
    elif args.input is not None:
        try:
            records = load_normalized_bundle(Path(args.input))
        except (OSError, ValueError, json.JSONDecodeError) as error:
            print(json.dumps({"analysis_input_error": str(error)}), file=sys.stderr)
            return 2
        synthetic = False
    else:
        print(json.dumps({"analysis_input_error": "Provide INPUT or --demo"}), file=sys.stderr)
        return 2

    try:
        computed_at = (
            datetime.fromisoformat(str(args.computed_at).replace("Z", "+00:00"))
            if args.computed_at
            else datetime.now(UTC)
        )
    except ValueError:
        print(
            json.dumps({"analysis_input_error": "--computed-at must be ISO 8601"}), file=sys.stderr
        )
        return 2
    if computed_at.tzinfo is None:
        computed_at = computed_at.replace(tzinfo=UTC)

    result = analyze_procurement(records)
    paths = write_analysis_artifacts(
        result,
        Path(args.output_dir),
        computed_at,
        synthetic=synthetic,
    )
    ranked = sorted(
        result.baseline_scores,
        key=lambda score: (-(score.baseline_outlier_score or -1), score.external_source_id),
    )
    print(
        json.dumps(
            {
                "records": len(records),
                "resolution_version": result.resolution.version,
                "candidate_pairs": result.resolution.candidate_pair_count,
                "possible_pairs": result.resolution.possible_pair_count,
                "auto_merged_clusters": sum(
                    cluster.status == "auto_merged" for cluster in result.resolution.clusters
                ),
                "manual_review_cases": len(result.resolution.manual_review_queue),
                "feature_version": result.config.feature_version,
                "model_version": result.config.model_version,
                "highest_baseline_outlier": (ranked[0].external_source_id if ranked else None),
                "rgs_calculated": False,
                "artifacts": [str(path) for path in paths],
            },
            ensure_ascii=False,
            sort_keys=True,
            indent=2,
        )
    )
    return 0


def _analyze_network(args: argparse.Namespace) -> int:
    if bool(args.demo) and args.input is not None:
        print(
            json.dumps({"network_input_error": "Use either INPUT or --demo, not both"}),
            file=sys.stderr,
        )
        return 2
    if bool(args.demo):
        records = demo_analysis_records()
        synthetic = True
    elif args.input is not None:
        try:
            records = load_normalized_bundle(Path(args.input))
        except (OSError, ValueError, json.JSONDecodeError) as error:
            print(json.dumps({"network_input_error": str(error)}), file=sys.stderr)
            return 2
        synthetic = False
    else:
        print(json.dumps({"network_input_error": "Provide INPUT or --demo"}), file=sys.stderr)
        return 2

    try:
        computed_at = (
            datetime.fromisoformat(str(args.computed_at).replace("Z", "+00:00"))
            if args.computed_at
            else datetime.now(UTC)
        )
    except ValueError:
        print(
            json.dumps({"network_input_error": "--computed-at must be ISO 8601"}),
            file=sys.stderr,
        )
        return 2
    if computed_at.tzinfo is None:
        computed_at = computed_at.replace(tzinfo=UTC)

    result = analyze_network(records)
    paths = write_network_artifacts(
        result,
        Path(args.output_dir),
        computed_at,
        synthetic=synthetic,
    )
    print(
        json.dumps(
            {
                "records": len(records),
                "feature_version": result.config.feature_version,
                "resolution_version": result.resolution_version,
                "organization_project_edges": len(result.organization_project_edges),
                "cobid_edges": len(result.cobid_edges),
                "repeated_cobid_edges": sum(
                    edge.repeated_count > 0 for edge in result.cobid_edges
                ),
                "recurring_bidder_groups": len(result.recurring_groups),
                "tender_local_pairs": result.tender_local_pair_count,
                "betweenness_computed": False,
                "rgs_calculated": False,
                "artifacts": [str(path) for path in paths],
            },
            ensure_ascii=False,
            sort_keys=True,
            indent=2,
        )
    )
    return 0


def _analyze_spatial(args: argparse.Namespace) -> int:
    if bool(args.demo) and args.input is not None:
        print(
            json.dumps({"spatial_input_error": "Use either INPUT or --demo, not both"}),
            file=sys.stderr,
        )
        return 2
    try:
        if bool(args.demo):
            observations = DemoLocationProvider().observations()
            synthetic = True
        elif args.input is not None:
            observations = GeoJSONLocationProvider(Path(args.input)).observations()
            synthetic = False
        else:
            print(
                json.dumps({"spatial_input_error": "Provide INPUT or --demo"}),
                file=sys.stderr,
            )
            return 2
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(json.dumps({"spatial_input_error": str(error)}), file=sys.stderr)
        return 2

    try:
        computed_at = (
            datetime.fromisoformat(str(args.computed_at).replace("Z", "+00:00"))
            if args.computed_at
            else datetime.now(UTC)
        )
    except ValueError:
        print(
            json.dumps({"spatial_input_error": "--computed-at must be ISO 8601"}),
            file=sys.stderr,
        )
        return 2
    if computed_at.tzinfo is None:
        computed_at = computed_at.replace(tzinfo=UTC)

    resolution = resolve_locations(observations)
    result = analyze_spatial_relations(resolution)
    paths = write_spatial_artifacts(
        result,
        Path(args.output_dir),
        computed_at,
        synthetic=synthetic,
    )
    print(
        json.dumps(
            {
                "observations": len(observations),
                "resolved_geometries": len(resolution.locations),
                "unresolved_locations": len(resolution.unresolved),
                "eligible_geometries": result.eligible_geometry_count,
                "candidate_pairs": result.candidate_pair_count,
                "spatial_relations": len(result.relations),
                "feature_version": result.config.feature_version,
                "location_resolution_version": resolution.resolution_version,
                "text_geocoding_performed": False,
                "rgs_calculated": False,
                "artifacts": [str(path) for path in paths],
            },
            ensure_ascii=False,
            sort_keys=True,
            indent=2,
        )
    )
    return 0


def _analyze_satellite(args: argparse.Namespace) -> int:
    if bool(args.demo) and args.input is not None:
        print(
            json.dumps({"satellite_input_error": "Use either INPUT or --demo, not both"}),
            file=sys.stderr,
        )
        return 2
    try:
        backend: SatelliteBackend
        if bool(args.demo):
            observations = DemoLocationProvider().observations()
            backend = DemoSatelliteBackend()
            synthetic = True
        elif args.input is not None:
            observations = GeoJSONLocationProvider(Path(args.input)).observations()
            settings = EarthEngineSettings.from_environment()
            if not settings.configured:
                raise EarthEngineConfigurationError(
                    "EARTH_ENGINE_PROJECT is required outside --demo mode"
                )
            synthetic = False
        else:
            print(
                json.dumps({"satellite_input_error": "Provide INPUT or --demo"}),
                file=sys.stderr,
            )
            return 2

        start_date = datetime.fromisoformat(str(args.start_date)).date()
        end_date = datetime.fromisoformat(str(args.end_date)).date()
        computed_at = (
            datetime.fromisoformat(str(args.computed_at).replace("Z", "+00:00"))
            if args.computed_at
            else datetime.now(UTC)
        )
        if computed_at.tzinfo is None:
            computed_at = computed_at.replace(tzinfo=UTC)
        config = SatelliteConfig(
            cadence=args.cadence,
            max_projects=int(args.max_projects),
            thumbnail_enabled=bool(args.thumbnails),
        )
        if not bool(args.demo):
            backend = EarthEngineBackend(settings, config)
        resolution = resolve_locations(observations)
        selected_ids = set(args.project or ())
        if bool(args.demo) and not selected_ids:
            selected_ids = {"demo-py-001", "demo-py-003"}
        eligible = tuple(
            location
            for location in resolution.locations
            if location.automatic_analysis_eligible
            and (not selected_ids or location.project_external_source_id in selected_ids)
        )[: config.max_projects]
        if not eligible:
            raise ValueError("No eligible HIGH/MEDIUM project geometries matched")
        requests = tuple(
            SatelliteRequest(
                location=location,
                start_date=start_date,
                end_date=end_date,
                cadence=args.cadence,
            )
            for location in eligible
        )
        result = analyze_satellite(requests, backend, config, synthetic=synthetic)
        paths = write_satellite_artifacts(result, Path(args.output_dir), computed_at)
    except (
        OSError,
        ValueError,
        json.JSONDecodeError,
        EarthEngineConfigurationError,
        EarthEngineDependencyError,
    ) as error:
        print(json.dumps({"satellite_input_error": str(error)}), file=sys.stderr)
        return 2

    payload: dict[str, object] = {
        "provider_key": result.provider_key,
        "projects": len(eligible),
        "observations": len(result.observations),
        "physical_changes": len(result.physical_changes),
        "skipped": len(result.skipped),
        "pipeline_version": result.config.pipeline_version,
        "raw_imagery_stored": False,
        "rgs_calculated": False,
        "artifacts": [str(path) for path in paths],
    }
    if args.thumbnails:
        payload["ephemeral_thumbnail_urls"] = [item.url for item in result.thumbnails]
    print(json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2))
    return 0


def _analyze_dma(args: argparse.Namespace) -> int:
    if not bool(args.demo):
        print(
            json.dumps(
                {
                    "dma_input_error": (
                        "This command currently requires --demo; production inputs must be "
                        "assembled from version-matched evidence stages"
                    )
                }
            ),
            file=sys.stderr,
        )
        return 2
    try:
        computed_at = (
            datetime.fromisoformat(str(args.computed_at).replace("Z", "+00:00"))
            if args.computed_at
            else datetime.now(UTC)
        )
        if computed_at.tzinfo is None:
            computed_at = computed_at.replace(tzinfo=UTC)
        run, report = evaluate_demo_intelligence(top_k=int(args.top_k))
        output_dir = Path(args.output_dir)
        paths = write_dma_artifacts(
            run.temporal,
            run.scoring,
            output_dir,
            computed_at,
            synthetic=True,
        )
        evaluation_paths = write_evaluation_artifacts(report, output_dir, computed_at)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(json.dumps({"dma_input_error": str(error)}), file=sys.stderr)
        return 2

    ranked = sorted(
        (item for item in run.scoring.scores if item.score is not None),
        key=lambda item: (-float(item.score or 0), item.project_external_source_id),
    )
    injection = report["synthetic_anomaly_injection_recovery"]
    print(
        json.dumps(
            {
                "projects": len(run.scoring.scores),
                "temporal_feature_version": run.temporal.config.feature_version,
                "clustering_version": run.temporal.config.clustering_version,
                "scoring_version": run.scoring.config.scoring_version,
                "highest_priority_review": (
                    ranked[0].project_external_source_id if ranked else None
                ),
                "synthetic_injection_recovery": injection,
                "not_fraud_probability": True,
                "artifacts": [
                    *(str(path) for path in paths),
                    *(str(path) for path in evaluation_paths),
                ],
            },
            ensure_ascii=False,
            sort_keys=True,
            indent=2,
        )
    )
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="GROUNDTRUTH analytics developer commands")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("demo-summary", help="Summarize deterministic web demo data")

    procurement = commands.add_parser(
        "procurement", help="Validate, report, normalize, or load procurement records"
    )
    procurement.add_argument("action", choices=["validate", "quality", "normalize", "load"])
    procurement.add_argument("input", help="Path, URL, or '-' for standard input")
    procurement.add_argument(
        "--provider",
        choices=["auto", "punjab-eproc", "paraguay-ocds"],
        default="auto",
        help="Procurement provider (default: auto)",
    )
    procurement.add_argument(
        "--output",
        default=".groundtruth/normalized/procurement.json",
        help="Normalized JSON destination for normalize/load",
    )
    procurement.add_argument(
        "--raw-dir",
        default=".groundtruth/raw",
        help="Content-addressed raw-record directory for normalize/load",
    )
    procurement.add_argument("--report", help="Optional quality-report JSON destination")
    procurement.add_argument(
        "--access-token-env",
        default="PY_PROCUREMENT_ACCESS_TOKEN",
        help="Environment variable containing an optional HTTP bearer token",
    )
    procurement.add_argument(
        "--database-url-env",
        default="DATABASE_URL",
        help="Environment variable containing the server-side PostgreSQL connection string",
    )
    procurement.add_argument("--timeout", type=float, default=60.0, help="HTTP timeout in seconds")

    analysis = commands.add_parser(
        "analyze-procurement",
        help="Resolve organizations and compute procurement-only baseline evidence",
    )
    analysis.add_argument("input", nargs="?", help="Normalized procurement JSON bundle")
    analysis.add_argument(
        "--demo",
        action="store_true",
        help="Use the deterministic synthetic analytics fixture",
    )
    analysis.add_argument(
        "--output-dir",
        default="artifacts/demo/procurement-baseline-v1",
        help="Versioned analysis artifact directory",
    )
    analysis.add_argument(
        "--computed-at",
        help="Optional deterministic ISO 8601 timestamp for artifact generation",
    )

    network = commands.add_parser(
        "analyze-network",
        help="Compute sparse procurement-network features and evidence",
    )
    network.add_argument("input", nargs="?", help="Normalized procurement JSON bundle")
    network.add_argument(
        "--demo",
        action="store_true",
        help="Use the deterministic synthetic analytics fixture",
    )
    network.add_argument(
        "--output-dir",
        default="artifacts/demo/network-features-v1",
        help="Versioned network artifact directory",
    )
    network.add_argument(
        "--computed-at",
        help="Optional deterministic ISO 8601 timestamp for artifact generation",
    )

    spatial = commands.add_parser(
        "analyze-spatial",
        help="Resolve explicit project geometries and compute spatial relations",
    )
    spatial.add_argument("input", nargs="?", help="Project-geometry GeoJSON FeatureCollection")
    spatial.add_argument(
        "--demo",
        action="store_true",
        help="Use the deterministic synthetic project-geometry fixture",
    )
    spatial.add_argument(
        "--output-dir",
        default="artifacts/demo/spatial-features-v1",
        help="Versioned spatial artifact directory",
    )
    spatial.add_argument(
        "--computed-at",
        help="Optional deterministic ISO 8601 timestamp for artifact generation",
    )

    satellite = commands.add_parser(
        "analyze-satellite",
        help="Extract bounded Sentinel-2 aggregates and physical-change evidence",
    )
    satellite.add_argument(
        "input",
        nargs="?",
        help="Project-geometry GeoJSON for live Earth Engine extraction",
    )
    satellite.add_argument(
        "--demo",
        action="store_true",
        help="Use deterministic geometry and satellite fixtures without credentials",
    )
    satellite.add_argument(
        "--project",
        action="append",
        help="Project external ID to include; repeat up to --max-projects",
    )
    satellite.add_argument("--start-date", default="2024-01-01", help="Inclusive ISO date")
    satellite.add_argument("--end-date", default="2024-05-01", help="Exclusive ISO date")
    satellite.add_argument("--cadence", choices=["monthly", "quarterly"], default="monthly")
    satellite.add_argument("--max-projects", type=int, choices=range(1, 4), default=2)
    satellite.add_argument(
        "--thumbnails",
        action="store_true",
        help="Generate up to two ephemeral URLs; URLs are not written to artifacts",
    )
    satellite.add_argument(
        "--output-dir",
        default="artifacts/demo/satellite-features-v1",
        help="Versioned aggregate artifact directory",
    )
    satellite.add_argument(
        "--computed-at",
        help="Optional deterministic ISO 8601 timestamp for artifact generation",
    )

    dma = commands.add_parser(
        "analyze-dma",
        help="Mine physical signatures, compute transparent RGS, and evaluate the demo",
    )
    dma.add_argument(
        "--demo",
        action="store_true",
        help="Use deterministic synthetic multi-view evidence",
    )
    dma.add_argument("--top-k", type=int, default=5, help="Evaluation review-table size")
    dma.add_argument(
        "--output-dir",
        default="artifacts/demo/dma-intelligence-v1",
        help="Versioned DMA and evaluation artifact directory",
    )
    dma.add_argument(
        "--computed-at",
        help="Optional deterministic ISO 8601 timestamp for artifact generation",
    )
    return parser


def main() -> int:
    args = _parser().parse_args()
    if args.command == "demo-summary":
        return _demo_summary()
    if args.command == "procurement":
        return _procurement(args)
    if args.command == "analyze-procurement":
        return _analyze_procurement(args)
    if args.command == "analyze-network":
        return _analyze_network(args)
    if args.command == "analyze-spatial":
        return _analyze_spatial(args)
    if args.command == "analyze-satellite":
        return _analyze_satellite(args)
    if args.command == "analyze-dma":
        return _analyze_dma(args)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
