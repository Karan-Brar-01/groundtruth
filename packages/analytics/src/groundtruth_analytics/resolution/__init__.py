"""Conservative organization/entity resolution."""

from groundtruth_analytics.resolution.models import ResolutionConfig, ResolutionResult
from groundtruth_analytics.resolution.pipeline import resolve_organizations

__all__ = ["ResolutionConfig", "ResolutionResult", "resolve_organizations"]
