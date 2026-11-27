import pytest

from officesense.spatial.zone_mapper import get_detection_position, point_in_polygon


@pytest.fixture
def square():
    return [
        (100, 100),
        (400, 100),
        (400, 300),
        (100, 300)
    ]


def test_point_inside_polygon(square):
    assert point_in_polygon((250, 200), square) is True


def test_point_outside_polygon(square):
    assert point_in_polygon((500, 200), square) is False


def test_point_on_boundary(square):
    assert point_in_polygon((100, 200), square) is True


def test_polygon_with_less_than_three_vertices():
    with pytest.raises(ValueError):
        point_in_polygon((10, 10), [(0, 0), (10, 0)])


def test_invalid_polygon():
    polygon = [
        (0, 0),
        (100, 100),
        (0, 100),
        (100, 0)
    ]

    with pytest.raises(ValueError):
        point_in_polygon((50, 50), polygon)



def test_get_detection_position():
    detection = {
        "bbox": [100, 50, 200, 250],
        "conf": 0.91,
        "track_id": 1
    }

    assert get_detection_position(detection) == (150, 250)


def test_missing_bbox():
    detection = {"conf": 0.91}

    with pytest.raises(ValueError):
        get_detection_position(detection)


def test_invalid_bbox():
    detection = {"bbox": [200, 50, 100, 250]}

    with pytest.raises(ValueError):
        get_detection_position(detection)
