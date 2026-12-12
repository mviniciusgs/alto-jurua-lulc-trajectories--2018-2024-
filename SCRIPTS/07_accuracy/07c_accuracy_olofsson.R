# Accuracy of the map of one year (2018 to 2023) with the stratified estimator of Olofsson
# et al. (2014), map classes as strata. FLO and NFLO are not assessed: the weights Wi are the
# area shares of the 12 remaining classes in the map. Overall, user's and producer's accuracy
# with standard errors (Eqs. 5, 6 and 7) and 95% confidence intervals (1.96 x SE).
#
# Usage: Rscript SCRIPTS/07_accuracy/07c_accuracy_olofsson.R <year>
# Input: results/validation/validation_points_maps_<year>.gpkg (output of 07b, columns
#        reference and lulc_<year>), maps/lulc_<year>.tif
# Output: results/accuracy/accuracy_olofsson_<year>.csv (metric, class, value, se, ci95, %),
#         confusion_counts_<year>.csv (sample counts), confusion_proportions_<year>.csv
#         (estimated area proportions p_ij), class_weights_<year>.csv

library(sf)
library(dplyr)
library(tidyr)
library(terra)

year <- as.integer(commandArgs(trailingOnly = TRUE)[1])
if (is.na(year) || !year %in% 2018:2023) stop("Usage: Rscript 07c_accuracy_olofsson.R <year 2018-2023>")

raster_path <- sprintf("maps/lulc_%d.tif", year)
points_file <- sprintf("results/validation/validation_points_maps_%d.gpkg", year)
map_column  <- sprintf("lulc_%d", year)
output_dir  <- "results/accuracy"
dir.create(output_dir, recursive = TRUE, showWarnings = FALSE)

classes <- data.frame(
  code  = 1:12,
  class = c("AGPE", "AGUA", "AL", "DMC", "DMF", "PA", "PH", "PSI", "SE", "URB", "VSA", "VSI")
)
k <- classes$class

# area weights of the map classes
r <- rast(raster_path)
weights <- as.data.frame(freq(r)) %>%
  rename(code = value, n_pixels = count) %>%
  inner_join(classes, by = "code") %>%
  mutate(area_ha = n_pixels * prod(res(r)) / 10000, wi = n_pixels / sum(n_pixels)) %>%
  select(class, n_pixels, area_ha, wi)

points <- st_read(points_file, quiet = TRUE) %>% st_drop_geometry()
points <- points %>%
  transmute(map = factor(.data[[map_column]], levels = k),
            ref = factor(reference, levels = k)) %>%
  filter(!is.na(map), !is.na(ref))
cat(sprintf("Points with map and reference in the 12 classes: %d\n", nrow(points)))

# sample counts n_ij (rows = map, columns = reference) and estimated proportions p_ij
n_ij <- table(points$map, points$ref)
n_i  <- rowSums(n_ij)
W_i  <- setNames(weights$wi, weights$class)[k]
W_i[is.na(W_i)] <- 0
p_ij <- sweep(n_ij, 1, ifelse(n_i > 0, W_i / n_i, 0), "*")

U_i <- diag(p_ij) / rowSums(p_ij)
P_j <- diag(p_ij) / colSums(p_ij)
U_i[!is.finite(U_i)] <- 0
P_j[!is.finite(P_j)] <- 0
OA  <- sum(diag(p_ij))

# Eq. 5 (overall) and Eq. 6 (user's)
v_term <- ifelse(n_i > 1, U_i * (1 - U_i) / (n_i - 1), 0)
se_oa  <- sqrt(sum(W_i^2 * v_term))
se_u   <- sqrt(v_term)

# Eq. 7 (producer's)
p_j_hat <- colSums(p_ij)
se_p <- setNames(rep(0, length(k)), k)
for (j in k) {
  if (p_j_hat[j] == 0 || n_i[j] <= 1) next
  term1 <- W_i[j]^2 * (1 - P_j[j])^2 * U_i[j] * (1 - U_i[j]) / (n_i[j] - 1)
  term2 <- 0
  for (i in setdiff(k, j)) {
    if (n_i[i] <= 1) next
    f <- n_ij[i, j] / n_i[i]
    term2 <- term2 + W_i[i]^2 * f * (1 - f) / (n_i[i] - 1)
  }
  se_p[j] <- sqrt((term1 + P_j[j]^2 * term2) / p_j_hat[j]^2)
}

accuracy <- bind_rows(
  data.frame(metric = "overall", class = "overall", value = OA, se = se_oa),
  data.frame(metric = "producers", class = k, value = unname(P_j), se = unname(se_p)),
  data.frame(metric = "users", class = k, value = unname(U_i), se = unname(se_u))
) %>%
  mutate(ci95 = 1.96 * se) %>%
  mutate(across(c(value, se, ci95), ~ round(100 * .x, 4)), n_points = nrow(points))

write.csv(accuracy, file.path(output_dir, sprintf("accuracy_olofsson_%d.csv", year)), row.names = FALSE)
write.csv(as.data.frame.matrix(n_ij), file.path(output_dir, sprintf("confusion_counts_%d.csv", year)))
write.csv(as.data.frame.matrix(p_ij), file.path(output_dir, sprintf("confusion_proportions_%d.csv", year)))
write.csv(weights, file.path(output_dir, sprintf("class_weights_%d.csv", year)), row.names = FALSE)

print(accuracy %>% filter(class %in% c("overall", "AGPE")))
cat(sprintf("Saved: %s\n", output_dir))
