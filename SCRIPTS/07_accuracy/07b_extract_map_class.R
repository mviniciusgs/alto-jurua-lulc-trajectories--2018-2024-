# Class of the map of one year at the reviewed validation points. The points are projected
# to the CRS of the map, so the map is not resampled.
#
# Usage: Rscript SCRIPTS/07_accuracy/07b_extract_map_class.R <year>
# Input: samples/validation_points_reviewed_<year>.gpkg (column reference), maps/lulc_<year>.tif
# Output: results/validation/validation_points_maps_<year>.gpkg (columns reference, lulc_<year>)

library(sf)
library(terra)
library(dplyr)

year <- as.integer(commandArgs(trailingOnly = TRUE)[1])
if (is.na(year) || !year %in% 2018:2023) stop("Usage: Rscript 07b_extract_map_class.R <year 2018-2023>")

points_file <- sprintf("samples/validation_points_reviewed_%d.gpkg", year)
raster_path <- sprintf("maps/lulc_%d.tif", year)
output_file <- sprintf("results/validation/validation_points_maps_%d.gpkg", year)
map_column  <- sprintf("lulc_%d", year)

class_names <- c(
  "1"  = "AGPE", "2"  = "AGUA", "3"  = "AL",   "4"  = "DMC",  "5"  = "DMF",
  "6"  = "PA",   "7"  = "PH",   "8"  = "PSI",  "9"  = "SE",   "10" = "URB",
  "11" = "VSA",  "12" = "VSI",  "13" = "FLO",  "14" = "NFLO", "255" = "NoData"
)

points <- st_read(points_file, quiet = TRUE)
r_map <- rast(raster_path)

values <- terra::extract(r_map, vect(st_transform(points, crs(r_map))), ID = FALSE)[[1]]
cat(sprintf("%d points, %d without map value\n", nrow(points), sum(is.na(values))))

points[[map_column]] <- unname(class_names[as.character(values)])

dir.create(dirname(output_file), recursive = TRUE, showWarnings = FALSE)
st_write(points, output_file, append = FALSE, delete_dsn = TRUE, quiet = TRUE)

print(table(map = points[[map_column]], reference = points$reference))
cat(sprintf("Saved: %s\n", output_file))
