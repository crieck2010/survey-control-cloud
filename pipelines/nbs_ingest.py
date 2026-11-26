"""Ingest one NOAA National Bathymetric Source (BlueTopo) tile, end to end.

Pipeline: download (or open a local copy) -> inspect the tile's own
metadata -> sample a bounded subset of grid cells -> attach the full
Phase 1 metadata model (CRS, vertical datum as stated by the source,
epoch as stated by the source, accuracy as published by the source) ->
write a normalized CSV plus a manifest JSON that records exactly what
was done.

Metadata discipline (the point of this project):

- The vertical datum is read from the dataset's own metadata. If the
  source does not state one, this pipeline raises instead of guessing.
- No vertical transformation is ever applied here. BlueTopo tiles are
  published on NAVD88; converting them to a tidal datum would require a
  sourced separation applied through the Phase 1 engine rules, and is
  out of scope for ingest.
- The only transformation applied is the horizontal re-expression of
  sampled point coordinates from the tile CRS (EPSG:26919) to WGS 84
  longitude/latitude (EPSG:4326) for the CSV output, recorded in the
  manifest.
- Coordinate epoch: BlueTopo metadata names the NAD83(2011)
  realization (in the VERTICALDATUMWKT remark) but states no
  coordinate epoch. The manifest records epoch as null / not stated,
  and the normalized records say so too. Nothing is invented.

Heavy dependencies (rasterio, numpy, requests) are imported lazily
inside the functions that need them, so the manifest logic can be
unit-tested without them.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path

REGISTRY_URL = "https://registry.opendata.aws/noaa-bathymetry/"
BUCKET_BASE = "https://noaa-ocs-nationalbathymetry-pds.s3.amazonaws.com"

# The Phase 2 dataset: the BlueTopo tile covering Portsmouth Harbor /
# the Piscataqua River mouth (identified through the official BlueTopo
# Tile Scheme GeoPackage, BlueTopo_Tile_Scheme_20261125_160946.gpkg).
PORTSMOUTH_TILE = {
    "tile_id": "BH4ZZ5GQ",
    "geotiff_name": "BlueTopo_BH4ZZ5GQ_20260922.tiff",
    "geotiff_url": BUCKET_BASE + "/BlueTopo/BH4ZZ5GQ/BlueTopo_BH4ZZ5GQ_20260922.tiff",
    "rat_url": BUCKET_BASE + "/BlueTopo/BH4ZZ5GQ/BlueTopo_BH4ZZ5GQ_20260922.tiff.aux.xml",
    "tile_scheme": "BlueTopo_Tile_Scheme_20261125_160946.gpkg",
    "resolution": "4m",
    "utm_zone": 19,
}


class IngestError(Exception):
    """Raised when a source dataset fails the metadata discipline."""


def sha256_of(path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def extract_vertical_datum(image_description: str, crs_wkt: str) -> str:
    """Return the vertical datum AS STATED by the dataset's own metadata.

    Raises IngestError if neither the image description nor the CRS
    states one -- an unstated datum is a finding, never a default.
    """
    text = image_description or ""
    marker = "The vertical coordinate reference system for this product is"
    if marker in text:
        datum = text.split(marker, 1)[1].strip().split()[0].strip(".")
        if datum:
            return datum
    if "North American Vertical Datum 1988" in text or "NAVD88" in (crs_wkt or ""):
        return "NAVD88"
    raise IngestError(
        "source metadata does not state a vertical datum; refusing to guess one"
    )


def inspect_geotiff(path) -> dict:
    """Read a BlueTopo GeoTIFF's own metadata (no values are altered)."""
    import rasterio
    from rasterio.crs import CRS as RioCRS  # noqa: F401  (kept for clarity)

    with rasterio.open(path) as ds:
        tags = ds.tags()
        crs_wkt = ds.crs.to_wkt() if ds.crs else ""
        bounds = ds.bounds
        lonlat = None
        try:
            from pyproj import Transformer

            to_ll = Transformer.from_crs(ds.crs, "EPSG:4326", always_xy=True)
            minlon, minlat = to_ll.transform(bounds.left, bounds.bottom)
            maxlon, maxlat = to_ll.transform(bounds.right, bounds.top)
            lonlat = {
                "min_lon": minlon,
                "min_lat": minlat,
                "max_lon": maxlon,
                "max_lat": maxlat,
            }
        except Exception:
            lonlat = None
        bands = []
        for i in range(1, ds.count + 1):
            btags = ds.tags(i)
            bands.append(
                {
                    "index": i,
                    "description": ds.descriptions[i - 1],
                    "statistics": {
                        k.replace("STATISTICS_", "").lower(): btags.get(k)
                        for k in (
                            "STATISTICS_MINIMUM",
                            "STATISTICS_MAXIMUM",
                            "STATISTICS_MEAN",
                            "STATISTICS_STDDEV",
                            "STATISTICS_VALID_PERCENT",
                        )
                        if btags.get(k) is not None
                    },
                }
            )
        return {
            "driver": ds.driver,
            "width": ds.width,
            "height": ds.height,
            "band_count": ds.count,
            "dtypes": list(ds.dtypes),
            "crs_wkt": crs_wkt,
            "crs_epsg": ds.crs.to_epsg() if ds.crs else None,
            "bounds_native": {
                "left": bounds.left,
                "bottom": bounds.bottom,
                "right": bounds.right,
                "top": bounds.top,
            },
            "bounds_lonlat": lonlat,
            "pixel_size": [abs(ds.transform.a), abs(ds.transform.e)],
            "nodata": "NaN" if ds.nodata is not None and math.isnan(ds.nodata) else ds.nodata,
            "image_description": tags.get("TIFFTAG_IMAGEDESCRIPTION", ""),
            "vertical_datum_wkt": tags.get("VERTICALDATUMWKT", ""),
            "datetime": tags.get("TIFFTAG_DATETIME"),
            "artist": tags.get("TIFFTAG_ARTIST"),
            "copyright": tags.get("TIFFTAG_COPYRIGHT"),
            "bands": bands,
        }


