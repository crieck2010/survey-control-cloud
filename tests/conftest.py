import sys
from pathlib import Path

import pytest

# Pipelines live at the repo root (outside the engine package); make
# them importable in tests without installing anything extra.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from survey_control_cloud import (
    Accuracy,
    Coordinate,
    CoordinateEpoch,
    VerticalDatum,
)

# Portsmouth Harbor, NH -- approximate harbour entrance, used only as
# test coordinates (a place, not a datum value).
PORTSMOUTH_LON = -70.7425
PORTSMOUTH_LAT = 43.0703


@pytest.fixture
def navd88():
    return VerticalDatum.navd88()


@pytest.fixture
def ellipsoid():
    return VerticalDatum.nad83_ellipsoid()


@pytest.fixture
def mllw_portsmouth():
    return VerticalDatum.tidal(
        "MLLW", "8423898", "Fort Point, Portsmouth Harbor, NH"
    )


@pytest.fixture
def portsmouth_point(navd88):
    return Coordinate(
        x=PORTSMOUTH_LON,
        y=PORTSMOUTH_LAT,
        z=12.34,
        horizontal_crs=4269,
        vertical_datum=navd88,
        epoch=CoordinateEpoch(2010.0),
        accuracy=Accuracy(0.02, 0.03),
        point_id="TEST-PORTSMOUTH-1",
    )
