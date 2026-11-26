"""The metadata model: coordinates that cannot lose their provenance.

A :class:`Coordinate` REQUIRES a horizontal CRS, a vertical datum, a
coordinate epoch, and an accuracy statement. Constructing one without
any of those raises :class:`MissingMetadataError`. There is no default
CRS, no default datum, no default epoch in this engine -- defaults are
how pipelines silently drop metadata.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from pyproj import CRS

from .datums import VerticalDatum
from .errors import MissingMetadataError

# Named horizontal CRSs used in the NH seacoast focus area.
KNOWN_CRS = {
    "NAD83": 4269,  # NAD83 geographic 2D
    "NAD83_GEOGRAPHIC": 4269,
    "NAD83_UTM_19N": 26919,  # NAD83 / UTM Zone 19N
    "UTM_19N": 26919,
    "WEB_MERCATOR": 3857,
    "WGS84": 4326,
}


def parse_crs(crs) -> int:
    """Resolve a CRS reference to an EPSG code (int).

    Accepts an int EPSG code, an ``"EPSG:26919"`` string, a name from
    :data:`KNOWN_CRS`, or a pyproj ``CRS`` object with an EPSG code.
    Anything else fails loud.
    """
    if crs is None:
        raise MissingMetadataError("horizontal CRS is required")
    if isinstance(crs, CRS):
        code = crs.to_epsg()
        if code is None:
            raise MissingMetadataError(
                "horizontal CRS has no EPSG code and cannot be recorded"
            )
        return int(code)
    if isinstance(crs, int):
        if crs <= 0:
            raise ValueError(f"EPSG code must be positive, got {crs}")
        return crs
    if isinstance(crs, str):
        text = crs.strip().upper()
        if text.startswith("EPSG:"):
            return parse_crs(int(text.split(":", 1)[1]))
        if text in KNOWN_CRS:
            return KNOWN_CRS[text]
        raise ValueError(
            f"unknown CRS name {crs!r}; use an EPSG code or one of "
            f"{sorted(KNOWN_CRS)}"
        )
    raise TypeError(f"unsupported CRS reference type: {type(crs).__name__}")


@dataclass(frozen=True)
class CoordinateEpoch:
    """Coordinate epoch as a decimal year, e.g. 2010.0 or 2024.37.

    Epoch is not decoration: coordinates in a dynamic datum move with
    time, and a coordinate without an epoch is quietly wrong.
    """

    decimal_year: float

    def __post_init__(self) -> None:
        value = float(self.decimal_year)
        if not math.isfinite(value) or not (1900.0 <= value <= 2100.0):
            raise ValueError(
                f"coordinate epoch must be a decimal year in [1900, 2100], "
                f"got {self.decimal_year!r}"
            )
        object.__setattr__(self, "decimal_year", value)

    @classmethod
    def of(cls, value) -> "CoordinateEpoch":
        if isinstance(value, CoordinateEpoch):
            return value
        if value is None:
            raise MissingMetadataError("coordinate epoch is required")
        return cls(float(value))


@dataclass(frozen=True)
class Accuracy:
    """Accuracy statement in metres. At least horizontal is required."""

    horizontal_m: float
    vertical_m: float | None = None

    def __post_init__(self) -> None:
        if self.horizontal_m is None:
            raise MissingMetadataError("accuracy (horizontal, metres) is required")
        h = float(self.horizontal_m)
        if not math.isfinite(h) or h <= 0:
            raise ValueError(f"horizontal accuracy must be positive, got {h}")
        object.__setattr__(self, "horizontal_m", h)
        if self.vertical_m is not None:
            v = float(self.vertical_m)
            if not math.isfinite(v) or v <= 0:
                raise ValueError(f"vertical accuracy must be positive, got {v}")
            object.__setattr__(self, "vertical_m", v)

    @classmethod
    def of(cls, value) -> "Accuracy":
        if isinstance(value, Accuracy):
            return value
        if value is None:
            raise MissingMetadataError("accuracy is required")
        return cls(float(value))


@dataclass(frozen=True)
class Coordinate:
    """A coordinate with its full metadata attached, permanently.

    ``x``/``y`` are in the units of ``horizontal_crs`` (degrees for a
    geographic CRS, metres for a projected one); ``z`` (optional for a
    2D point) is a height above ``vertical_datum`` in metres.
    """

    x: float
    y: float
    horizontal_crs: int
    vertical_datum: VerticalDatum
    epoch: CoordinateEpoch
    accuracy: Accuracy
    z: float | None = None
    point_id: str | None = None

    def __init__(
        self,
        x,
        y,
        horizontal_crs=None,
        vertical_datum=None,
        epoch=None,
        accuracy=None,
        z=None,
        point_id=None,
    ):
        if horizontal_crs is None:
            raise MissingMetadataError("horizontal CRS is required")
        if vertical_datum is None:
            raise MissingMetadataError("vertical datum is required")
        if not isinstance(vertical_datum, VerticalDatum):
            raise TypeError("vertical_datum must be a VerticalDatum")
        for label, value in (("x", x), ("y", y)):
            if value is None or not math.isfinite(float(value)):
                raise ValueError(f"{label} must be a finite number, got {value!r}")
        if z is not None and not math.isfinite(float(z)):
            raise ValueError(f"z must be a finite number, got {z!r}")
        object.__setattr__(self, "x", float(x))
        object.__setattr__(self, "y", float(y))
        object.__setattr__(self, "horizontal_crs", parse_crs(horizontal_crs))
        object.__setattr__(self, "vertical_datum", vertical_datum)
        object.__setattr__(self, "epoch", CoordinateEpoch.of(epoch))
        object.__setattr__(self, "accuracy", Accuracy.of(accuracy))
        object.__setattr__(self, "z", None if z is None else float(z))
        object.__setattr__(self, "point_id", point_id)

    @property
    def crs_epsg(self) -> int:
        return self.horizontal_crs

    def metadata_dict(self) -> dict:
        return {
            "horizontal_crs_epsg": self.horizontal_crs,
            "vertical_datum": self.vertical_datum.label(),
            "vertical_datum_kind": self.vertical_datum.kind,
            "vertical_datum_epsg": self.vertical_datum.epsg_code,
            "station_id": self.vertical_datum.station_id,
            "epoch_decimal_year": self.epoch.decimal_year,
            "accuracy_horizontal_m": self.accuracy.horizontal_m,
            "accuracy_vertical_m": self.accuracy.vertical_m,
        }
