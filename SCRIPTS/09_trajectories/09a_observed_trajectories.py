# Trajectory of each pixel from 2018 to 2024. The seven annual maps are stacked, pixels outside
# the study area or with no data in any year are left out, and each sequence of classes is
# coded with two digits per year, 2018 first (13131305010606 = FLO, FLO, FLO, DMF, AGPE, PA, PA).
# Trajectories are numbered by decreasing number of pixels. The maps are read in strips of rows,
# in two passes: the first counts the trajectories, the second writes the trajectory id of
# each pixel.
#
# Usage: python SCRIPTS/09_trajectories/09a_observed_trajectories.py
# Input: maps/lulc_2018.tif to maps/lulc_2024.tif, roi/study_area.shp
# Output: results/trajectories/observed_trajectories.csv and .xlsx, data/trajectory_id.tif

import os
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from rasterio.features import geometry_mask, geometry_window
from rasterio.windows import Window

YEARS = list(range(2018, 2025))
MAPS = [f"maps/lulc_{year}.tif" for year in YEARS]
ROI = "roi/study_area.shp"

out_dir = "results/trajectories"
out_raster = "data/trajectory_id.tif"
ROWS_PER_STRIP = 512

CLASSES = {1: "AGPE", 2: "AGUA", 3: "AL", 4: "DMC", 5: "DMF", 6: "PA", 7: "PH", 8: "PSI",
           9: "SE", 10: "URB", 11: "VSA", 12: "VSI", 13: "FLO", 14: "NFLO"}

# trajectory code: two digits per year, 2018 first (e.g. 13131313131301)
POWERS = np.array([100 ** (len(YEARS) - 1 - i) for i in range(len(YEARS))], dtype=np.uint64)

os.makedirs(out_dir, exist_ok=True)
os.makedirs(os.path.dirname(out_raster), exist_ok=True)

srcs = [rasterio.open(p) for p in MAPS]
ref = srcs[0]
for s in srcs[1:]:
    if s.shape != ref.shape or s.transform != ref.transform or s.crs != ref.crs:
        raise ValueError(f"{s.name} is not aligned with {ref.name}")

roi = gpd.read_file(ROI).to_crs(ref.crs)
shapes = list(roi.geometry)

# grid of the outputs: window of the study area in the maps
crop = geometry_window(ref, shapes)
crop = Window(int(crop.col_off), int(crop.row_off), int(crop.width), int(crop.height))
crop_transform = ref.window_transform(crop)
pixel_area_ha = abs(crop_transform.a * crop_transform.e) / 10000
valid_values = np.array(sorted(CLASSES), dtype=np.uint8)


def read_strip(row0, nrows):
    """Trajectory codes of a strip of rows and the mask of the pixels that enter the count."""
    win = Window(crop.col_off, crop.row_off + row0, crop.width, nrows)
    inside = geometry_mask(shapes, out_shape=(nrows, crop.width),
                           transform=ref.window_transform(win), invert=True)
    codes = np.zeros((nrows, crop.width), dtype=np.uint64)
    valid = inside.copy()
    for src, power in zip(srcs, POWERS):
        band = src.read(1, window=win)
        valid &= np.isin(band, valid_values)
        codes += band.astype(np.uint64) * power
    return codes, valid


# pass 1: count the pixels of each trajectory and keep the first pixel where it occurs
codes_all = np.array([], dtype=np.uint64)
counts_all = np.array([], dtype=np.int64)
rows_all = np.array([], dtype=np.int64)
cols_all = np.array([], dtype=np.int64)

for row0 in range(0, crop.height, ROWS_PER_STRIP):
    nrows = min(ROWS_PER_STRIP, crop.height - row0)
    codes, valid = read_strip(row0, nrows)
    flat = np.flatnonzero(valid)
    if flat.size == 0:
        continue
    u, first, cnt = np.unique(codes.ravel()[flat], return_index=True, return_counts=True)

    merged = np.concatenate([codes_all, u])
    codes_all, first_m, inv = np.unique(merged, return_index=True, return_inverse=True)
    counts = np.zeros(codes_all.size, dtype=np.int64)
    np.add.at(counts, inv, np.concatenate([counts_all, cnt]))
    rows_all = np.concatenate([rows_all, flat[first] // crop.width + row0])[first_m]
    cols_all = np.concatenate([cols_all, flat[first] % crop.width])[first_m]
    counts_all = counts
    print(f"rows {row0 + nrows}/{crop.height}: {codes_all.size} trajectories")

order = np.lexsort((codes_all, -counts_all))
traj_id = np.empty(codes_all.size, dtype=np.uint32)
traj_id[order] = np.arange(1, codes_all.size + 1, dtype=np.uint32)

digits = np.array([(codes_all // p) % 100 for p in POWERS]).T.astype(int)
xs, ys = rasterio.transform.xy(crop_transform, rows_all, cols_all)

table = pd.DataFrame({"trajectory_id": traj_id, "code": codes_all})
for i, year in enumerate(YEARS):
    table[f"class_{year}"] = digits[:, i]
table["trajectory"] = ["|".join(CLASSES[c] for c in row) for row in digits]
table["n_pixels"] = counts_all
table["area_ha"] = np.round(counts_all * pixel_area_ha, 2)
table["pct_area"] = np.round(100 * counts_all / counts_all.sum(), 6)
table["x_example"] = xs
table["y_example"] = ys
table["row_example"] = rows_all
table["col_example"] = cols_all
table = table.sort_values("trajectory_id").reset_index(drop=True)

table.to_csv(os.path.join(out_dir, "observed_trajectories.csv"), index=False)
table.to_excel(os.path.join(out_dir, "observed_trajectories.xlsx"), index=False,
               sheet_name="trajectories")
print(f"{len(table)} trajectories, {counts_all.sum()} pixels")

# pass 2: raster with the trajectory id of each pixel (0 outside the study area)
profile = ref.profile.copy()
profile.update(driver="GTiff", width=crop.width, height=crop.height, transform=crop_transform,
               dtype="uint32", nodata=0, count=1, compress="lzw", tiled=True,
               blockxsize=512, blockysize=512, BIGTIFF="IF_SAFER")

with rasterio.open(out_raster, "w", **profile) as dst:
    for row0 in range(0, crop.height, ROWS_PER_STRIP):
        nrows = min(ROWS_PER_STRIP, crop.height - row0)
        codes, valid = read_strip(row0, nrows)
        ids = np.zeros((nrows, crop.width), dtype=np.uint32)
        ids[valid] = traj_id[np.searchsorted(codes_all, codes[valid])]
        dst.write(ids, 1, window=Window(0, row0, crop.width, nrows))

for s in srcs:
    s.close()
print(f"Saved: {out_raster}")
