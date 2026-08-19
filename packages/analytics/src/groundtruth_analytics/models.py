"""Internal models shared by provider implementations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

ReviewStatus = Literal["low-review-priority", "review", "high-priority-review"]


@dataclass(frozen=True, slots=True)
class EvidenceComponents:
    """Separate evidence-view fixture scores on a 0–100 scale."""

    procurement: int
    network: int
    temporal: int
    physical: int
    spatial: int


@dataclass(frozen=True, slots=True)
class DemoProject:
    """Normalized synthetic project used in credential-free demo mode."""

    id: str
    name: str
    department: str
    contractor: str
    contract_value_usd: int
    rgs: int
    status: ReviewStatus
    pattern: str
    coordinates: tuple[float, float]
    components: EvidenceComponents
    reason: str
