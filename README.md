# Land use and land cover trajectories in the Alto Juruá, 2018-2024

Code of the annual land use and land cover (LULC) maps of the Alto Juruá (Acre and Amazonas, Brazil) from 2018 to 2024 and of the analysis of their transitions and pixel trajectories. The 2018-2023 maps were made with Sentinel-2 16-day composites of the Brazil Data Cube, landscape metrics of a Region Growing segmentation and one Random Forest model per year. The 2024 map comes from a previous study (Zenodo record 10.5281/zenodo.24203623), where its classification and validation are described; here it is only used in the transitions and trajectories.

The data (study area, samples, segmentations, models and maps) are in the Zenodo record of this repository.

## Setup

1. Clone this repository.
2. Download the zip archives of the Zenodo record (`roi`, `samples`, `maps`, `prodes`, `segmentation`, `models` and `trajectories`) and extract them in the root of the repository.
3. Run every script from the root of the repository. Intermediate files go to `data/` and tables and figures to `results/`; both folders are ignored by git.

Steps 07 to 09 only need the Zenodo data, and `trajectories/` holds their published outputs (trajectory tables, rule summary and rules figure). Steps 01 to 06 rebuild the maps and need access to the Brazil Data Cube and GRASS GIS.

## Requirements

- R 4.4.1 with `sits` 1.5.2, `sf` 1.1.0, `terra` 1.9.11, `dplyr` 1.2.1, `tidyr`, `readr` 2.1.5, `tibble` 3.3.1 and `randomForest` 4.7.1.2.
- Python 3.14 with the packages of `requirements.txt` (`pip install -r requirements.txt`).
- GRASS GIS in a conda environment named `grass_obia` (script 03).

## Workflow

![Workflow](docs/pipeline_flowchart.png)

### Annual maps (one run per year, `<year>` = 2018 to 2023)

| Script | What it does | Output |
|---|---|---|
| `SCRIPTS/01_cube/01_create_cube.R` | Sentinel-2 cube of the year (BDC, 23 16-day composites) with NDVI, EVI, NBR and the forest, soil and shade fractions of a linear spectral mixture model | `data/cube/<year>/` |
| `SCRIPTS/02_mosaic/02_create_mosaic.py` | Mosaic of B11, B8A and B02 on one low-cloud date of the year | `data/mosaics/mosaic_<date>.tif` |
| `SCRIPTS/03_segmentation/03_region_growing.py` | Region Growing segmentation (GRASS `i.segment`, threshold 0.7, minimum size 20 pixels) | `segmentation/segmentation_region_growing_<year>.gpkg` |
| `SCRIPTS/04_metrics/04_landscape_metrics.py` | AREA, PERIM and SHAPE of each segment, rasterized to the 10 m grid | `data/metrics/<year>/` |
| `SCRIPTS/05_merge/05_merge_metrics.R` | Metrics added to the cube: 19 variables x 23 composites | `data/cube/<year>/cube_segmentation_metrics.rds` |
| `SCRIPTS/06_classification/06a_classify.R` | Random Forest (200 trees, seed 146) trained on the 1,920 samples of the year and Bayesian smoothing (13 x 13 window, smoothness 20) | `data/classification/<year>/` |
| `SCRIPTS/06_classification/06b_mosaic_tiles.py` | Mosaic of the classified tiles | `data/classification/mosaics/lulc_<year>.tif` |
| `SCRIPTS/06_classification/06c_prodes_mask.py` | PRODES masks (`prodes/`): FLO over VSA and VSI in PRODES forest of the year, NFLO over PRODES non-forest | `data/classification/final_maps/lulc_<year>.tif` |

Segmentation dates: 2018-08-29, 2019-08-29, 2020-07-27, 2021-07-28, 2022-08-13 and 2023-08-29.

### Accuracy of the 2018-2023 maps (`SCRIPTS/07_accuracy/`)

