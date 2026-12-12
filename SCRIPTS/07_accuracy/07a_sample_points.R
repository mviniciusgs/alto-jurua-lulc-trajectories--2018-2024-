# Stratified random sample of validation points on the map of one year, with the map
# classes as strata (Olofsson et al., 2014). FLO (13) and NFLO (14) come from PRODES and are
# not assessed: the 12 remaining classes are taken as 100% of the area.
#
# The total size follows Eq. 13 of Olofsson et al. (2014) with a target standard error of
# 0.01 for the overall accuracy and the expected user's accuracies (Ui) below. Classes with
# less than 5% of the area get 75 points; the rest is split in proportion to the area, with
# 75 points at least. Each class gets 50% more points than needed, to replace the points
# discarded in the visual review. Points are drawn only where the whole window of
# (2 * border_px + 1) pixels has the same class, away from class borders.
#
# Usage: Rscript SCRIPTS/07_accuracy/07a_sample_points.R <year> [border_px]
#   border_px: 5 by default (value of the 2018 sample)
# Input: maps/lulc_<year>.tif
# Output: results/validation/validation_points_sampled_<year>.gpkg (column stratum)

library(terra)
library(sf)
library(dplyr)

args <- commandArgs(trailingOnly = TRUE)
year <- as.integer(args[1])
if (is.na(year) || !year %in% 2018:2023) stop("Usage: Rscript 07a_sample_points.R <year 2018-2023> [border_px]")
border_px <- if (length(args) > 1) as.integer(args[2]) else 5

raster_path <- sprintf("maps/lulc_%d.tif", year)
output_gpkg <- sprintf("results/validation/validation_points_sampled_%d.gpkg", year)

nodata_value    <- 255
classes_exclude <- c(13, 14)

classes <- data.frame(
  code  = 1:12,
  class = c("AGPE", "AGUA", "AL", "DMC", "DMF", "PA", "PH", "PSI", "SE", "URB", "VSA", "VSI"),
  ui    = c(0.80, 0.90, 0.80, 0.80, 0.80, 0.80, 0.80, 0.80, 0.80, 0.80, 0.90, 0.90)
)

se_target  <- 0.01
n_rare     <- 75
rare_limit <- 0.05
extra      <- 0.50
seed       <- 42

set.seed(seed)
dir.create(dirname(output_gpkg), recursive = TRUE, showWarnings = FALSE)

# large rasters: intermediate results go to disk as 8-bit integers
terraOptions(todisk = TRUE, memfrac = 0.3)
wopt8 <- list(datatype = "INT1U")

r <- rast(raster_path)
r <- subst(r, c(nodata_value, classes_exclude), NA,
           filename = tempfile(fileext = ".tif"), wopt = wopt8)

freq_df <- as.data.frame(freq(r))
freq_df <- freq_df[!is.na(freq_df$value), ]

alloc <- freq_df %>%
  rename(code = value, n_pixels = count) %>%
  inner_join(classes, by = "code") %>%
  mutate(wi = n_pixels / sum(n_pixels), si = sqrt(ui * (1 - ui)))

n_total <- ceiling((sum(alloc$wi * alloc$si) / se_target)^2)
cat(sprintf("Total sample size: %d\n", n_total))

alloc <- alloc %>% mutate(rare = wi < rare_limit)
n_rest <- max(n_total - n_rare * sum(alloc$rare), 0)

alloc <- alloc %>%
  mutate(
    n_min = ifelse(rare, n_rare, round(n_rest * wi / sum(wi[!rare]))),
    n_min = pmax(n_min, n_rare),
    n_max = ceiling(n_min * (1 + extra))
  )
print(alloc %>% select(class, wi, ui, rare, n_min, n_max))

# interior pixels: minimum and maximum of the window are equal
window <- matrix(1, nrow = 2 * border_px + 1, ncol = 2 * border_px + 1)
r_min <- focal(r, w = window, fun = "min", na.rm = FALSE,
               filename = tempfile(fileext = ".tif"), wopt = wopt8)
r_max <- focal(r, w = window, fun = "max", na.rm = FALSE,
               filename = tempfile(fileext = ".tif"), wopt = wopt8)
r_int <- ifel(r_min == r_max, r_min, NA,
              filename = tempfile(fileext = ".tif"), wopt = wopt8)
rm(r_min, r_max); gc()

# eligible cells of each class, read block by block in increasing cell order
cells <- setNames(vector("list", nrow(alloc)), alloc$code)
bs <- blocks(r_int)
nc <- ncol(r_int)
readStart(r_int)
for (b in seq_len(bs$n)) {
  v <- readValues(r_int, row = bs$row[b], nrows = bs$nrows[b])
  offset <- (bs$row[b] - 1) * nc
  for (code in alloc$code) {
    k <- which(v == code)
    if (length(k)) cells[[as.character(code)]] <- c(cells[[as.character(code)]], k + offset)
  }
}
readStop(r_int)
rm(v); gc()

points <- lapply(seq_len(nrow(alloc)), function(i) {
  cv <- cells[[as.character(alloc$code[i])]]
  n  <- min(alloc$n_max[i], length(cv))
  cat(sprintf("  %s: %d eligible pixels, %d points\n", alloc$class[i], length(cv), n))
  xy <- xyFromCell(r_int, sample(cv, size = n, replace = FALSE))
  pts <- st_as_sf(as.data.frame(xy), coords = c("x", "y"), crs = crs(r_int))
  pts$stratum <- alloc$class[i]
  pts
})

points <- do.call(rbind, points)
print(table(points$stratum))

st_write(points, output_gpkg, delete_dsn = TRUE, quiet = TRUE)
cat(sprintf("Saved: %s\n", output_gpkg))
