"""Datum separations: the vertical leg, sourced or not at all.

Convention (documented, additive): ``separation_m`` is the amount ADDED
to a height expressed in ``from_datum`` to express the same point in
``to_datum``::

    height_in_to_datum = height_in_from_datum + separation_m

A separation may only be applied when it carries a source. Verification
statuses:

* ``"sourced"`` -- a real source (for example a NOAA CO-OPS datum sheet
  or a named VDatum grid and version) is recorded in ``source``.
* ``"test_fixture"`` -- an explicitly labelled fixture value used only
  to test the machinery. It is not a real-world datum value and must
  never be presented as one.
* ``"unverified"`` -- a placeholder with no usable value. Applying one
  raises :class:`UnsourcedSeparationError`.

Phase 1 ships NO real-world separation values. Real values arrive in
Phase 2, pulled from CO-OPS datum sheets and VDatum, per the charter's
rule: no invented datum values, ever.
"""

from __future__ import annotations

from dataclasses import dataclass

from .datums import VerticalDatum
from .errors import DatumMismatchError, UnsourcedSeparationError

_APPLIABLE = ("sourced", "test_fixture")


@dataclass(frozen=True)
class DatumSeparation:
    from_datum: VerticalDatum
    to_datum: VerticalDatum
    separation_m: float | None
    source: str
    verification: str = "unverified"
    uncertainty_m: float | None = None
    source_date: str | None = None

    def validate_applicable(self) -> None:
        """Raise unless this separation may legitimately be applied."""
        if self.separation_m is None:
            raise UnsourcedSeparationError(
                f"separation {self.from_datum.label()} -> "
                f"{self.to_datum.label()} has no value (unverified seed); "
                "refusing to invent one"
            )
        if self.verification not in _APPLIABLE:
            raise UnsourcedSeparationError(
                f"separation {self.from_datum.label()} -> "
                f"{self.to_datum.label()} is marked "
                f"{self.verification!r}; only 'sourced' values (or an "
                "explicitly labelled 'test_fixture') may be applied"
            )
        if self.verification == "sourced" and not (self.source or "").strip():
            raise UnsourcedSeparationError(
                "a 'sourced' separation must name its source"
            )

    def check_endpoints(self, from_datum: VerticalDatum, to_datum: VerticalDatum) -> None:
        if self.from_datum != from_datum or self.to_datum != to_datum:
            raise DatumMismatchError(
                f"separation connects {self.from_datum.label()} -> "
                f"{self.to_datum.label()}, not {from_datum.label()} -> "
                f"{to_datum.label()}"
            )

    def describe(self) -> dict:
        return {
            "from_datum": self.from_datum.label(),
            "to_datum": self.to_datum.label(),
            "separation_m": self.separation_m,
            "uncertainty_m": self.uncertainty_m,
            "source": self.source,
            "source_date": self.source_date,
            "verification": self.verification,
            "convention": "additive: height_in_to = height_in_from + separation_m",
        }


def test_fixture_separation(
    from_datum: VerticalDatum,
    to_datum: VerticalDatum,
    separation_m: float,
    uncertainty_m: float | None = 0.05,
) -> DatumSeparation:
    """Build a clearly-labelled TEST FIXTURE separation.

    The value is arbitrary test data for exercising the transform
    machinery. It is not a measured datum relationship and must never
    be used as one.
    """
    return DatumSeparation(
        from_datum=from_datum,
        to_datum=to_datum,
        separation_m=float(separation_m),
        source="TEST FIXTURE - not a real-world datum value",
        verification="test_fixture",
        uncertainty_m=uncertainty_m,
    )


# Not a pytest test, despite the name: it builds fixture data for tests.
test_fixture_separation.__test__ = False
