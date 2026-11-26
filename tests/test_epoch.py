import pytest

from survey_control_cloud import (
    EpochMismatchError,
    transform,
    transform_horizontal,
    transform_vertical,
    test_fixture_separation,
)


class TestEpochHandling:
    def test_epoch_carried_through_horizontal(self, portsmouth_point):
        result = transform_horizontal(portsmouth_point, 3857)
        assert result.point.epoch.decimal_year == 2010.0

    def test_same_epoch_explicitly_accepted(self, portsmouth_point):
        result = transform_horizontal(portsmouth_point, 3857, target_epoch=2010.0)
        assert result.point.epoch.decimal_year == 2010.0

    def test_mismatched_epoch_fails_loud(self, portsmouth_point):
        with pytest.raises(EpochMismatchError):
            transform_horizontal(portsmouth_point, 3857, target_epoch=2024.0)

    def test_mismatched_epoch_fails_in_combined(self, portsmouth_point):
        with pytest.raises(EpochMismatchError):
            transform(portsmouth_point, target_crs=26919, target_epoch=2000.0)

    def test_epoch_carried_through_vertical(
        self, portsmouth_point, ellipsoid, navd88
    ):
        point = portsmouth_point.__class__(
            x=portsmouth_point.x,
            y=portsmouth_point.y,
            z=30.0,
            horizontal_crs=4269,
            vertical_datum=ellipsoid,
            epoch=portsmouth_point.epoch,
            accuracy=portsmouth_point.accuracy,
        )
        sep = test_fixture_separation(ellipsoid, navd88, -30.0)
        result = transform_vertical(point, navd88, sep)
        assert result.point.epoch.decimal_year == 2010.0
