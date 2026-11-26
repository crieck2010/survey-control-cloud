"""Transformations with provenance.

Every transform returns a :class:`TransformResult` carrying the new
coordinate plus a :class:`Provenance` record: source and target CRS,
vertical datum, and epoch, the accuracy, and exactly what was applied.
Nothing moves silently.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import pyproj

from . import __version__
from .datums import VerticalDatum
from .errors import EpochMismatchError, MissingMetadataError
from .metadata import Accuracy, Coordinate, CoordinateEpoch, parse_crs
from .separations import DatumSeparation


@dataclass(frozen=True)
class Provenance:
    source: dict
    target: dict
    operations: tuple[str, ...] = ()
    separations_applied: tuple[dict, ...] = ()
    engine_version: str = __version__
    pyproj_version: str = pyproj.__version__

    def to_dict(self) -> dict:
        return {
            "source": self.source,
            "target": self.target,
            "operations": list(self.operations),
            "separations_applied": list(self.separations_applied),
            "engine_version": self.engine_version,
            "pyproj_version": self.pyproj_version,
        }


@dataclass(frozen=True)
class TransformResult:
    point: Coordinate
    provenance: Provenance

    def to_dict(self) -> dict:
        return {
            "point": {
                "x": self.point.x,
                "y": self.point.y,
                "z": self.point.z,
                "point_id": self.point.point_id,
                **self.point.metadata_dict(),
            },
            "provenance": self.provenance.to_dict(),
        }


def _check_epoch(source: Coordinate, target_epoch) -> CoordinateEpoch:
    """Epoch is carried unchanged; changing it fails loud (no model)."""
    if target_epoch is None:
        return source.epoch
    requested = CoordinateEpoch.of(target_epoch)
    if requested != source.epoch:
        raise EpochMismatchError(
            f"epoch change requested ({source.epoch.decimal_year} -> "
            f"{requested.decimal_year}); Phase 1 has no velocity model and "
            "will not fabricate an epoch transformation. Epoch is carried "
            "through unchanged or the request fails."
        )
    return requested


def transform_horizontal(
    point: Coordinate,
    target_crs,
    target_epoch=None,
) -> TransformResult:
    """Transform x/y to ``target_crs`` via pyproj, metadata carried."""
    target_epsg = parse_crs(target_crs)
    epoch = _check_epoch(point, target_epoch)
    transformer = pyproj.Transformer.from_crs(
        point.horizontal_crs, target_epsg, always_xy=True
    )
    new_x, new_y = transformer.transform(point.x, point.y)
    if not (math.isfinite(new_x) and math.isfinite(new_y)):
        raise ValueError("pyproj returned a non-finite result")
    result_point = Coordinate(
        x=new_x,
        y=new_y,
        z=point.z,
        horizontal_crs=target_epsg,
        vertical_datum=point.vertical_datum,
        epoch=epoch,
        accuracy=point.accuracy,
        point_id=point.point_id,
    )
    provenance = Provenance(
        source=point.metadata_dict(),
        target=result_point.metadata_dict(),
        operations=(
            f"horizontal pyproj EPSG:{point.horizontal_crs} -> EPSG:{target_epsg}",
            "epoch carried through unchanged",
            "vertical datum unchanged (horizontal-only transform)",
        ),
    )
    return TransformResult(point=result_point, provenance=provenance)


def transform_vertical(
    point: Coordinate,
    target_vertical_datum: VerticalDatum,
    separation: DatumSeparation | None = None,
) -> TransformResult:
    """Move z between vertical datums using a sourced separation only.

    ellipsoid height -> orthometric height -> tidal datum is expressed
    as chained calls of this function, one sourced separation per leg.
    Without a sourced separation for a leg, this raises.
    """
    if not isinstance(target_vertical_datum, VerticalDatum):
        raise TypeError("target_vertical_datum must be a VerticalDatum")
    if point.z is None:
        raise MissingMetadataError(
            "vertical transform requires a z value on the point"
        )
    if target_vertical_datum == point.vertical_datum:
        result_point = point
        provenance = Provenance(
            source=point.metadata_dict(),
            target=point.metadata_dict(),
            operations=("vertical datum unchanged; no separation applied",),
        )
        return TransformResult(point=result_point, provenance=provenance)
    if separation is None:
        from .errors import UnsourcedSeparationError

        raise UnsourcedSeparationError(
            f"no separation supplied for {point.vertical_datum.label()} -> "
            f"{target_vertical_datum.label()}; refusing to guess a datum "
            "separation. Supply a sourced DatumSeparation (Phase 2 pulls "
            "real values from CO-OPS datum sheets and VDatum)."
        )
    separation.check_endpoints(point.vertical_datum, target_vertical_datum)
    separation.validate_applicable()
    new_z = point.z + separation.separation_m
    vertical_accuracy = point.accuracy.vertical_m
    if vertical_accuracy is not None and separation.uncertainty_m is not None:
        vertical_accuracy = math.hypot(vertical_accuracy, separation.uncertainty_m)
    result_point = Coordinate(
        x=point.x,
        y=point.y,
        z=new_z,
        horizontal_crs=point.horizontal_crs,
        vertical_datum=target_vertical_datum,
        epoch=point.epoch,
        accuracy=Accuracy(point.accuracy.horizontal_m, vertical_accuracy),
        point_id=point.point_id,
    )
    provenance = Provenance(
        source=point.metadata_dict(),
        target=result_point.metadata_dict(),
        operations=(
            f"vertical {point.vertical_datum.label()} -> "
            f"{target_vertical_datum.label()} via sourced separation",
            "epoch carried through unchanged",
            "horizontal CRS unchanged (vertical-only transform)",
        ),
        separations_applied=(separation.describe(),),
    )
    return TransformResult(point=result_point, provenance=provenance)


def transform(
    point: Coordinate,
    target_crs=None,
    target_vertical_datum: VerticalDatum | None = None,
    separation: DatumSeparation | None = None,
    target_epoch=None,
) -> TransformResult:
    """Combined transform: horizontal (if requested) then vertical.

    Provenance from both legs is merged so the result states everything
    that was applied, in order.
    """
    current = point
    operations: list[str] = []
    separations: list[dict] = []
    if target_crs is not None and parse_crs(target_crs) != point.horizontal_crs:
        step = transform_horizontal(current, target_crs, target_epoch=target_epoch)
        current = step.point
        operations.extend(step.provenance.operations)
    else:
        _check_epoch(point, target_epoch)
    if target_vertical_datum is not None:
        step = transform_vertical(current, target_vertical_datum, separation)
        current = step.point
        operations.extend(step.provenance.operations)
        separations.extend(step.provenance.separations_applied)
    provenance = Provenance(
        source=point.metadata_dict(),
        target=current.metadata_dict(),
        operations=tuple(operations) or ("identity transform; nothing applied",),
        separations_applied=tuple(separations),
    )
    return TransformResult(point=current, provenance=provenance)
