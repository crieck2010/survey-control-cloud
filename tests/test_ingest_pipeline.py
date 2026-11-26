"""Phase 2: NBS ingest pipeline -- manifest and metadata discipline.

These tests run on a small fixture that mirrors the real BlueTopo
tile BH4ZZ5GQ's published metadata (values copied from the tile's own
tags, retrieved 2026-11-26), so CI stays fast and offline. The real
ingest run and its manifest are committed under
data/ingest/portsmouth_bh4zz5gq/.
"""

import csv
import json
from pathlib import Path

import pytest

from pipelines.nbs_ingest import (
    IngestError,
    attach_metadata,
    build_manifest,
    extract_vertical_datum,
    grid_sample,
    write_csv,
)

REPO_ROOT = Path(__file__).resolve().parents[1]

FIXTURE_DESCRIPTION = (
    "These data are not for navigation. Furthermore, BlueTopo is not "
    "on a navigational vertical datum. The vertical coordinate "
    "reference system for this product is NAVD88 and is further "
    "described in the private GDAL_METADATA TIFF tag as "
    "VERTICALDATUMWKT."
)


def _manifest(**overrides):
    kwargs = dict(
        dataset={"name": "fixture", "tile_id": "BH4ZZ5GQ"},
        source_metadata={"crs_wkt": "fixture"},
        vertical_datum="NAVD88",
        processing={"vertical_transformation_applied": None},
        outputs={"record_count": 0},
        s3={"status": "not_uploaded"},
    )
    kwargs.update(overrides)
    return build_manifest(**kwargs)


class TestVerticalDatumExtraction:
    def test_reads_datum_stated_by_source(self):
        assert extract_vertical_datum(FIXTURE_DESCRIPTION, "") == "NAVD88"

    def test_unstated_datum_is_a_finding_not_a_default(self):
        with pytest.raises(IngestError):
            extract_vertical_datum("no datum mentioned anywhere", "")


class TestManifest:
    def test_manifest_states_datum_and_null_epoch(self):
        manifest = _manifest()
        norm = manifest["normalized_metadata"]
        assert norm["vertical_datum"] == "NAVD88"
        # BlueTopo states no coordinate epoch; the manifest must say
        # so instead of inventing one.
        assert norm["coordinate_epoch"] is None
        assert "not stated" in norm["coordinate_epoch_note"] or (
            "No coordinate epoch is stated" in norm["coordinate_epoch_note"]
        )

    def test_manifest_requires_datum(self):
        with pytest.raises(IngestError):
            _manifest(vertical_datum=None)

    def test_manifest_records_no_vertical_transformation(self):
        manifest = _manifest()
        assert manifest["processing"]["vertical_transformation_applied"] is None


class TestGridSampleAndMetadata:
    def test_sample_skips_nodata_and_attaches_metadata(self):
        np = pytest.importorskip("numpy")
        elev = np.array([[1.0, float("nan")], [-5.0, -10.0]], dtype="float32")
        unc = np.array([[0.5, 0.5], [0.6, 0.7]], dtype="float32")
        contrib = np.array([[1, 1], [2, 2]], dtype="float32")
        raw = grid_sample(
            elev, unc, contrib,
            x_origin=360000.0, y_top=4776000.0, pixel_size=4.0, stride=1,
        )
        assert len(raw) == 3  # NaN cell skipped
        records = attach_metadata(
            raw, native_crs_epsg=26919, vertical_datum="NAVD88",
            epoch=None, accuracy_statement="per-cell band 2",
        )
        for rec in records:
            assert rec["vertical_datum"] == "NAVD88"
            assert rec["coordinate_epoch"] is None
            assert rec["accuracy"] == "per-cell band 2"
            assert -71.0 < rec["longitude"] < -70.0
            assert 43.0 < rec["latitude"] < 43.2
            assert rec["easting_m"] >= 360000.0

    def test_csv_round_trip(self, tmp_path):
        records = attach_metadata(
            [{"x_native": 362000.0, "y_native": 4772000.0,
              "elevation_m": -12.5, "vertical_uncertainty_m": 0.4,
              "contributor_index": 3}],
            native_crs_epsg=26919, vertical_datum="NAVD88",
            epoch=None, accuracy_statement="per-cell band 2",
        )
        path = write_csv(records, tmp_path / "out.csv")
        with open(path, newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        assert len(rows) == 1
        assert rows[0]["vertical_datum"] == "NAVD88"
        assert rows[0]["elevation_m"] == "-12.5"
        assert rows[0]["coordinate_epoch"] == ""  # null, stated as such


class TestCommittedIngestOutputs:
    """The real Phase 2 run's committed artifacts must agree with the
    pipeline's claims."""

    manifest_path = (
        REPO_ROOT / "data" / "ingest" / "portsmouth_bh4zz5gq" / "manifest.json"
    )
    sample_path = (
        REPO_ROOT / "data" / "ingest" / "portsmouth_bh4zz5gq"
        / "sample_elevations.csv"
    )

    @pytest.mark.skipif(
        not manifest_path.exists(), reason="ingest outputs not generated yet"
    )
    def test_committed_manifest(self):
        manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        assert manifest["dataset"]["tile_id"] == "BH4ZZ5GQ"
        assert manifest["normalized_metadata"]["vertical_datum"] == "NAVD88"
        assert manifest["normalized_metadata"]["coordinate_epoch"] is None
        assert manifest["processing"]["vertical_transformation_applied"] is None
        assert manifest["outputs"]["record_count"] > 0
        assert manifest["dataset"]["sha256_geotiff"] == (
            "f948720e81f0a759634ad50638402ec6821ff897d08f74c14c2973ef55e52b22"
        )
        assert manifest["s3"]["status"] == "not_uploaded"

    @pytest.mark.skipif(
        not sample_path.exists(), reason="ingest sample not generated yet"
    )
    def test_committed_sample_rows_carry_metadata(self):
        with open(self.sample_path, newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        assert 0 < len(rows) <= 500
        for row in rows:
            assert row["vertical_datum"] == "NAVD88"
            assert row["longitude"] and row["latitude"]
