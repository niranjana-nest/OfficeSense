
import json
from pathlib import Path

from shapely.geometry import Polygon

from officesense.spatial.zone_mapper import point_in_polygon

# Load the saved camera configuration
config_path = Path("configs/zones/test-camera-01.json")

with config_path.open("r", encoding="utf-8") as file:
    config = json.load(file)

# Get the office zone
zone = config["polygons"][0]
coordinates = zone["coordinates"]

# Construct a Shapely polygon
polygon = Polygon(coordinates)

print("Camera:", config["camera_id"])
print("Zone:", zone["name"])
print("Polygon valid:", polygon.is_valid)

# Generate a point guaranteed to be inside the polygon
inside_point = polygon.representative_point()
inside_coordinates = (inside_point.x, inside_point.y)

# Choose a point outside the office zone
outside_coordinates = (700, 400)

print("\nTesting point inside zone:")
print("Coordinates:", inside_coordinates)
print("Inside:", point_in_polygon(inside_coordinates, coordinates))

print("\nTesting point outside zone:")
print("Coordinates:", outside_coordinates)
print("Inside:", point_in_polygon(outside_coordinates, coordinates))
