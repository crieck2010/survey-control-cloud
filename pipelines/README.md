# Pipelines (Phase 2)

Pipelines use the pure engine in `src/survey_control_cloud/`; they are
not part of it. Network and raster-format dependencies live here.

## NBS bathymetry ingest — `nbs_ingest.py`

Dataset: NOAA BlueTopo, the public product of the National
Bathymetric Source (NBS), tile **BH4ZZ5GQ** — Portsmouth Harbor and
the Piscataqua River mouth, 4 m resolution, UTM zone 19. Identified
through the official BlueTopo Tile Scheme GeoPackage
(`BlueTopo_Tile_Scheme_20261125_160946.gpkg`) in the NOAA Open Data
Dissemination bucket `noaa-ocs-nationalbathymetry-pds`
(registry: https://registry.opendata.aws/noaa-bathymetry/).

What the tile's own metadata says (read from the GeoTIFF, not assumed):

- Compound CRS: NAD83 / UTM zone 19N (EPSG:26919) + NAVD88.
- Vertical datum: **NAVD88**, stated in the image description ("The
  vertical coordinate reference system for this product is NAVD88")
  and in the `VERTICALDATUMWKT` tag, whose remark records the VDatum
  4.2 (20210603) region `MENHMAgome23_8301` and base datum NAD83(2011)
  used to build the product. The file also states BlueTopo "is not on
  a navigational vertical datum" — NAVD88, not MLLW.
- Coordinate epoch: **not stated**. NAD83(2011) is a realization, not
  an epoch; the manifest records epoch as null rather than inventing
  one.
- Accuracy: per-cell vertical uncertainty in band 2 ("Uncertainty",
  metres), carried into every output record. No single dataset-wide
  accuracy value is published.

### Run it

```bash
pip install -e ".[ingest]"
python -m pipelines.nbs_ingest \
  --download-to data/downloads \
  --out data/ingest/portsmouth_bh4zz5gq \
  --clip -70.72 43.055 -70.67 43.11 --stride 8
```

Outputs in the output directory:

- `elevations_full.csv` — the normalized sampled records (large;
  git-ignored). Every record carries longitude/latitude (EPSG:4326),
  native easting/northing (EPSG:26919), elevation in metres on
  NAVD88 exactly as published, per-cell vertical uncertainty, the
  contributor index, and the CRS / vertical datum / epoch / accuracy
  provenance fields.
- `sample_elevations.csv` — the first 500 records (committed).
- `manifest.json` — dataset identity, source URL and SHA-256,
  native and normalized metadata, every transformation applied
  (horizontal re-expression of point coordinates only; **no vertical
  transformation**), record count, bounding boxes, and the S3 status.

The only transformation applied is horizontal: sampled point
coordinates re-expressed from EPSG:26919 to EPSG:4326 with pyproj.
Elevations are never shifted during ingest; a conversion to a tidal
datum must go through the Phase 1 sourced-separation rules.

### S3 upload (ready to run — not yet run)

Phase 2 status: **not uploaded**. The build environment had no AWS
credentials (no `aws` CLI, no `~/.aws`, no AWS access-key environment
variables), so no upload was attempted or claimed. With credentials
for an account where the bucket may be created, the exact steps are:

```bash
aws s3 mb s3://survey-control-cloud-data
aws s3 cp data/ingest/portsmouth_bh4zz5gq/elevations_full.csv \
  s3://survey-control-cloud-data/nbs/portsmouth/BH4ZZ5GQ/elevations_full.csv
aws s3 cp data/ingest/portsmouth_bh4zz5gq/manifest.json \
  s3://survey-control-cloud-data/nbs/portsmouth/BH4ZZ5GQ/manifest.json
aws s3api head-object --bucket survey-control-cloud-data \
  --key nbs/portsmouth/BH4ZZ5GQ/manifest.json
```

or, equivalently, `python pipelines/upload_to_s3.py` (boto3) which
uploads both files and verifies them with head-object calls.
