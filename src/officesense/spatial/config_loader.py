import json
from pathlib import Path

from shapely.geometry import Polygon


def load_camera_config(camera_id, config_dir="configs/zones"):
    """
    Load and validate the spatial configuration for a camera.

    Args:
        camera_id: Unique camera identifier.
        config_dir: Directory containing camera JSON files.

    Returns:
        Validated camera configuration dictionary.
    """
    config_path = Path(config_dir) / f"{camera_id}.json"

    if not config_path.is_file():
        raise FileNotFoundError(
            f"Configuration not found for camera: {camera_id}"
        )

    with config_path.open("r", encoding="utf-8") as file:
        config = json.load(file)

    if config.get("camera_id") != camera_id:
        raise ValueError(
            f"Camera ID mismatch in configuration: {config_path}"
        )

    if not isinstance(config.get("polygons"), list):
        raise ValueError("Configuration must contain a polygons list.")

    for polygon_data in config["polygons"]:
        if not all(
            key in polygon_data
            for key in ("id", "name", "type", "coordinates")
        ):
            raise ValueError("Polygon configuration is missing required fields.")

        polygon = Polygon(polygon_data["coordinates"])

        if not polygon.is_valid or polygon.is_empty:
            raise ValueError(
                f"Invalid polygon geometry: {polygon_data['id']}"
            )

    return config
