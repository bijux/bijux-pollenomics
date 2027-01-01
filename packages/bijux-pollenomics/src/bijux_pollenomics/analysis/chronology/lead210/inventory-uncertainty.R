# Conditional synthetic CRS sensitivity; no source measurements are represented.
args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 1L) stop("Provide an output PDF path")
lambda <- 0.03114
delta <- 5
tolerance <- 30
remaining <- seq(5.5, 50, length.out = 500)
error <- log(remaining / (remaining - delta)) / lambda
threshold <- delta / (1 - exp(-lambda * tolerance))
pdf(args[[1]], width = 6.5, height = 4.2, useDingbats = FALSE)
plot(remaining, error, type = "l", lwd = 2, ylim = c(0, 90),
     xlab = "Remaining inventory (synthetic units)",
     ylab = "Maximum age error (years)",
     main = "Fixed initial inventory; absolute error <= 5")
abline(h = tolerance, v = threshold, col = "#9d2525", lty = 2)
text(25, 75, "Conditional CRS model", adj = 0)
dev.off()
