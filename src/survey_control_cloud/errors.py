"""Engine errors. Every failure in this engine is loud by design.

Silently dropping datum, epoch, or accuracy metadata is the bug this
project exists to kill, so missing or unsourced metadata raises instead
of being defaulted.
"""


class SurveyControlError(Exception):
    """Base class for all engine errors."""


class MissingMetadataError(SurveyControlError):
    """Required metadata (CRS, vertical datum, epoch, accuracy) is missing."""


class UnsourcedSeparationError(SurveyControlError):
    """A vertical transform was requested without a sourced separation.

    Raised when no separation is supplied, when the separation value is
    None, or when its verification status is not ``sourced`` or the
    explicitly labelled ``test_fixture``.
    """


class EpochMismatchError(SurveyControlError):
    """A transform was asked to change coordinate epoch.

    Phase 1 carries epoch through unchanged. It has no velocity /
    deformation model, so changing epoch would be inventing a result.
    """


class DatumMismatchError(SurveyControlError):
    """A separation does not connect the datums it was applied between."""
