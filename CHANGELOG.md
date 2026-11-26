# Changelog

All notable changes are recorded here, following semantic versioning.

## [0.2.0] - 2026-11-26

Phase 2: data and directory.

### Added

- Tidal Datum Directory v0.2.0 (`tidal_datum_directory/entries.v0.2.0.json`;
  seed v0.1.0 kept untouched): real sourced values for Portsmouth
  8423898, Portland 8418150, and Boston 8443970 from NOAA CO-OPS datum
  records (retrieved 2026-11-26) — tidal epoch 1983-2001, station
  coordinates, published datum elevations, and MLLW-to-NAVD88
  separations computed from the published elevations (Portsmouth
  -1.524 m, Portland -1.601 m, Boston -1.678 m), marked verified.
  NAD83 ellipsoid relationships remain unverified (VDatum download
  entry points returned 404 on 2026-11-26; no substitute used), with
  the blocker recorded in each entry. Engine loader for the current
  directory release (`load_current_entries`).
- NBS bathymetry ingest pipeline (`pipelines/nbs_ingest.py`):
  BlueTopo tile BH4ZZ5GQ (Portsmouth Harbor / Piscataqua River
  mouth) downloaded, SHA-256 verified against the official tile
  scheme, inspected, sampled, and normalized to CSV with full
  metadata attached, plus a manifest
  (`data/ingest/portsmouth_bh4zz5gq/manifest.json`) recording the
  source-stated vertical datum (NAVD88), the absence of a stated
  coordinate epoch, and that no vertical transformation was applied.
- S3 upload script (`pipelines/upload_to_s3.py`) and documented
  ready-to-run commands. Not run in this release: no AWS credentials
  were available in the build environment.
- Tests for directory v0.2.0 schema validation and separation
  arithmetic, and for the ingest manifest/metadata discipline.

All notable changes are recorded here, following semantic versioning.

## [0.1.0] - 2026-11-26

Phase 1: the engine.

### Added

- Metadata model: `Coordinate` requires horizontal CRS, vertical datum,
  coordinate epoch, and accuracy, and raises `MissingMetadataError`
  when any is missing.
- `VerticalDatum` as a first-class concept: NAVD88, NAD83 ellipsoid,
  and station-defined local tidal datums (MLLW/MLW/MHW/MHHW/MSL) with
  no EPSG code.
- Horizontal transforms via pyproj (NAD83 geographic, UTM Zone 19N,
  Web Mercator, WGS 84) with epoch carried through unchanged; epoch
  changes raise `EpochMismatchError`.
- Vertical transforms (ellipsoid → orthometric → tidal) applied only
  from sourced `DatumSeparation` values; unsourced or unverified
  separations raise `UnsourcedSeparationError`. No real-world
  separation values ship in this release; tests use explicitly
  labelled test fixtures.
- Full provenance on every transform result.
- Tidal Datum Directory seed v0.1.0 in `tidal_datum_directory/`
  (Portsmouth 8423898, Portland 8418150, Boston 8443970; all values
  unverified), with a loader that refuses to hand out unverified
  relationships as fact.
- License-key and update-check hook stubs (no-ops) for later products
  built on this engine.
- Test suite (71 tests) and GitHub Actions CI.
