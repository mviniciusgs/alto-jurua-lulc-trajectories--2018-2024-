# Sentinel-2 data cube of one year (BDC, collection SENTINEL-2-16D: 23 16-day composites).
# Copies the cube for the study area and adds the forest, soil and water (shade) fractions
# of a linear spectral mixture model. The cube keeps 16 bands: 10 spectral bands, NDVI, NBR,
# EVI and the three fractions.
#
# Usage: Rscript SCRIPTS/01_cube/01_create_cube.R <year>
# Output: data/cube/<year>/ (images and s2_cube_local.rds)

library(sits)
library(sf)
library(tibble)

year <- as.integer(commandArgs(trailingOnly = TRUE)[1])
if (is.na(year) || !year %in% 2018:2023) stop("Usage: Rscript 01_create_cube.R <year 2018-2023>")

roi <- st_read("roi/study_area.shp")
output_dir <- file.path("data/cube", year)
dir.create(output_dir, recursive = TRUE, showWarnings = FALSE)

bands <- c("NDVI", "EVI", "NBR", "B02", "B03", "B04", "B05", "B06", "B07",
           "B08", "B8A", "B11", "B12", "CLOUD")

s2_cube <- sits_cube(
  source     = "BDC",
  collection = "SENTINEL-2-16D",
  bands      = bands,
  roi        = roi,
  start_date = as.Date(sprintf("%d-01-01", year)),
  end_date   = as.Date(sprintf("%d-12-31", year)),
  multicore  = 8L
)

# large downloads, so a long timeout and several tries per file
options(timeout = 10000)

reg_cube <- sits_cube_copy(
  cube       = s2_cube,
  output_dir = output_dir,
  roi        = roi,
  n_tries    = 10L,
  multicore  = 8L
)

# endmember reflectances (x 10000); water is used as the shade endmember
endmembers <- tribble(
  ~type,    ~B02, ~B03, ~B04, ~B05, ~B06, ~B07, ~B08, ~B8A, ~B11, ~B12,
  "forest",  164,  480,  194,  808, 2582, 3149, 3536, 3466, 1497,  598,
  "soil",    839, 1116, 1278, 1614, 2142, 2361, 2474, 2754, 3198, 2315,
  "water",   110,  193,  119,  108,   26,   35,   10,   10,   26,   24
)

s2_cube_local <- sits_mixture_model(
  data       = reg_cube,
  endmembers = endmembers,
  multicores = 20,
  memsize    = 150,
  output_dir = output_dir
)

# CLOUD is not used in the classification
s2_cube_local <- sits_select(
  s2_cube_local,
  bands = c("B02", "B03", "B04", "B05", "B06", "B07", "B08", "B11", "B12", "B8A",
            "NDVI", "NBR", "EVI", "FOREST", "SOIL", "WATER")
)

saveRDS(s2_cube_local, file.path(output_dir, "s2_cube_local.rds"))
