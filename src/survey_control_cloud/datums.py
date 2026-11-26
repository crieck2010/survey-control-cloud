"""Vertical datums as first-class objects.

Three families exist in the New Hampshire seacoast work this engine
serves:

* orthometric datums with an EPSG code (NAVD88, EPSG:5703),
* the ellipsoid itself (NAD83 ellipsoid heights, EPSG:4979 family),
* local tidal datums (MLLW, MLW, MHW, MHHW, MSL) which have **no EPSG
  code at all**. A tidal datum is defined by observations at a specific
  NOAA CO-OPS tide station over a specific tidal epoch, so it is
  represented here as a named, station-defined datum -- never as a
  fabricated EPSG code.
"""

from __future__ import annotations

from dataclasses import dataclass

from .errors import MissingMetadataError

TIDAL_DATUM_NAMES = ("MLLW", "MLW", "MHW", "MHHW", "MSL")
_KINDS = ("orthometric", "ellipsoid", "tidal")


@dataclass(frozen=True)
class VerticalDatum:
    """A vertical datum, identified by name and (where one exists) EPSG code.

    Tidal datums must name their defining CO-OPS station; without a
    station a tidal datum name is meaningless, so construction fails loud.
    """

    name: str
    kind: str
    epsg_code: int | None = None
    station_id: str | None = None
    station_name: str | None = None
    tidal_epoch: str | None = None

    def __post_init__(self) -> None:
        if not self.name or not str(self.name).strip():
            raise MissingMetadataError("vertical datum requires a name")
        if self.kind not in _KINDS:
            raise ValueError(
                f"vertical datum kind must be one of {_KINDS}, got {self.kind!r}"
            )
        if self.kind == "tidal":
            if self.name.upper() not in TIDAL_DATUM_NAMES:
                raise ValueError(
                    f"tidal datum name must be one of {TIDAL_DATUM_NAMES}, "
                    f"got {self.name!r}"
                )
            if self.epsg_code is not None:
                raise ValueError(
                    "tidal datums have no EPSG code; refusing to record a "
                    "fabricated one"
                )
            if not self.station_id:
                raise MissingMetadataError(
                    "a tidal datum is defined by its CO-OPS station; "
                    "station_id is required"
                )

    # -- constructors -----------------------------------------------------

    @classmethod
    def navd88(cls) -> "VerticalDatum":
        return cls(name="NAVD88", kind="orthometric", epsg_code=5703)

    @classmethod
    def nad83_ellipsoid(cls) -> "VerticalDatum":
        return cls(name="NAD83_ellipsoid", kind="ellipsoid", epsg_code=4979)

    @classmethod
    def tidal(
        cls,
        name: str,
        station_id: str,
        station_name: str | None = None,
        tidal_epoch: str | None = None,
    ) -> "VerticalDatum":
        """A local tidal datum defined by a CO-OPS station.

        Example: ``VerticalDatum.tidal("MLLW", "8423898",
        "Fort Point, Portsmouth Harbor, NH")`` -- MLLW at Portsmouth.
        """
        return cls(
            name=name.upper(),
            kind="tidal",
            epsg_code=None,
            station_id=str(station_id),
            station_name=station_name,
            tidal_epoch=tidal_epoch,
        )

    # -- helpers ----------------------------------------------------------

    @property
    def is_tidal(self) -> bool:
        return self.kind == "tidal"

    @property
    def has_epsg_code(self) -> bool:
        return self.epsg_code is not None

    def label(self) -> str:
        """Human-readable, unambiguous label, e.g. 'MLLW @ CO-OPS 8423898'."""
        if self.is_tidal:
            return f"{self.name} @ CO-OPS {self.station_id}"
        return self.name
