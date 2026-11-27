
import json

import pytest

from officesense.spatial.config_loader import load_camera_config


def create_config(tmp_path, camera_id="camera-01"):
    config = {
        "camera_id": camera_id,
        "image_width": 768,
        "image_height": 432,
        "polygons": [
            {
                "id": "office",
                "name": "Office",
                "type": "zone",
                "coordinates": [
                    [0, 0],
                    [300, 0],
                    [300, 300],
                    [0, 300],
                ],
            }
        ],
    }

    config_path = tmp_path / f"{camera_id}.json"
    config_path.write_text(json.dumps(config), encoding="utf-8")

    return config


def test_load_valid_camera_config(tmp_path):
    create_config(tmp_path)

    result = load_camera_config("camera-01", tmp_path)

    assert result["camera_id"] == "camera-01"
    assert len(result["polygons"]) == 1


def test_missing_camera_config(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_camera_config("camera-01", tmp_path)


def test_camera_id_mismatch(tmp_path):
    create_config(tmp_path, "camera-01")

    config_path = tmp_path / "camera-01.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    config["camera_id"] = "camera-02"
    config_path.write_text(json.dumps(config), encoding="utf-8")

    with pytest.raises(ValueError, match="Camera ID mismatch"):
        load_camera_config("camera-01", tmp_path)


def test_invalid_polygon_config(tmp_path):
    config = create_config(tmp_path)

    config["polygons"][0]["coordinates"] = [
        [0, 0],
        [100, 100],
        [200, 200],
    ]

    config_path = tmp_path / "camera-01.json"
    config_path.write_text(json.dumps(config), encoding="utf-8")

    with pytest.raises(ValueError, match="Invalid polygon"):
        load_camera_config("camera-01", tmp_path)
