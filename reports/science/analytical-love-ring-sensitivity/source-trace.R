# Trace the authenticated example using original DISQOVER functions.
args <- commandArgs(trailingOnly = TRUE)
stopifnot(length(args) == 3, !file.exists(args[3]), !file.exists(paste0(args[3], ".cells.csv")))
digest <- function(path) strsplit(system2("sha256sum", shQuote(path), stdout = TRUE), " ")[[1]][1]
stopifnot(digest(args[1]) == "ea496ae82807b52c9dd3d4b39b4dfa294bfac4068e20184ce56187bff70caf5c",
          digest(args[2]) == "b492684b7b7f0777237391b6e4d2c5639bc1a98ecf851a68f719a74307ba679f")
# The caller owns the output filesystem; use its directory for the extracted source.
scratch <- file.path(dirname(args[3]), paste0("love-source-", Sys.getpid()))
stopifnot(!file.exists(scratch), dir.create(scratch))
source_path <- function(...) file.path(scratch, "disqover", ...)
untar(args[1], exdir = scratch)
for (f in c("dispersal_models.R", "REVEALS.R", "lover.R", "loveoptim.R")) source(source_path("R", f))
load(source_path("R", "sysdata.rda"))
for (item in c("LOVEexamplePollen", "LOVEexampleParams", "LOVEexampleRings")) load(source_path("data", paste0(item, ".rda")))
p <- LOVEexampleParams
p$error <- FALSE
g <- LOVEexampleRings
local <- cbind(age = 1, LOVEexamplePollen["local", , drop = FALSE])
regional_input <- cbind(age = 1, LOVEexamplePollen["regional", , drop = FALSE])
regional <- REVEALSinR
REVEALSinR <- function(...) regional(..., ppefun = function(n, mean, sds) mean,
                                     pollenfun = function(n, pollen) matrix(100 * pollen / sum(pollen), ncol = n))
run <- function(input) {
  invisible(capture.output(result <- LOVEr(input, regional_input, p, g, 10, repeats = 2)))
  result
}
result <- run(local)
expected <- as.numeric(read.csv(args[2])$value)
actual <- unname(unlist(result))
stopifnot(length(expected) == 420, identical(is.na(actual), is.na(expected)),
          identical(is.infinite(actual), is.infinite(expected)),
          identical(actual[is.infinite(actual)], expected[is.infinite(expected)]),
          max(abs(actual - expected), na.rm = TRUE) < 1e-10)
valid <- g$inner[1:10] > p$dBasinLocal / 2
stopifnot(all(is.nan(result$Mean[!valid, ])), all(is.finite(result$Mean[valid, ])))
empty <- local
empty[, -1] <- 0
zero <- run(empty)
stopifnot(all(is.nan(zero$Mean[valid, ])), all(is.nan(unlist(lov(empty, rep(.1, 10), p)))))
optimizer <- readLines(source_path("R", "loveoptim.R"))
stopifnot(grepl("if (sum(vFlocal) > 0)", optimizer[201], fixed = TRUE))
gate <- parse(text = trimws(sub("if \\(sum\\(vFlocal\\) > 0\\) \\{", "sum(vFlocal) > 0", optimizer[201])))
eligible <- sapply(1:10, function(j) { vFlocal <- head(g$terrestrial / g$ring, j); eval(gate) })
stopifnot(identical(which(eligible), 7:10))
# Execute the original optimizer zero-land branch without a DE search.
zero_land <- function() {
  vFlocal <- 0; j <- 1L; i <- 1L
  aBestMem <- aPoldepTotalPro <- array(0, dim = c(2, 1, 1))
  mBestValue <- matrix(0, 1, 1)
  eval(parse(text = optimizer[201:260]))
  all(is.na(aBestMem)) && all(is.na(aPoldepTotalPro)) && is.na(mBestValue[1, 1])
}
stopifnot(zero_land(), is.nan(tf(c(0, 0), c(.1, .1), matrix(.2, 2, 2), c(1, 1), c(.5, .5), c(1, 1))))
# Replay each wrapper's actual reduction expressions over one missing and one
# finite replicate; the inputs are artificial and only test summary semantics.
lover_source <- readLines(source_path("R", "lover.R"))
aLover <- array(c(NA_real_, .2), dim = c(1, 1, 2))
aBestMem <- aPoldepTotalPro <- aLover
for (line in c("mLoverMean <-", "mLoverQ10 <-", "mLoverQ90 <-", "mLoverSd <-")) {
  expression <- grep(line, lover_source, fixed = TRUE, value = TRUE)
  stopifnot(length(expression) == 1)
  eval(parse(text = expression))
}
for (line in c("mBestMemMean <-", "mBestMemQ10 <-", "mBestMemQ90 <-")) {
  expression <- grep(line, optimizer, fixed = TRUE, value = TRUE)
  stopifnot(length(expression) == 1)
  eval(parse(text = expression))
}
stopifnot(mLoverMean[1, 1] == .2, mLoverQ10[1, 1] == .2,
          mLoverQ90[1, 1] == .2, is.na(mLoverSd[1, 1]),
          is.na(mBestMemMean[1, 1]), mBestMemQ10[1, 1] == .2,
          mBestMemQ90[1, 1] == .2)
rows <- data.frame(
  scenario = c(rep("baseline", 5), "zero_local_counts", "loveoptim", rep("summaries", 6)),
  measure = c("reference_entries", "masked_mean_cells", "finite_mean_cells", "negative_mean_cells", "above_one_mean_cells",
              "nonfinite_admitted_mean_cells", "first_terrestrial_ring", "lover_partial_mean", "lover_partial_q10",
              "lover_partial_q90", "lover_partial_sd", "loveoptim_partial_mean", "loveoptim_partial_q10"),
  value = c(length(actual), sum(is.na(result$Mean)), sum(is.finite(result$Mean)),
            sum(result$Mean < 0, na.rm = TRUE), sum(result$Mean > 1, na.rm = TRUE),
            sum(!is.finite(zero$Mean[valid, ])), min(which(eligible)), mLoverMean[1, 1],
            mLoverQ10[1, 1], mLoverQ90[1, 1], mLoverSd[1, 1], mBestMemMean[1, 1], mBestMemQ10[1, 1])
)
write.csv(rows, args[3], row.names = FALSE, na = "NA")

# Preserve observed values and the exact geometry for an independent reader.
cells <- do.call(rbind, lapply(c("baseline", "zero_local_counts"), function(scenario) {
  matrix <- if (scenario == "baseline") result$Mean else zero$Mean
  do.call(rbind, lapply(1:10, function(ring) {
    data.frame(scenario = scenario, ring = ring, taxon = colnames(matrix),
               inner = g$inner[ring], basin_diameter = p$dBasinLocal,
               mean = as.numeric(matrix[ring, ]))
  }))
}))
write.csv(cells, paste0(args[3], ".cells.csv"), row.names = FALSE, na = "")
