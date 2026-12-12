# Mosaic of the seven cube tiles on the segmentation date of one year, with the bands
# B11, B8A and B02. One composite per year with low cloud cover was chosen for the
# segmentation (dates below). B11 and B8A (20 m) are resampled to the 10 m grid of B02.
#
# Usage: python SCRIPTS/02_mosaic/02_create_mosaic.py <year>
# Input: data/cube/<year>/
# Output: data/mosaics/mosaic_<date>.tif

import re
import sys
from pathlib import Path
import rioxarray
import xarray as xr
from rasterio.enums import Resampling
from rioxarray.merge import merge_arrays

SEGMENTATION_DATES = {
    2018: "2018-08-29", 2019: "2019-08-29", 2020: "2020-07-27", 2021: "2021-07-28",
    2022: "2022-08-13", 2023: "2023-08-29",
}

year = int(sys.argv[1])
date = SEGMENTATION_DATES[year]

source_dir = Path("data/cube") / str(year)
output_dir = Path("data/mosaics")
output_dir.mkdir(parents=True, exist_ok=True)

tiles = ["001014", "002015", "002014", "002013", "003013", "003015", "003014"]
bands = ["B11", "B8A", "B02"]
tiles_pattern = "|".join(tiles)

# files of each band on the segmentation date (files inside .sits folders are skipped)
files = {}
for b in bands:
    pattern = re.compile(rf"({tiles_pattern}).*_{b}_.*{date}")
    files[b] = [p for p in source_dir.rglob("*.tif") if pattern.search(p.name) and ".sits" not in p.parts]
    if not files[b]:
        sys.exit(f"No files for band {b} on {date} in {source_dir}")

mosaics = {}
datasets = [rioxarray.open_rasterio(f, masked=True) for f in files["B02"]]
mosaics["B02"] = merge_arrays(datasets)
for ds in datasets:
    ds.close()

for b in ["B11", "B8A"]:
    datasets = [rioxarray.open_rasterio(f, masked=True) for f in files[b]]
    merged = merge_arrays(datasets)
    for ds in datasets:
        ds.close()
    mosaics[b] = merged.rio.reproject_match(mosaics["B02"], resampling=Resampling.nearest)
    merged.close()

stack = xr.concat([mosaics[b] for b in bands], dim="band").assign_coords(band=bands)

out_path = output_dir / f"mosaic_{date.replace('-', '_')}.tif"
stack.rio.to_raster(out_path, tiled=True, compress="LZW", bigtiff="YES", windowed=True)

for m in mosaics.values():
    m.close()
stack.close()

print(f"Saved: {out_path}")
