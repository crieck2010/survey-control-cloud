import pytest

from survey_control_cloud import (
    Accuracy,
    Coordinate,
    CoordinateEpoch,
    MissingMetadataError,
    VerticalDatum,
    parse_crs,
)


def make(**overrides):
    kwargs = dict(
        x=-70.7425,
        y=43.0703,
        z=1.0,
        horizontal_crs=4269,
        vertical_datum=VerticalDatum.navd88(),
        epoch=2010.0,
        accuracy=0.02,
    )
    kwargs.update(overrides)
    return Coordinate(**kwargs)


class TestMissingMetadataFailsLoud:
    @pytest.mark.parametrize(
        "field", ["horizontal_crs", "vertical_datum", "epoch", "accuracy"]
    )
    def test_each_required_field(self, field):
        with pytest.raises(MissingMetadataError):
            make(**{field: None})

    def test_epoch_object_required(self):
        with pytest.raises(MissingMetadataError):
            CoordinateEpoch.of(None)

    def test_accuracy_object_required(self):
        with pytest.raises(MissingMetadataError):
            Accuracy.of(None)

    def test_missing_datum_name(self):
        with pytest.raises(MissingMetadataError):
            VerticalDatum(name="", kind="orthometric")

    def test_nonfinite_coordinates_rejected(self):
        with pytest.raises(ValueError):
            make(x=float("nan"))
        with pytest.raises(ValueError):
            make(z=float("inf"))


class TestEpochValidation:
    def test_decimal_year_stored(self):
        assert make(epoch=2024.37).epoch.decimal_year == 2024.37

    @pytest.mark.parametrize("bad", [1800.0, 2200.0, float("nan")])
    def test_out_of_range_epoch_rejected(self, bad):
        with pytest.raises(ValueError):
            CoordinateEpoch(bad)


class TestAccuracyValidation:
    @pytest.mark.parametrize("bad", [0.0, -1.0])
    def test_nonpositive_accuracy_rejected(self, bad):
        with pytest.raises(ValueError):
            Accuracy(bad)

    def test_scalar_accuracy_becomes_horizontal(self):
        assert make(accuracy=0.5).accuracy.horizontal_m == 0.5


class TestCrsParsing:
    @pytest.mark.parametrize(
        "given,expected",
        [
            (4269, 4269),
            ("EPSG:26919", 26919),
            ("NAD83_UTM_19N", 26919),
            ("UTM_19N", 26919),
            ("WEB_MERCATOR", 3857),
        ],
    )
    def test_known_forms(self, given, expected):
        assert parse_crs(given) == expected

    def test_unknown_name_fails(self):
        with pytest.raises(ValueError):
            parse_crs("SOME_MADE_UP_CRS")

    def test_none_fails(self):
        with pytest.raises(MissingMetadataError):
            parse_crs(None)

    def test_pyproj_crs_object(self):
        from pyproj import CRS

        assert parse_crs(CRS.from_epsg(26919)) == 26919
