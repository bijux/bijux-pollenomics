#!/usr/bin/env Rscript
# Compare the retained ABB point-age request with unmodified DISQOVER R functions.
args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 2) stop("usage: source_reveals.R REPOSITORY ABSENT_OUTPUT")
root <- normalizePath(args[[1]], mustWork = TRUE)
output <- args[[2]]
if (file.exists(output)) stop("output already exists")

sha256 <- function(path) {
  result <- system2("shasum", c("-a", "256", shQuote(path)), stdout = TRUE)
  if (length(result) != 1L) stop("cannot hash input")
  strsplit(result, "[[:space:]]+")[[1]][1]
}
check <- function(path, expected) {
  if (!identical(sha256(path), expected)) stop(paste("source identity differs:", path))
}
archive <- file.path(root, "packages/bijux-pollenomics-lra/vendor/disqover_0.9.14.tar.gz")
product <- file.path(root, "reports/science/pollen-reconstruction/abborrtjarnen-counting-sensitivity/source-product")
request_path <- file.path(product, "request.json")
factors_path <- file.path(product, "numerical/deposition_factors.csv")
cover_path <- file.path(product, "numerical/reconstruction.csv")
check(archive, "ea496ae82807b52c9dd3d4b39b4dfa294bfac4068e20184ce56187bff70caf5c")
check(request_path, "ea08b5e75b7e87f04dff258c6b89323436fe29738d0ed81453324b7a16692b8e")
check(factors_path, "ca073ae130aa6fee9b41dac1d411a6a428d7b64e4e0f53cab6228c5c307387e9")
check(cover_path, "e62d634cb0cfac84851bb930a66b26d0ff50397124710250cc98a4487019d589")
request <- jsonlite::fromJSON(request_path)
stopifnot(identical(request$taxa, c("Betula", "Pinus sylvestris")))
counts <- as.numeric(request$regional$samples$counts[[1]])
stopifnot(identical(counts, c(578, 1131)), request$regional$basin$diameter_m == 196,
          request$configuration$reveals$region_cutoff_m == 100000)
if (!dir.create(output, recursive = FALSE)) stop("cannot create absent output")
members <- c("REVEALS.R", "dispersal_models.R")
hashes <- c("414afb319b989a711fff35b408eb5fcbc2b5cd4f5ebb03ed0d3bc6431ea9c077",
            "d9454fc6e4e9118e3a9e5fff6c7c0e26f7fe62621a58dc43005dd9f546863c85")
for (i in seq_along(members)) {
  target <- file.path(output, members[[i]])
  code <- system2("tar", c("-xOzf", shQuote(archive),
                            shQuote(paste0("disqover/R/", members[[i]]))), stdout = target)
  if (code != 0L) stop("source archive extraction failed")
  check(target, hashes[[i]])
  source(target, local = FALSE)
}
pollen <- data.frame(age = 0, Betula = counts[[1]], "Pinus sylvestris" = counts[[2]],
                     check.names = FALSE)
params <- data.frame(taxon = request$parameters$taxon,
                     fallspeed = request$parameters$fallspeed_m_s,
                     ppe = request$parameters$ppe, ppe.error = request$parameters$ppe_sd,
                     check.names = FALSE)
# These callbacks fix the supplied inputs; no uncertainty or random stream is replayed.
fixed_ppe <- function(n, mean, sds) mean
fixed_pollen <- function(n = 1, pollen, ...) matrix(100 * pollen / sum(pollen), ncol = n)
calculate <- function(p, parameters) {
  REVEALSinR(p, parameters, tBasin = "lake", dBasin = 196, dwm = "gpm neutral",
             regionCutoff = 100000, n = 2, ppefun = fixed_ppe,
             pollenfun = fixed_pollen, verbose = FALSE)
}
factors <- vapply(params$fallspeed, DispersalFactorK, numeric(1), tBasin = "lake",
                  dBasin = 196, dwm = "gpm neutral", regionCutoff = 100000)
result <- calculate(pollen, params)
reference_factors <- read.csv(factors_path, check.names = FALSE)
reference_cover <- read.csv(cover_path, check.names = FALSE)
stopifnot(identical(reference_factors$index, request$taxa))
cover <- as.numeric(result[1, c("Betula.mean", "Pinus sylvestris.mean")])
expected_cover <- as.numeric(reference_cover[1, c("Betula.mean", "Pinus sylvestris.mean")])
gap <- max(abs(factors - reference_factors$K))
if (gap > 1e-12 || !identical(cover, expected_cover)) stop("source and retained results differ")
wrong_units <- params
wrong_units$fallspeed[[1]] <- wrong_units$fallspeed[[1]] * 1000
unit_error <- tryCatch({calculate(pollen, wrong_units); "accepted"}, error = conditionMessage)
wrong_axis <- pollen
names(wrong_axis)[[2]] <- "unmatched"
axis_error <- tryCatch({calculate(wrong_axis, params); "accepted"}, error = conditionMessage)
unit_refused <- grepl("fallspeed\\(s\\) too high", unit_error)
axis_refused <- grepl("Not all pollen taxa", axis_error)
if (!unit_refused || !axis_refused) stop("negative control was not refused")
check(archive, "ea496ae82807b52c9dd3d4b39b4dfa294bfac4068e20184ce56187bff70caf5c")
check(request_path, "ea08b5e75b7e87f04dff258c6b89323436fe29738d0ed81453324b7a16692b8e")
check(factors_path, "ca073ae130aa6fee9b41dac1d411a6a428d7b64e4e0f53cab6228c5c307387e9")
check(cover_path, "e62d634cb0cfac84851bb930a66b26d0ff50397124710250cc98a4487019d589")
for (i in seq_along(members)) check(file.path(output, members[[i]]), hashes[[i]])
record <- list(schema_version = "abb-source-reveals-comparison.v1", runtime = R.version.string,
               archive_sha256 = sha256(archive), request_sha256 = sha256(request_path),
               retained_factors_sha256 = sha256(factors_path),
               retained_cover_sha256 = sha256(cover_path),
               source_member_sha256 = setNames(as.list(hashes), members),
               taxa = request$taxa, counts = counts, source_r_factors = factors,
               retained_factors = reference_factors$K, max_factor_gap = gap,
               source_r_cover_percent = cover, retained_cover_percent = expected_cover,
               wrong_unit_refused = unit_refused, wrong_axis_refused = axis_refused,
               scope = "Sourced DISQOVER functions with fixed callbacks; not installed-package replay, uncertainty, historical production or ecological validation.")
jsonlite::write_json(record, file.path(output, "result.json"), pretty = TRUE,
                     auto_unbox = TRUE, digits = 17)
cat("Source R factors and rounded cover match; unit and axis controls refused.\n")
