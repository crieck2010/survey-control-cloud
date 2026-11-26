# Changelog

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
