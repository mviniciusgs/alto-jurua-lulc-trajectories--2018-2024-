# Landscape metrics of the Region Growing segments of one year: AREA (ha), PERIM (km) and
# SHAPE (P / (4 * sqrt(A)), P in m and A in m2). Each metric is rasterized on the 10 m grid of
# each cube tile and copied to every 16-day date of the year, so that sits reads it as a band
# of the cube. The metrics do not change within the year.
#
# Usage: python SCRIPTS/04_metrics/04_landscape_metrics.py <year>
# Input: segmentation/segmentation_region_growing_<year>.gpkg, data/cube/<year>/ (grid and dates)
# Output: data/metrics/<year>/SENTINEL-2_MSI_<tile>_<metric>_<date>.tif

import os
import re
import sys
import shutil
from pathlib import Path
import geopandas as gpd
import numpy as np
import rasterio
from rasterio import features

year = int(sys.argv[1])
if year not in range(2018, 2024):
    sys.exit("year must be 2018 to 2023")

reference_dir = Path("data/cube") / str(year)
path_gpkg = f"segmentation/segmentation_region_growing_{year}.gpkg"
out_dir = os.path.join("data/metrics", str(year))
os.makedirs(out_dir, exist_ok=True)

tiles = ["001014", "002015", "002014", "002013", "003013", "003015", "003014"]
target_metrics = ["AREA", "PERIM", "SHAPE"]
sat, sen = "SENTINEL-2", "MSI"

# the B02 files of the cube give the grid of each tile and the 16-day dates of the year
b02_pattern = re.compile(rf"{sat}_{sen}_(\d{{6}})_B02_({year}-\d{{2}}-\d{{2}})\.tif$")
b02_files = {}
for p in reference_dir.rglob("*_B02_*.tif"):
    m = b02_pattern.search(p.name)
    if m and ".sits" not in p.parts:
        b02_files.setdefault(m.group(1), {})[m.group(2)] = p

dates_16d = sorted({d for files in b02_files.values() for d in files})
if not dates_16d:
    sys.exit(f"No B02 files for {year} in {reference_dir}")


def compute_metrics(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    perimeter_m = gdf.geometry.length
    gdf['AREA'] = gdf.geometry.area / 10000                          # ha
    gdf['PERIM'] = perimeter_m / 1000                                # km
    gdf['SHAPE'] = perimeter_m / (4 * np.sqrt(gdf.geometry.area))    # 1 for a square
    return gdf


gdf = gpd.read_file(path_gpkg)
gdf = compute_metrics(gdf)
print(f"{year}: {len(gdf)} polygons, {len(dates_16d)} dates")

for tile_id in tiles:
    if tile_id not in b02_files:
        print(f"Warning: tile {tile_id} not found in {reference_dir}")
        continue

    print(f"Tile {tile_id}")

    ref_path = b02_files[tile_id][min(b02_files[tile_id])]
    with rasterio.open(ref_path) as src:
        meta = src.meta.copy()
        out_transform = src.transform
        out_shape = src.shape
        meta.update(dtype=rasterio.float32, count=1, compress="lzw", tiled=True)

    for metric in target_metrics:
        shapes = (
            (geom, value) for geom, value in zip(gdf.geometry, gdf[metric])
        )

        burned = features.rasterize(
            shapes=shapes,
            out_shape=out_shape,
            transform=out_transform,
            fill=0,
            all_touched=False,
            dtype=rasterio.float32,
        )

        # written once, then copied to the other dates
        base_path = os.path.join(out_dir, f"{sat}_{sen}_{tile_id}_{metric}_{dates_16d[0]}.tif")

        with rasterio.open(base_path, "w", **meta) as dst:
            dst.write(burned, 1)

        for date in dates_16d[1:]:
            shutil.copyfile(base_path, os.path.join(out_dir, f"{sat}_{sen}_{tile_id}_{metric}_{date}.tif"))

        del burned

print(f"Saved: {out_dir}")
