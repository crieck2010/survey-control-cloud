import pytest

from survey_control_cloud import MissingMetadataError, VerticalDatum


class TestStandardDatums:
    def test_navd88(self):
        d = VerticalDatum.navd88()
        assert d.name == "NAVD88" and d.kind == "orthometric"
        assert d.epsg_code == 5703 and d.has_epsg_code

    def test_ellipsoid(self):
        d = VerticalDatum.nad83_ellipsoid()
        assert d.kind == "ellipsoid" and d.has_epsg_code


class TestTidalDatums:
    def test_mllw_portsmouth(self, mllw_portsmouth):
        d = mllw_portsmouth
        assert d.is_tidal and d.name == "MLLW"
        assert d.station_id == "8423898"
        assert d.epsg_code is None and not d.has_epsg_code
        assert d.label() == "MLLW @ CO-OPS 8423898"

    @pytest.mark.parametrize("name", ["MLLW", "MLW", "MHW", "MHHW", "MSL"])
    def test_all_tidal_names(self, name):
        assert VerticalDatum.tidal(name, "8423898").name == name

    def test_tidal_requires_station(self):
        with pytest.raises(MissingMetadataError):
            VerticalDatum.tidal("MLLW", "")

    def test_tidal_rejects_fake_epsg(self):
        with pytest.raises(ValueError):
            VerticalDatum(
                name="MLLW", kind="tidal", epsg_code=9999, station_id="8423898"
            )

    def test_unknown_tidal_name_rejected(self):
        with pytest.raises(ValueError):
            VerticalDatum.tidal("MEAN_SEA_WHATEVER", "8423898")

    def test_tidal_epoch_carried(self):
        d = VerticalDatum.tidal("MLLW", "8423898", tidal_epoch="1983-2001")
        assert d.tidal_epoch == "1983-2001"

    def test_datums_are_hashable_and_comparable(self, mllw_portsmouth):
        same = VerticalDatum.tidal(
            "MLLW", "8423898", "Fort Point, Portsmouth Harbor, NH"
        )
        assert same == mllw_portsmouth
        assert len({mllw_portsmouth, same, VerticalDatum.navd88()}) == 2
