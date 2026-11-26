# Tidal Datum Directory

A Survey Control Cloud project (Layer 3). Seed v0.1.0, created 2026-11-25.

## The question it answers

Depth below what?

A charted depth is a coordinate, and like every coordinate it is meaningless without its datum. In US waters, depths are referenced to a local tidal datum, usually Mean Lower Low Water. That datum is not in the EPSG registry. Tidal datums are local: each is defined by observations at specific tide stations over a specific tidal epoch, and its relationship to NAVD88 and to the ellipsoid is measured and published by NOAA through CO-OPS datum sheets and VDatum, not assigned a global code.

Cloud pipelines resolve horizontal CRS by EPSG code and silently default everything else. The vertical datum of a bathymetric dataset is therefore dropped more completely than any other metadata: a depth grid arrives with no statement of what its depths are below. Around Portsmouth, NH, where the tidal range is roughly eight and a half feet, that omission is worth meters of error.

## What this directory is

A structured, versioned, machine readable directory of local tidal datums, built to be looked up the way a pipeline looks up an EPSG code. Each entry gives one locality's tidal datum a stable identifier and records:

- the datum (for example MLLW) and the locality it serves
- the tide station or stations that define it (NOAA CO-OPS station IDs)
- the tidal epoch the datum was computed over
- its measured relationships to NAVD88 and to the NAD83 ellipsoid: separation values with uncertainties, and the source of each value (CO-OPS datum sheet, VDatum grid and version)
- the geographic extent the entry applies to
- sources, retrieval dates, and a verification status for every value

Design goal: this directory should outgrow the project. If it is done well, it becomes a standard reference space for tidal datums, a place where "MLLW at Portsmouth" resolves to a record instead of a shrug, citable by other pipelines, articles, and tools.

## Rules

- No invented values, ever. Every number carries its source. A value not yet pulled from its source is recorded as unverified, never estimated into place.
- Entries are versioned. When NOAA updates a tidal epoch or a VDatum grid, the entry gains a new version; the old one stays on record.
- Identifiers are stable. An entry ID, once published, never changes meaning.
- Units are meters in the data, with the sign convention stated in the schema: separations are given as the height of the tidal datum surface relative to the comparison surface, and the direction is spelled out per relationship so no consumer has to guess.

## Files

- `schema.json` — the entry schema every record validates against.
- `entries.seed.json` — seed entries for the New Hampshire seacoast focus area. Station identities are recorded; numeric datum values are marked unverified until pulled from CO-OPS datum sheets and VDatum at ingest (Phase 2 of the project charter).

## Status

Seed. Focus area: Portsmouth Harbor, the Piscataqua River, and Great Bay, NH, with Portland, ME and Boston, MA included as neighboring reference localities. Verification of all numeric values is Phase 2 work under the Survey Control Cloud charter v1.1.0.
