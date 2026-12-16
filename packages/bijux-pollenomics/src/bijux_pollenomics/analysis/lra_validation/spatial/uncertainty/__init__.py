"""Supplied joint-law training-only spatial and forward uncertainty."""

from .contracts import (
    JointSpatialDraw,
    ProductRefusalSelection,
    ProductUnavailableSpatialDraw,
    UnavailableSpatialDraw,
    product_unavailable_draws,
)
from .workflow import propagate_withheld_spatial_draws

__all__ = [
    "JointSpatialDraw",
    "ProductUnavailableSpatialDraw",
    "ProductRefusalSelection",
    "product_unavailable_draws",
    "UnavailableSpatialDraw",
    "propagate_withheld_spatial_draws",
]
