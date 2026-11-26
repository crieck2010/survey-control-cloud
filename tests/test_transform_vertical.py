import math

import pytest

from survey_control_cloud import (
    Accuracy,
    Coordinate,
    DatumMismatchError,
    DatumSeparation,
    MissingMetadataError,
    UnsourcedSeparationError,
    transform,
    transform_vertical,
    test_fixture_separation,
)


def ellipsoid_point(ellipsoid, z=30.0):
    return Coordinate(
        x=-70.7425,
        y=43.0703,
        z=z,
        horizontal_crs=4269,
        vertical_datum=ellipsoid,
        epoch=2010.0,
        accuracy=Accuracy(0.02, 0.03),
    )


class TestSourcedSeparationApplied:
    def test_fixture_separation_math(self, ellipsoid, navd88):
        # TEST FIXTURE value only: -30.0 m is arbitrary test data,
        # not a real Portsmouth geoid/tidal separation.
        point = ellipsoid_point(ellipsoid)
        sep = test_fixture_separation(ellipsoid, navd88, -30.0, uncertainty_m=0.04)
        result = transform_vertical(point, navd88, sep)
        assert result.point.z == 0.0
        assert result.point.vertical_datum == navd88
        applied = result.provenance.separations_applied
        assert len(applied) == 1
        assert applied[0]["verification"] == "test_fixture"
        assert "TEST FIXTURE" in applied[0]["source"]

    def test_vertical_accuracy_combines_uncertainty(self, ellipsoid, navd88):
        point = ellipsoid_point(ellipsoid)
        sep = test_fixture_separation(ellipsoid, navd88, -30.0, uncertainty_m=0.04)
        result = transform_vertical(point, navd88, sep)
        assert math.isclose(
            result.point.accuracy.vertical_m, math.hypot(0.03, 0.04)
        )

    def test_chained_leg_ellipsoid_to_navd88_to_tidal(
        self, ellipsoid, navd88, mllw_portsmouth
    ):
        # Both separations are TEST FIXTURES exercising the chain
        # ellipsoid -> orthometric -> tidal; neither is a real value.
        point = ellipsoid_point(ellipsoid)
        step1 = transform_vertical(
            point, navd88, test_fixture_separation(ellipsoid, navd88, -30.0)
        )
        step2 = transform_vertical(
            step1.point,
            mllw_portsmouth,
            test_fixture_separation(navd88, mllw_portsmouth, 1.25),
        )
        assert step2.point.z == 1.25
        assert step2.point.vertical_datum.label() == "MLLW @ CO-OPS 8423898"

    def test_same_datum_is_noop_without_separation(self, portsmouth_point, navd88):
        result = transform_vertical(portsmouth_point, navd88)
        assert result.point.z == portsmouth_point.z
        assert result.provenance.separations_applied == ()


class TestUnsourcedSeparationRefused:
    def test_no_separation_supplied(self, ellipsoid, navd88):
        with pytest.raises(UnsourcedSeparationError):
            transform_vertical(ellipsoid_point(ellipsoid), navd88)

    def test_unverified_seed_style_separation(self, ellipsoid, navd88):
        sep = DatumSeparation(
            from_datum=ellipsoid,
            to_datum=navd88,
            separation_m=None,
            source="NOAA VDatum (to be pulled at ingest)",
            verification="unverified",
        )
        with pytest.raises(UnsourcedSeparationError):
            transform_vertical(ellipsoid_point(ellipsoid), navd88, sep)

    def test_unverified_with_a_number_still_refused(self, ellipsoid, navd88):
        sep = DatumSeparation(
            from_datum=ellipsoid,
            to_datum=navd88,
            separation_m=-30.0,
            source="someone's blog",
            verification="unverified",
        )
        with pytest.raises(UnsourcedSeparationError):
            transform_vertical(ellipsoid_point(ellipsoid), navd88, sep)

    def test_sourced_without_source_name_refused(self, ellipsoid, navd88):
        sep = DatumSeparation(
            from_datum=ellipsoid,
            to_datum=navd88,
            separation_m=-30.0,
            source="",
            verification="sourced",
        )
        with pytest.raises(UnsourcedSeparationError):
            transform_vertical(ellipsoid_point(ellipsoid), navd88, sep)

    def test_wrong_endpoints_refused(self, ellipsoid, navd88, mllw_portsmouth):
        sep = test_fixture_separation(ellipsoid, mllw_portsmouth, -31.0)
        with pytest.raises(DatumMismatchError):
            transform_vertical(ellipsoid_point(ellipsoid), navd88, sep)

    def test_vertical_transform_requires_z(self, ellipsoid, navd88):
        point = Coordinate(
            x=-70.7425,
            y=43.0703,
            horizontal_crs=4269,
            vertical_datum=ellipsoid,
            epoch=2010.0,
            accuracy=0.02,
        )
        with pytest.raises(MissingMetadataError):
            transform_vertical(
                point, navd88, test_fixture_separation(ellipsoid, navd88, -30.0)
            )


class TestCombinedTransform:
    def test_horizontal_and_vertical_together(
        self, ellipsoid, navd88
    ):
        point = ellipsoid_point(ellipsoid)
        result = transform(
            point,
            target_crs=26919,
            target_vertical_datum=navd88,
            separation=test_fixture_separation(ellipsoid, navd88, -30.0),
        )
        assert result.point.horizontal_crs == 26919
        assert result.point.vertical_datum == navd88
        assert result.point.z == 0.0
        assert len(result.provenance.separations_applied) == 1
        assert result.provenance.source["vertical_datum"] == "NAD83_ellipsoid"
        assert result.provenance.target["vertical_datum"] == "NAVD88"
