# PRODES masks on the mosaic of one year. Pixels of PRODES non-forest (code 3) become NFLO (14)
# whatever their class; pixels of PRODES forest of the year (code 1) become FLO (13) where the
# classifier gave VSA (11) or VSI (12). The other pixels keep their class.
#
# Usage: python SCRIPTS/06_classification/06c_prodes_mask.py <year>
# Input: data/classification/mosaics/lulc_<year>.tif, prodes/prodes_forest_<year>.tif,
#        prodes/prodes_nonforest.tif
# Output: data/classification/final_maps/lulc_<year>.tif (the maps/lulc_<year>.tif of Zenodo)

import os
import sys
import rioxarray
import numpy as np

year = int(sys.argv[1])
if year not in range(2018, 2024):
    sys.exit("year must be 2018 to 2023")

mosaic_path = os.path.join("data/classification/mosaics", f"lulc_{year}.tif")
masks_dir   = "prodes"
output_dir  = "data/classification/final_maps"
os.makedirs(output_dir, exist_ok=True)

if not os.path.exists(mosaic_path):
    sys.exit(f"Mosaic not found: {mosaic_path}")

forest_mask_raw    = rioxarray.open_rasterio(os.path.join(masks_dir, f"prodes_forest_{year}.tif"), masked=False)
nonforest_mask_raw = rioxarray.open_rasterio(os.path.join(masks_dir, "prodes_nonforest.tif"), masked=False)

mosaic = rioxarray.open_rasterio(mosaic_path, masked=False)

# PRODES masks cropped to the mosaic and resampled to its grid (nearest neighbour)
min_x, min_y, max_x, max_y = mosaic.rio.bounds()
forest_mask_crop    = forest_mask_raw.rio.clip_box(min_x, min_y, max_x, max_y, crs=mosaic.rio.crs)
nonforest_mask_crop = nonforest_mask_raw.rio.clip_box(min_x, min_y, max_x, max_y, crs=mosaic.rio.crs)

forest_res    = forest_mask_crop.rio.reproject_match(mosaic, resampling=0)
nonforest_res = nonforest_mask_crop.rio.reproject_match(mosaic, resampling=0)

is_secondary_veg = (mosaic.values == 11) | (mosaic.values == 12)

final_values = np.where(
    nonforest_res.values == 3, 14,
    np.where(is_secondary_veg & (forest_res.values == 1), 13, mosaic.values)
)

# 255 is the no data value of the sits output
final_mosaic = mosaic.copy(data=final_values).astype(np.uint8)
final_mosaic.rio.write_nodata(255, inplace=True)

out_path = os.path.join(output_dir, f"lulc_{year}.tif")
final_mosaic.rio.to_raster(
    out_path,
    dtype="uint8",
    compress="lzw",
    tiled=True,
    windowed=True
)

mosaic.close()
forest_res.close()
nonforest_res.close()
forest_mask_raw.close()
nonforest_mask_raw.close()

print(f"Saved: {out_path}")
