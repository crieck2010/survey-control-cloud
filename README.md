# Survey Control Cloud

**Depth below what?**

A charted depth is a coordinate, and like every coordinate it is
meaningless without its datum. US charted depths are referenced to a
local tidal datum — usually Mean Lower Low Water — and that datum has
no EPSG code. Tidal datums are defined by tide stations and tidal
epochs, not by global CRS registries, so cloud pipelines silently drop
the vertical datum, and with it, metres of meaning. Around Portsmouth,
NH, where the tidal range is roughly eight and a half feet, that
omission matters.

Survey Control Cloud is a datum- and epoch-aware coordinate
transformation engine for the New Hampshire seacoast — Portsmouth
Harbor, the Piscataqua River, and Great Bay — built so that location
data carries its CRS, datum, epoch, and accuracy with it instead of
throwing that metadata away.

## Phase 1: the engine

Pure Python, zero UI imports, zero cloud imports, importable and
testable standalone. Phase 1 is the transformation and metadata model:

- A `Coordinate` **requires** a horizontal CRS, a vertical datum, a
  coordinate epoch, and an accuracy. Missing any of them raises
  `MissingMetadataError`. There are no defaults — defaults are how
  pipelines silently drop metadata.
- Vertical datum is a first-class concept: NAVD88, NAD83 ellipsoid
  heights, and local tidal datums such as **MLLW at Portsmouth
  (CO-OPS station 8423898)**, represented as named, station-defined
  datums — never as fabricated EPSG codes.
- Horizontal transforms via [pyproj](https://pyproj4.github.io/pyproj/stable/)
  between the CRSs of the focus-area work (NAD83 geographic, UTM
  Zone 19N, Web Mercator, WGS 84), with epoch carried through
  unchanged and stated in the result. Asking the engine to *change*
  epoch raises `EpochMismatchError` — Phase 1 has no velocity model
  and will not fabricate one.
- The vertical leg is structured ellipsoid height → orthometric
  height → tidal datum, one sourced separation per leg. A separation
  is only applied when it carries a source; otherwise
  `UnsourcedSeparationError`. **Phase 1 ships no real-world datum
  separation values.** Real values arrive in Phase 2 from NOAA CO-OPS
  datum sheets and VDatum. Tests use explicitly labelled test-fixture
  separations, which are not real datum values.
- Every transform returns full provenance: source and target CRS,
  datum, and epoch, the accuracy, and exactly what was applied.

## Quick start

```bash
pip install -e ".[dev]"
pytest
```

```python
from survey_control_cloud import (
    Accuracy, Coordinate, CoordinateEpoch, VerticalDatum,
    transform_horizontal,
)

point = Coordinate(
    x=-70.7425, y=43.0703, z=12.34,
    horizontal_crs=4269,                              # NAD83 geographic
    vertical_datum=VerticalDatum.navd88(),
    epoch=CoordinateEpoch(2010.0),
    accuracy=Accuracy(0.02, 0.03),
)

result = transform_horizontal(point, 26919)           # UTM Zone 19N
print(result.point.x, result.point.y)                 # metres, with metadata
print(result.provenance.to_dict())                    # what was applied
```

## Tidal Datum Directory (Layer 3, seed)

`tidal_datum_directory/` holds the seed of a versioned, machine-readable
registry of local tidal datums — built to be looked up the way a
pipeline looks up an EPSG code, so "MLLW at Portsmouth" resolves to a
record instead of a shrug. Seed v0.1.0 covers Portsmouth (8423898),
Portland (8418150), and Boston (8443970). All numeric values in the
seed are null and marked **unverified** until Phase 2 pulls them from
CO-OPS datum sheets and VDatum. They must not be consumed as fact.

## Roadmap (charter phases)

- **Phase 1 (this release, v0.1.0):** engine — transformation and
  metadata model, vertical datum first class, test suite green.
- **Phase 2:** data and directory — one NH seacoast bathymetric
  dataset ingested end to end; directory values sourced.
- **Phase 3:** API — transform endpoint and directory lookup on
  Lambda + API Gateway.
- **Phase 4:** map — bathymetry and control explorer, vertical datum
  stated on every surface.
- **Phase 5:** reputation pass — series, directory announcement,
  Community Builders packaging.

No claims of survey-grade output: this engine demonstrates metadata
discipline; it does not stamp anything.

## License

MIT. See `LICENSE`.

## Phase 2: data and the directory, with real sourced values

- **Tidal Datum Directory v0.2.0** (`tidal_datum_directory/entries.v0.2.0.json`;
  the v0.1.0 seed is kept untouched). For Portsmouth (8423898),
  Portland (8418150), and Boston (8443970): tidal epoch 1983–2001,
  station coordinates, and the datum elevations published on each
  station's NOAA CO-OPS datum record, retrieved 2026-11-26. The
  MLLW-to-NAVD88 separation is computed from the two published
  elevations above station datum, arithmetic shown in each entry:
  Portsmouth **−1.524 m**, Portland **−1.601 m**, Boston **−1.678 m**
  (MLLW sits that far below NAVD88). Those relationships are verified
  and now consumable through the engine's sourced-relationship rules.
  The NAD83 ellipsoid relationships remain **unverified**: the VDatum
  download entry points linked from NOAA's own pages returned 404 on
  2026-11-26, and no substitute computation was recorded in VDatum's
  place — each entry carries the full blocker note. CO-OPS publishes
  no uncertainties, so uncertainty fields are null, not estimated.
- **Bathymetry ingest** (`pipelines/`): one NOAA National
  Bathymetric Source (BlueTopo) tile, **BH4ZZ5GQ** — Portsmouth
  Harbor / Piscataqua River mouth, 4 m, UTM 19N — ingested end to
  end: download (SHA-256 verified against the official tile scheme),
  metadata inspection, stride-sampled normalized CSV, and a manifest
  (`data/ingest/portsmouth_bh4zz5gq/`). The tile's own metadata states
  its vertical datum: **NAVD88** — not a navigational (tidal) datum.
  It states no coordinate epoch, and the manifest records that
  absence rather than inventing one. No vertical transformation is
  applied during ingest. S3 upload is documented and ready to run in
  `pipelines/README.md` but was **not** run: the build environment
  has no AWS credentials, and the manifest says so.
