# Observe separately supplied native source and curves; do not fit a model.
args <- commandArgs(trailingOnly = TRUE)
Sys.setenv(PKG_CPPFLAGS = paste0("-I", shQuote(args[1])))
Rcpp::sourceCpp(args[2], cacheDir = args[3], rebuild = TRUE, verbose = FALSE)
knots <- seq(5000, 15000, by = 5)
midpoints <- knots[-length(knots)] + 2.5
boundary <- as.vector(outer(c(5000, 15000, 25000, 50000),
                            c(-1e-6, -1e-8, 0, 1e-8, 1e-6), "+"))
ages <- c(knots, midpoints, boundary)
base <- observe_intcal20(paste0(args[4], "/"), ages)
changed <- observe_intcal20(paste0(args[5], "/"), c(8817.5, 8822.5))
original <- observe_intcal20(paste0(args[4], "/"), c(8817.5, 8822.5))
stopifnot(any(changed != original))
options(digits = 17)
write.csv(data.frame(age = ages, mean = base[, 1], sigma = base[, 2],
                     energy = base[, 3]), args[6], row.names = FALSE)
