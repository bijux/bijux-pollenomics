"""Canonical propagation network evaluation and reconciliation."""

from .codec import require_same_event_build
from .errors import EventValidationError
from .evaluation import evaluate_propagation_pair
from .models import (
    COUNTRY_CODES,
    EDGE_SCHEMA_VERSION,
    EVENT_SCHEMA_VERSION,
    GEODESIC_NETWORK_PRODUCER_VERSION,
    GEODESIC_PROPAGATION_CONTRACT_VERSION,
    EVIDENCE_DOMAINS,
    NETWORK_PRODUCER_VERSION,
    PROPAGATION_CONTRACT_VERSION,
    TEMPORAL_CONTRACT_VERSION,
    GeodesicPropagationCandidate,
    PhenomenonEvent,
    PropagationCandidate,
    PropagationNetworkResult,
    PropagationPairRefusal,
    PropagationScenarioResult,
    ScenarioReconciliation,
)
from .scenarios import PROPAGATION_SENSITIVITY_SCENARIOS
from .service import (
    generate_propagation_network,
    generate_propagation_network_exhaustive,
    run_propagation_sensitivity,
)

__all__ = [
    "COUNTRY_CODES",
    "EDGE_SCHEMA_VERSION",
    "EVENT_SCHEMA_VERSION",
    "GEODESIC_NETWORK_PRODUCER_VERSION",
    "GEODESIC_PROPAGATION_CONTRACT_VERSION",
    "EVIDENCE_DOMAINS",
    "NETWORK_PRODUCER_VERSION",
    "PROPAGATION_CONTRACT_VERSION",
    "PROPAGATION_SENSITIVITY_SCENARIOS",
    "TEMPORAL_CONTRACT_VERSION",
    "EventValidationError",
    "GeodesicPropagationCandidate",
    "PhenomenonEvent",
    "PropagationCandidate",
    "PropagationNetworkResult",
    "PropagationPairRefusal",
    "PropagationScenarioResult",
    "ScenarioReconciliation",
    "evaluate_propagation_pair",
    "generate_propagation_network",
    "generate_propagation_network_exhaustive",
    "require_same_event_build",
    "run_propagation_sensitivity",
]
