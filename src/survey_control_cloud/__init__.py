"""Survey Control Cloud engine (Phase 1).

Pure Python, zero UI imports, zero cloud/AWS imports. Coordinates carry
their CRS, vertical datum, epoch, and accuracy with them -- always.
"""

__version__ = "0.2.0"

from .datums import VerticalDatum
from .directory import (
    find_entry,
    load_current_entries,
    load_entries,
    require_sourced_relationship,
)
from .errors import (
    DatumMismatchError,
    EpochMismatchError,
    MissingMetadataError,
    SurveyControlError,
    UnsourcedSeparationError,
)
from .hooks import check_for_updates, check_license_key
from .metadata import Accuracy, Coordinate, CoordinateEpoch, parse_crs
from .separations import DatumSeparation, test_fixture_separation
from .transform import (
    Provenance,
    TransformResult,
    transform,
    transform_horizontal,
    transform_vertical,
)

__all__ = [
    "__version__",
    "Accuracy",
    "Coordinate",
    "CoordinateEpoch",
    "DatumMismatchError",
    "DatumSeparation",
    "EpochMismatchError",
    "MissingMetadataError",
    "Provenance",
    "SurveyControlError",
    "TransformResult",
    "UnsourcedSeparationError",
    "VerticalDatum",
    "check_for_updates",
    "check_license_key",
    "find_entry",
    "load_current_entries",
    "load_entries",
    "parse_crs",
    "require_sourced_relationship",
    "test_fixture_separation",
    "transform",
    "transform_horizontal",
    "transform_vertical",
]
