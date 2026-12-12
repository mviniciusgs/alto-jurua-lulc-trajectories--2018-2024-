# Classification of one year: one Random Forest model per year (200 trees, seed 146),
# trained on the 1,920 training samples of that year (revised from the 2024 set of the
# previous study), followed
# by Bayesian smoothing of the class probabilities (13 x 13 window, neighbourhood fraction
# 0.5, smoothness 20) and labelling of the most probable class.
# Run from the repository root.
#
# Usage: Rscript SCRIPTS/06_classification/06a_classify.R <year>
# Input: data/cube/<year>/cube_segmentation_metrics.rds, samples/training_samples_<year>.csv
# Output: data/classification/<year>/ (probabilities, smoothed probabilities, class tiles,
#         rfor_model_<year>.rds)
# The models used in the article are in models/rfor_model_<year>.rds.

library(sits)
library(readr)
library(dplyr)

year <- as.integer(commandArgs(trailingOnly = TRUE)[1])
if (is.na(year) || !year %in% 2018:2023) stop("Usage: Rscript 06a_classify.R <year 2018-2023>")

cube <- readRDS(file.path("data/cube", year, "cube_segmentation_metrics.rds"))

n_cores        <- 24
mem_gb         <- 150
n_cores_smooth <- 5
seed           <- 146

output_dir <- file.path("data/classification", year)
dir.create(output_dir, recursive = TRUE, showWarnings = FALSE)

# sits needs the label and the period of each sample
samples <- read_csv(sprintf("samples/training_samples_%d.csv", year)) %>%
  mutate(
    start_date = as.Date(sprintf("%d-01-01", year)),
    end_date   = as.Date(sprintf("%d-12-31", year))
  ) %>%
  rename(label = class)

samples_ts <- sits_get_data(
  cube       = cube,
  samples    = samples,
  multicores = n_cores,
  memsize    = mem_gb,
  progress   = TRUE
)

version <- sprintf("rfor-%d", year)

set.seed(seed)
rf_model <- sits_train(samples_ts, ml_method = sits_rfor(num_trees = 200))

probs <- sits_classify(
  data       = cube,
  ml_model   = rf_model,
  output_dir = output_dir,
  version    = version,
  multicores = n_cores,
  memsize    = mem_gb,
  progress   = FALSE,
  verbose    = TRUE
)

probs_smooth <- sits_smooth(
  cube           = probs,
  window_size    = 13,
  neigh_fraction = 0.5,
  smoothness     = 20,
  memsize        = mem_gb,
  multicores     = n_cores_smooth,
  output_dir     = output_dir,
  version        = paste0(version, "-smooth")
)

class_cube <- sits_label_classification(
  cube       = probs_smooth,
  memsize    = mem_gb,
  multicores = n_cores,
  output_dir = output_dir,
  version    = paste0(version, "-smooth")
)

saveRDS(rf_model, file.path(output_dir, sprintf("rfor_model_%d.rds", year)))
