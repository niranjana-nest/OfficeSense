
import json
from itertools import combinations
from pathlib import Path

from shapely.geometry import Polygon

config_path = Path("configs/zones/test-camera-01.json")

with config_path.open(encoding="utf-8") as file:
    config = json.load(file)

seats = [
    item for item in config["polygons"]
    if item.get("type") == "seat"
]

print("Checking pairwise seat overlaps...\n")

overlaps_found = False

for first, second in combinations(seats, 2):
    polygon_a = Polygon(first["coordinates"])
    polygon_b = Polygon(second["coordinates"])

    intersection = polygon_a.intersection(polygon_b)

    if intersection.area > 0:
        overlaps_found = True
        print(
            f"{first['id']} and {second['id']}: "
            f"{intersection.area:.2f} square pixels"
        )

if not overlaps_found:
    print("No polygon overlaps detected.")
