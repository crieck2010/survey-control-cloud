import math

import pytest

from survey_control_cloud import transform, transform_horizontal

PORTSMOUTH = (-70.7425, 43.0703)


class TestKnownValues:
    def test_geographic_to_utm19n_lands_in_zone(self, portsmouth_point):
        result = transform_horizontal(portsmouth_point, 26919)
        # Portsmouth, NH in UTM 19N: easting ~355k, northing ~4.77M.
        assert 300_000 < result.point.x < 400_000
        assert 4_700_000 < result.point.y < 4_850_000

    def test_geographic_to_web_mercator(self, portsmouth_point):
        result = transform_horizontal(portsmouth_point, 3857)
        assert result.point.x < 0  # west longitude -> negative x
        assert result.point.y > 5_000_000


class TestRoundTrips:
    @pytest.mark.parametrize("target", [26919, 3857, 4326])
    def test_round_trip_within_tolerance(self, portsmouth_point, target):
        forward = transform_horizontal(portsmouth_point, target)
        back = transform_horizontal(forward.point, 4269)
        assert math.isclose(back.point.x, PORTSMOUTH[0], abs_tol=1e-8)
        assert math.isclose(back.point.y, PORTSMOUTH[1], abs_tol=1e-8)
        assert back.point.z == portsmouth_point.z

    def test_utm_round_trip_metre_precision(self, portsmouth_point):
        utm = transform_horizontal(portsmouth_point, "EPSG:26919").point
        back = transform_horizontal(utm, 4269).point
        again = transform_horizontal(back, 26919).point
        assert math.isclose(again.x, utm.x, abs_tol=1e-6)
        assert math.isclose(again.y, utm.y, abs_tol=1e-6)


class TestMetadataCarried:
    def test_epoch_datum_accuracy_point_id_carried(self, portsmouth_point):
        result = transform_horizontal(portsmouth_point, 26919)
        p = result.point
        assert p.epoch == portsmouth_point.epoch
        assert p.vertical_datum == portsmouth_point.vertical_datum
        assert p.accuracy == portsmouth_point.accuracy
        assert p.point_id == portsmouth_point.point_id

    def test_provenance_complete(self, portsmouth_point):
        result = transform_horizontal(portsmouth_point, 26919)
        prov = result.provenance
        assert prov.source["horizontal_crs_epsg"] == 4269
        assert prov.target["horizontal_crs_epsg"] == 26919
        for record in (prov.source, prov.target):
            assert record["vertical_datum"] == "NAVD88"
            assert record["epoch_decimal_year"] == 2010.0
            assert record["accuracy_horizontal_m"] == 0.02
        import survey_control_cloud

        assert prov.engine_version == survey_control_cloud.__version__
        assert prov.pyproj_version
        assert any("epoch carried" in op for op in prov.operations)

    def test_result_dict_is_complete(self, portsmouth_point):
        payload = transform_horizontal(portsmouth_point, 26919).to_dict()
        assert payload["point"]["horizontal_crs_epsg"] == 26919
        assert payload["provenance"]["source"]["horizontal_crs_epsg"] == 4269
        assert payload["provenance"]["separations_applied"] == []

    def test_combined_transform_no_vertical_change(self, portsmouth_point):
        result = transform(portsmouth_point, target_crs=26919)
        assert result.point.horizontal_crs == 26919
        assert result.point.vertical_datum == portsmouth_point.vertical_datum