def grid_sample(elev, unc, contrib, *, x_origin, y_top, pixel_size, stride,
                row_offset=0, col_offset=0):
    """Yield sampled cell dicts from band arrays (pure, testable).

    ``elev``/``unc``/``contrib`` are 2D numpy arrays of the clip window.
    NaN elevation cells (no data) are skipped. Coordinates returned are
    native-CRS cell-centre coordinates.
    """
    import numpy as np

    records = []
    rows, cols = elev.shape
    for r in range(0, rows, stride):
        for c in range(0, cols, stride):
            value = float(elev[r, c])
            if not math.isfinite(value):
                continue
            x = x_origin + (col_offset + c + 0.5) * pixel_size
            y = y_top - (row_offset + r + 0.5) * pixel_size
            u = float(unc[r, c]) if unc is not None else None
            records.append(
                {
                    "x_native": x,
                    "y_native": y,
                    "elevation_m": value,
                    "vertical_uncertainty_m": (
                        u if u is not None and math.isfinite(u) else None
                    ),
                    "contributor_index": (
                        int(contrib[r, c]) if contrib is not None else None
                    ),
                }
            )
    return records


def attach_metadata(records, *, native_crs_epsg, vertical_datum,
                    epoch, accuracy_statement):
    """Attach the Phase 1 metadata fields to sampled records.

    Adds WGS 84 longitude/latitude (the one recorded transformation)
    and stamps every record with CRS, vertical datum, epoch, and
    accuracy provenance. Records are otherwise unaltered.
    """
    from pyproj import Transformer

    to_ll = Transformer.from_crs(
        f"EPSG:{native_crs_epsg}", "EPSG:4326", always_xy=True
    )
    out = []
    for rec in records:
        lon, lat = to_ll.transform(rec["x_native"], rec["y_native"])
        out.append(
            {
                "longitude": round(lon, 7),
                "latitude": round(lat, 7),
                "easting_m": rec["x_native"],
                "northing_m": rec["y_native"],
                "elevation_m": rec["elevation_m"],
                "vertical_uncertainty_m": rec["vertical_uncertainty_m"],
                "contributor_index": rec["contributor_index"],
                "horizontal_crs": "EPSG:4326 (point coordinates); "
                f"EPSG:{native_crs_epsg} (native grid)",
                "vertical_datum": vertical_datum,
                "coordinate_epoch": epoch,
                "accuracy": accuracy_statement,
            }
        )
    return out


