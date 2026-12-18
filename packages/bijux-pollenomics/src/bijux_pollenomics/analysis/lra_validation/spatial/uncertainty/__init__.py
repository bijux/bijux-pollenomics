"""Supplied joint-law training-only spatial and forward uncertainty."""

from .contracts import (
    JointSpatialDraw,
    ProductRefusalSelection,
    ProductUnavailableSpatialDraw,
    UnavailableSpatialDraw,
    product_unavailable_draws,
)
from .workflow import propagate_withheld_spatial_draws
from .producer_evidence import TrainingProductSelection

__all__ = [
    "JointSpatialDraw",
    "ProductUnavailableSpatialDraw",
    "ProductRefusalSelection",
    "TrainingProductSelection",
    "product_unavailable_draws",
    "UnavailableSpatialDraw",
    "propagate_withheld_spatial_draws",
]
