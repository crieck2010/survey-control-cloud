"""Phase 2: Tidal Datum Directory v0.2.0 -- sourced values, honestly marked.

The NAVD88 separations in v0.2.0 were computed from the elevations
published on each station's NOAA CO-OPS datum record (MLLW and NAVD88
elevations above station datum). These tests re-derive the arithmetic
from the published values recorded in the entries themselves, so a
transcription error in either the values or the separation fails here.

The NAD83 ellipsoid relationships remain unverified (VDatum could not
be obtained -- see the blocker note in each entry), and the engine
must still refuse to hand them out as fact.
"""

import json
from pathlib import Path

import jsonschema
import pytest

from survey_control_cloud import (
    UnsourcedSeparationError,
    find_entry,
    load_current_entries,
    require_sourced_relationship,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
DIRECTORY_DIR = REPO_ROOT / "tidal_datum_directory"

# Published CO-OPS datum-record values (metres above station datum)
# and the separations they imply. Source: NOAA CO-OPS MDAPI datums
# records, units=metric, retrieved 2026-11-26.
EXPECTED = {
    "8423898": {"mllw": 0.826, "navd88": 2.35, "separation": -1.524,
                "lat": 43.0717, "lon": -70.7117},
    "8418150": {"mllw": 2.607, "navd88": 4.208, "separation": -1.601,
                "lat": 43.658054, "lon": -70.24416},
    "8443970": {"mllw": 1.074, "navd88": 2.752, "separation": -1.678,
                "lat": 42.35389, "lon": -71.05028},
}


@pytest.fixture(scope="module")
def payload():
    return json.loads(
        (DIRECTORY_DIR / "entries.v0.2.0.json").read_text(encoding="utf-8")
    )


@pytest.fixture(scope="module")
def schema():
    return json.loads(
        (DIRECTORY_DIR / "schema.json").read_text(encoding="utf-8")
    )


class TestSchemaValidation:
    def test_release_is_v020(self, payload):
        assert payload["version"] == "0.2.0"
        assert len(payload["entries"]) == 3

    def test_every_entry_validates_against_schema(self, payload, schema):
        for entry in payload["entries"]:
            jsonschema.validate(entry, schema)

    def test_seed_file_untouched(self):
        seed = json.loads(
            (DIRECTORY_DIR / "entries.seed.json").read_text(encoding="utf-8")
        )
        assert seed["version"] == "0.1.0"
        for entry in seed["entries"]:
            assert entry["status"] == "seed"
            assert entry["tidal_epoch"] is None


class TestSourcedValues:
    @pytest.mark.parametrize("station", sorted(EXPECTED))
    def test_epoch_coordinates_and_values(self, station):
        entries = load_current_entries()
        entry = find_entry(entries, station)
        assert entry is not None
        assert entry["version"] == "0.2.0"
        assert entry["tidal_epoch"] == "1983-2001"
        st = entry["defining_stations"][0]
        assert st["latitude"] == EXPECTED[station]["lat"]
        assert st["longitude"] == EXPECTED[station]["lon"]
        values = entry["datum_values_on_station_datum_m"]
        assert values["MLLW"] == EXPECTED[station]["mllw"]
        assert values["NAVD88"] == EXPECTED[station]["navd88"]
        # The full published datum set is recorded, not just MLLW.
        for name in ("MHHW", "MHW", "MTL", "MSL", "MLW"):
            assert isinstance(values[name], float)

    @pytest.mark.parametrize("station", sorted(EXPECTED))
    def test_navd88_separation_arithmetic(self, station):
        """Recompute the separation from the published sheet values."""
        entries = load_current_entries()
        entry = find_entry(entries, station)
        rel = require_sourced_relationship(entry, "NAVD88")
        values = entry["datum_values_on_station_datum_m"]
        recomputed = round(values["MLLW"] - values["NAVD88"], 3)
        assert rel["separation_m"] == recomputed
        assert rel["separation_m"] == EXPECTED[station]["separation"]
        # Sign convention: MLLW sits BELOW NAVD88 at all three stations.
        assert rel["separation_m"] < 0

    @pytest.mark.parametrize("station", sorted(EXPECTED))
    def test_verified_relationship_carries_source(self, station):
        entries = load_current_entries()
        entry = find_entry(entries, station)
        rel = require_sourced_relationship(entry, "NAVD88")
        assert rel["verification"] == "verified"
        assert "api.tidesandcurrents.noaa.gov" in rel["source"]
        assert station in rel["source"]
        assert rel["source_date"] is not None
        assert rel["retrieval_date"] == "2026-11-26"
        # CO-OPS publishes no uncertainty: null, never invented.
        assert rel["uncertainty_m"] is None


class TestEllipsoidStaysUnverified:
    @pytest.mark.parametrize("station", sorted(EXPECTED))
    def test_ellipsoid_relationship_unverified_with_blocker(self, station):
        entries = load_current_entries()
        entry = find_entry(entries, station)
        rels = {r["to_surface"]: r for r in entry["relationships"]}
        rel = rels["NAD83_ellipsoid"]
        assert rel["verification"] == "unverified"
        assert rel["separation_m"] is None
        assert rel["uncertainty_m"] is None
        # The blocker is named, not a bare "to be pulled".
        assert "VDatum" in rel["source"]
        assert "404" in rel["source"]

    @pytest.mark.parametrize("station", sorted(EXPECTED))
    def test_engine_refuses_ellipsoid_relationship(self, station):
        entries = load_current_entries()
        entry = find_entry(entries, station)
        with pytest.raises(UnsourcedSeparationError):
            require_sourced_relationship(entry, "NAD83_ellipsoid")

    def test_portsmouth_navd88_now_consumable(self):
        entries = load_current_entries()
        portsmouth = find_entry(entries, "8423898")
        rel = require_sourced_relationship(portsmouth, "NAVD88")
        assert rel["separation_m"] == -1.524