def build_manifest(*, dataset, source_metadata, vertical_datum,
                   processing, outputs, s3):
    """Assemble the ingest manifest from inspected facts only."""
    if not vertical_datum:
        raise IngestError("manifest requires the source-stated vertical datum")
    return {
        "manifest_version": "1.0",
        "project": "Survey Control Cloud",
        "phase": "Phase 2 - NBS bathymetry ingest",
        "dataset": dataset,
        "source_metadata": source_metadata,
        "normalized_metadata": {
            "horizontal_crs_native": "EPSG:26919 (NAD83 / UTM zone 19N)",
            "horizontal_crs_output_points": "EPSG:4326 (WGS 84 longitude/latitude)",
            "vertical_datum": vertical_datum,
            "vertical_datum_basis": (
                "As stated in the dataset's own metadata "
                "(TIFFTAG_IMAGEDESCRIPTION and the compound CRS / "
                "VERTICALDATUMWKT tag of the GeoTIFF)."
            ),
            "coordinate_epoch": None,
            "coordinate_epoch_note": (
                "No coordinate epoch is stated in the dataset metadata. "
                "The VERTICALDATUMWKT remark names the NAD83(2011) "
                "realization; a realization is not an epoch, and none is "
                "invented here."
            ),
            "accuracy": (
                "Per-cell vertical uncertainty is published in band 2 "
                "('Uncertainty', metres) and carried into every output "
                "record; no single dataset-wide accuracy value is "
                "published or claimed."
            ),
        },
        "processing": processing,
        "outputs": outputs,
        "s3": s3,
    }


def write_csv(records, path):
    fieldnames = [
        "longitude", "latitude", "easting_m", "northing_m", "elevation_m",
        "vertical_uncertainty_m", "contributor_index", "horizontal_crs",
        "vertical_datum", "coordinate_epoch", "accuracy",
    ]
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for rec in records:
            writer.writerow({k: rec.get(k) for k in fieldnames})
    return path


def _stats(values):
    vals = [v for v in values if v is not None and math.isfinite(v)]
    if not vals:
        return None
    return {
        "count": len(vals),
        "min": min(vals),
        "max": max(vals),
        "mean": sum(vals) / len(vals),
    }


