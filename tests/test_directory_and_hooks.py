import pytest

from survey_control_cloud import (
    UnsourcedSeparationError,
    check_for_updates,
    check_license_key,
    find_entry,
    load_entries,
    require_sourced_relationship,
)


class TestDirectorySeed:
    def test_seed_loads_three_entries(self):
        entries = load_entries()
        assert len(entries) == 3

    @pytest.mark.parametrize(
        "station", ["8423898", "8418150", "8443970"]
    )
    def test_seed_stations_present(self, station):
        entries = load_entries()
        assert find_entry(entries, station) is not None

    def test_seed_values_all_unverified_and_null(self):
        for entry in load_entries():
            for rel in entry["relationships"]:
                assert rel["verification"] == "unverified"
                assert rel["separation_m"] is None

    def test_unverified_relationship_cannot_be_consumed(self):
        entries = load_entries()
        portsmouth = find_entry(entries, "8423898")
        with pytest.raises(UnsourcedSeparationError):
            require_sourced_relationship(portsmouth, "NAVD88")


class TestHooksAreStubs:
    def test_license_hook_noop(self):
        assert check_license_key() is True
        assert check_license_key("anything") is True

    def test_update_hook_noop(self):
        assert check_for_updates() is None
        assert check_for_updates("0.1.0") is None


class TestEnginePurity:
    def test_no_ui_or_cloud_imports_in_engine(self):
        import pathlib

        import survey_control_cloud

        package_dir = pathlib.Path(survey_control_cloud.__file__).parent
        banned = ("boto3", "tkinter", "flask", "fastapi", "streamlit", "aws")
        for module in package_dir.glob("*.py"):
            text = module.read_text(encoding="utf-8")
            for word in banned:
                assert f"import {word}" not in text, f"{module.name}: {word}"
