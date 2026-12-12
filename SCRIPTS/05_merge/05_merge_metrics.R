# Adds the landscape metrics of one year to the spectral cube of that year. The metric
# rasters are read as a cube of their own (collection SEGMENTATION-METRICS, defined in
# config/sits_config_user.yml), regularized to the 16-day periods and merged with the
# spectral cube: 19 variables x 23 composites, 437 attributes per pixel.
# Run from the repository root: the saved cube keeps relative paths.
#
# Usage: Rscript SCRIPTS/05_merge/05_merge_metrics.R <year>
# Input: data/cube/<year>/s2_cube_local.rds, data/metrics/<year>/
# Output: data/cube/<year>/cube_segmentation_metrics.rds

library(sits)
library(sf)

year <- as.integer(commandArgs(trailingOnly = TRUE)[1])
if (is.na(year) || !year %in% 2018:2023) stop("Usage: Rscript 05_merge_metrics.R <year 2018-2023>")

roi <- st_read("roi/study_area.shp")
s2_cube_local <- readRDS(file.path("data/cube", year, "s2_cube_local.rds"))

input_dir_metrics <- file.path("data/metrics", year)
output_dir_metrics <- file.path("data/cube/metrics", year)
dir.create(output_dir_metrics, recursive = TRUE, showWarnings = FALSE)

sits_config(config_user_file = "config/sits_config_user.yml")

cube_metrics <- sits_cube(
  source     = "BDC",
  collection = "SEGMENTATION-METRICS",
  data_dir   = input_dir_metrics,
  parse_info = c("satellite", "sensor", "tile", "band", "date")
)

cube_metrics <- sits_regularize(
  cube       = cube_metrics,
  period     = "P16D",
  roi        = roi,
  res        = 10,
  multicores = 28,
  memsize    = 180,
  progress   = TRUE,
  output_dir = output_dir_metrics
)

cube <- sits_merge(s2_cube_local, cube_metrics)

saveRDS(cube, file.path("data/cube", year, "cube_segmentation_metrics.rds"))