def run_ingest(tiff_path, out_dir, *, stride=8, clip_lonlat=None,
               sample_rows=500, retrieved="2026-11-26"):
    """Run the full ingest on a local BlueTopo tile and write outputs."""
    import rasterio
    from rasterio.windows import from_bounds

    tiff_path = Path(tiff_path)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    meta = inspect_geotiff(tiff_path)
    vertical_datum = extract_vertical_datum(
        meta["image_description"], meta["crs_wkt"]
    )

    with rasterio.open(tiff_path) as ds:
        window = None
        row_off = col_off = 0
        if clip_lonlat is not None:
            from pyproj import Transformer

            to_native = Transformer.from_crs(
                "EPSG:4326", ds.crs, always_xy=True
            )
            left, bottom = to_native.transform(
                clip_lonlat[0], clip_lonlat[1]
            )
            right, top = to_native.transform(
                clip_lonlat[2], clip_lonlat[3]
            )
            window = from_bounds(left, bottom, right, top, ds.transform)
            window = window.round_offsets().round_lengths()
            row_off, col_off = int(window.row_off), int(window.col_off)
        elev = ds.read(1, window=window)
        unc = ds.read(2, window=window) if ds.count >= 2 else None
        contrib = ds.read(3, window=window) if ds.count >= 3 else None
        x_origin = ds.transform.c
        y_top = ds.transform.f
        pixel = abs(ds.transform.a)

    raw = grid_sample(
        elev, unc, contrib, x_origin=x_origin, y_top=y_top,
        pixel_size=pixel, stride=stride, row_offset=row_off,
        col_offset=col_off,
    )
    accuracy_statement = (
        "Per-cell vertical uncertainty from source band 2 "
        "(Uncertainty, metres); see vertical_uncertainty_m."
    )
    records = attach_metadata(
        raw,
        native_crs_epsg=meta["crs_epsg"] or 26919,
        vertical_datum=vertical_datum,
        epoch=None,
        accuracy_statement=accuracy_statement,
    )

    full_csv = out_dir / "elevations_full.csv"
    write_csv(records, full_csv)
    sample_csv = None
    if sample_rows and len(records) > sample_rows:
        sample_csv = out_dir / "sample_elevations.csv"
        write_csv(records[:sample_rows], sample_csv)

    dataset = {
        "name": "NOAA BlueTopo - National Bathymetric Source (NBS)",
        "tile_id": PORTSMOUTH_TILE["tile_id"],
        "file": PORTSMOUTH_TILE["geotiff_name"],
        "source_url": PORTSMOUTH_TILE["geotiff_url"],
        "rat_url": PORTSMOUTH_TILE["rat_url"],
        "registry_url": REGISTRY_URL,
        "tile_scheme": PORTSMOUTH_TILE["tile_scheme"],
        "resolution_as_published": PORTSMOUTH_TILE["resolution"],
        "retrieved": retrieved,
        "sha256_geotiff": sha256_of(tiff_path),
        "file_size_bytes": tiff_path.stat().st_size,
        "artist": meta["artist"],
        "copyright": meta["copyright"],
        "source_datetime": meta["datetime"],
    }
    processing = {
        "transformations_applied": [
            "Horizontal re-expression of sampled point coordinates from "
            "EPSG:26919 (native grid) to EPSG:4326 (CSV longitude/"
            "latitude columns), via pyproj. Native easting/northing are "
            "also retained on every record."
        ],
        "vertical_transformation_applied": None,
        "vertical_transformation_note": (
            "None. Elevations are carried exactly as published, on "
            "NAVD88. Any conversion to a tidal datum must go through "
            "the Phase 1 sourced-separation rules and is not part of "
            "ingest."
        ),
        "resampling": (
            f"None. The normalized output is a stride-{stride} sample "
            f"of native {pixel:g} m grid cells (cell-centre points, no "
            "interpolation)."
        ),
        "clip_lonlat": list(clip_lonlat) if clip_lonlat else None,
        "valid_cell_percent_band1": meta["bands"][0]["statistics"].get(
            "valid_percent"
        ),
    }
    outputs = {
        "normalized_csv": full_csv.name,
        "sample_csv": sample_csv.name if sample_csv else None,
        "record_count": len(records),
        "elevation_m_stats_sampled": _stats(
            [r["elevation_m"] for r in records]
        ),
        "vertical_uncertainty_m_stats_sampled": _stats(
            [r["vertical_uncertainty_m"] for r in records]
        ),
        "bounding_box_lonlat": meta["bounds_lonlat"],
        "bounding_box_native": meta["bounds_native"],
    }
    s3 = {
        "status": "not_uploaded",
        "reason": (
            "No AWS credentials are available in this environment "
            "(no aws CLI, no ~/.aws, no AWS access-key environment "
            "variables), so no upload was attempted or claimed."
        ),
        "target_bucket": "survey-control-cloud-data",
        "target_keys": [
            "nbs/portsmouth/BH4ZZ5GQ/elevations_full.csv",
            "nbs/portsmouth/BH4ZZ5GQ/manifest.json",
        ],
        "ready_to_run": "See pipelines/README.md for the exact commands.",
    }
    manifest = build_manifest(
        dataset=dataset,
        source_metadata={
            "crs_wkt": meta["crs_wkt"],
            "vertical_datum_wkt": meta["vertical_datum_wkt"],
            "image_description": meta["image_description"],
            "grid": {
                "width": meta["width"],
                "height": meta["height"],
                "band_count": meta["band_count"],
                "dtypes": meta["dtypes"],
                "pixel_size": meta["pixel_size"],
                "nodata": meta["nodata"],
            },
            "bands": meta["bands"],
        },
        vertical_datum=vertical_datum,
        processing=processing,
        outputs=outputs,
        s3=s3,
    )
    manifest_path = out_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=1) + "\n",
                             encoding="utf-8")
    return manifest


def download_tile(dest_dir) -> Path:
    import requests

    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    target = dest_dir / PORTSMOUTH_TILE["geotiff_name"]
    if not target.exists():
        with requests.get(PORTSMOUTH_TILE["geotiff_url"], stream=True,
                          timeout=300) as resp:
            resp.raise_for_status()
            with open(target, "wb") as handle:
                for chunk in resp.iter_content(1 << 20):
                    handle.write(chunk)
    return target


def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", help="Local BlueTopo GeoTIFF path")
    parser.add_argument("--download-to", help="Download the tile here first")
    parser.add_argument("--out", required=True, help="Output directory")
    parser.add_argument("--stride", type=int, default=8)
    parser.add_argument("--sample-rows", type=int, default=500)
    parser.add_argument(
        "--clip", nargs=4, type=float,
        metavar=("MINLON", "MINLAT", "MAXLON", "MAXLAT"),
        help="Optional lon/lat clip box",
    )
    args = parser.parse_args(argv)
    tiff = args.input
    if args.download_to:
        tiff = str(download_tile(args.download_to))
    if not tiff:
        parser.error("provide --input or --download-to")
    manifest = run_ingest(
        tiff, args.out, stride=args.stride,
        clip_lonlat=tuple(args.clip) if args.clip else None,
        sample_rows=args.sample_rows,
    )
    print(json.dumps({
        "tile": manifest["dataset"]["tile_id"],
        "vertical_datum": manifest["normalized_metadata"]["vertical_datum"],
        "records": manifest["outputs"]["record_count"],
        "s3": manifest["s3"]["status"],
    }, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
