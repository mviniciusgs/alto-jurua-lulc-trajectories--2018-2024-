# Transition matrices of the periods 2018-2021, 2021-2024 and 2018-2024. Each matrix crosses
# the maps of the first (rows) and last (columns) year pixel by pixel; no data (0, 255) is left
# out. Pixel counts are written for the 14 classes; area (ha) and % of the area of the class in
# the first year (rows sum to 100) for 13 classes, without NFLO, which does not change.
#
# Usage: python SCRIPTS/08_transitions/08_transition_matrices.py
# Input: maps/lulc_<year>.tif
# Output: results/transitions/transition_pixels_<y0>_<y1>.csv, transition_area_ha_<y0>_<y1>.csv,
#         transition_percent_<y0>_<y1>.csv

import os
import numpy as np
import pandas as pd
import rasterio
from rasterio.windows import Window

PERIODS = [(2018, 2021), (2021, 2024), (2018, 2024)]
CLASSES = ["AGPE", "AGUA", "AL", "DMC", "DMF", "PA", "PH", "PSI", "SE", "URB", "VSA", "VSI",
           "FLO", "NFLO"]                                  # raster codes 1-14
NO_NFLO = CLASSES[:13]
ROWS_PER_BLOCK = 2048

out_dir = "results/transitions"
os.makedirs(out_dir, exist_ok=True)


def crosstab(y0, y1):
    # pixel counts, rows = classes of y0, columns = classes of y1 (codes 1-14)
    with rasterio.open(f"maps/lulc_{y0}.tif") as r0, rasterio.open(f"maps/lulc_{y1}.tif") as r1:
        if r0.shape != r1.shape or r0.transform != r1.transform:
            raise ValueError(f"maps of {y0} and {y1} are not aligned")
        pixel_ha = abs(r0.transform.a * r0.transform.e) / 10000
        counts = np.zeros(256 * 256, dtype=np.int64)
        h, w = r0.shape
        for i in range(0, h, ROWS_PER_BLOCK):
            win = Window(0, i, w, min(ROWS_PER_BLOCK, h - i))
            a = r0.read(1, window=win).astype(np.int32)
            b = r1.read(1, window=win).astype(np.int32)
            counts += np.bincount((a * 256 + b).ravel(), minlength=256 * 256)
    return counts.reshape(256, 256)[1:15, 1:15], pixel_ha


for y0, y1 in PERIODS:
    counts, pixel_ha = crosstab(y0, y1)
    tag = f"{y0}_{y1}"

    pd.DataFrame(counts, index=CLASSES, columns=CLASSES).to_csv(
        os.path.join(out_dir, f"transition_pixels_{tag}.csv"))

    m = counts[:13, :13]
    area = pd.DataFrame(m * pixel_ha, index=NO_NFLO, columns=NO_NFLO)
    pct = pd.DataFrame(m / m.sum(1, keepdims=True) * 100, index=NO_NFLO, columns=NO_NFLO)
    area.round(2).to_csv(os.path.join(out_dir, f"transition_area_ha_{tag}.csv"))
    pct.round(2).to_csv(os.path.join(out_dir, f"transition_percent_{tag}.csv"))

    persistence = pd.Series(np.diag(pct.to_numpy()), index=NO_NFLO).round(2)
    print(f"{y0}-{y1}: persistence (%)\n{persistence.to_string()}\n")

print(f"Saved: {out_dir}")