| Script | What it does | Output |
|---|---|---|
| `07a_sample_points.R <year> [border_px]` | Stratified random sample on the map classes, FLO and NFLO excluded (Olofsson et al., 2014; seed 42), away from class borders | `results/validation/validation_points_sampled_<year>.gpkg` |
| `07b_extract_map_class.R <year>` | Class of the map at the reviewed points | `results/validation/validation_points_maps_<year>.gpkg` |
| `07c_accuracy_olofsson.R <year>` | Stratified estimator of Olofsson et al. (2014): overall, user's and producer's accuracy with 95% confidence intervals | `results/accuracy/accuracy_olofsson_<year>.csv` and confusion matrices |

The points were reviewed by visual interpretation with the classification key. The reviewed points and the class of the map at the points are in the Zenodo archive (`samples/`), so 07c runs without the earlier steps.

### Transitions and trajectories (2018-2024)

| Script | What it does | Output |
|---|---|---|
| `SCRIPTS/08_transitions/08_transition_matrices.py` | Transition matrices of 2018-2021, 2021-2024 and 2018-2024 | `results/transitions/` |
| `SCRIPTS/09_trajectories/09a_observed_trajectories.py` | Seven-year class sequence of each pixel of the study area and pixel count of each sequence | `results/trajectories/observed_trajectories.csv`, `data/trajectory_id.tif` |
| `SCRIPTS/09_trajectories/09b_classify_trajectories.py` | Class of each sequence by ordered rules on persistence, origin of the pixel and class of 2024, mapped by a lookup table | `results/trajectories/classified_trajectories.csv`, `class_summary.csv`, `rule_summary.csv`, `trajectory_classes.tif` |
| `SCRIPTS/09_trajectories/09c_rules_figure.py` | Figure of the rules | `docs/trajectory_rules.png` |

A trajectory is coded with two digits per year, 2018 first: `13131305010606` is FLO from 2018 to 2020, DMF in 2021, AGPE in 2022 and PA in 2023 and 2024. Pixels with no data in any year are left out. The rule that gave the class of each trajectory is in the column `rule` of `classified_trajectories.csv`.

## Classes

Annual maps: 1 AGPE (small-scale agriculture), 2 AGUA (water), 3 AL (seasonally flooded areas), 4 DMC (clear-cut deforestation), 5 DMF (fire-driven deforestation), 6 PA (shrubby pasture), 7 PH (herbaceous pasture), 8 PSI (fish ponds), 9 SE (bare soil), 10 URB (urban area), 11 VSA (advanced secondary vegetation), 12 VSI (early secondary vegetation), 13 FLO (forest, PRODES), 14 NFLO (non-forest, PRODES), 255 no data.

Trajectory map: 1 Forest, 2 Non-forest, 3 Advanced secondary vegetation, 4 Early secondary vegetation, 5 Persistent secondary vegetation, 6 Shrubby pasture, 7 Herbaceous pasture, 8 Managed pasture, 9 Regenerating pasture, 10 Small-scale agriculture, 11 Agriculture with fallow, 12 Agriculture converted to pasture or fallow, 13 Agriculture converted to herbaceous pasture, 14 Active agriculture, 15 Deforestation of the year, 16 Deforestation for other uses, 17 Deforested pasture, 18 Deforested agriculture, 22 Water, 23 Water dynamics, 24 Seasonally flooded areas, 25 Fish ponds, 26 Urban area, 27 Recently urbanized, 28 Bare soil, 29 Soil preparation for pasture, 32 Other trajectories (residual), 33 Forest regeneration, 34 Pasture converted to agriculture, 35 Pasture converted to fish ponds; 0 outside the study area.

## References

Olofsson, P., Foody, G. M., Herold, M., Stehman, S. V., Woodcock, C. E., Wulder, M. A. (2014). Good practices for estimating area and assessing accuracy of land change. Remote Sensing of Environment, 148, 42-57.

## License

Code under the MIT License (see `LICENSE`).
