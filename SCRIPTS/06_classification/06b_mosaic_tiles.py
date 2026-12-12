# Mosaic of the classified tiles of one year (output of 06a) in a single raster.
#
# Usage: python SCRIPTS/06_classification/06b_mosaic_tiles.py <year>
# Input: data/classification/<year>/*class*.tif
# Output: data/classification/mosaics/lulc_<year>.tif

import contextlib
import sys
from pathlib import Path
import rasterio
from rasterio.merge import merge

year = int(sys.argv[1])
if year not in range(2018, 2024):
    sys.exit("year must be 2018 to 2023")

class_dir = Path("data/classification") / str(year)
output_dir = Path("data/classification/mosaics")
output_dir.mkdir(parents=True, exist_ok=True)

class_files = list(class_dir.glob("*class*.tif"))
if not class_files:
    sys.exit(f"No 'class*.tif' file in {class_dir}")

print(f"{class_dir}: {len(class_files)} files")

out_path = output_dir / f"lulc_{year}.tif"

with contextlib.ExitStack() as stack:
    datasets = [stack.enter_context(rasterio.open(f)) for f in class_files]
    mosaic, out_transform = merge(datasets)
    out_meta = datasets[0].meta.copy()

out_meta.update({
    "driver": "GTiff",
    "height": mosaic.shape[1],
    "width": mosaic.shape[2],
    "transform": out_transform
})

with rasterio.open(out_path, "w", **out_meta) as dest:
    dest.write(mosaic)

print(f"Saved: {out_path}")
