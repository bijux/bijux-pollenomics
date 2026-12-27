# Observe stats::loess without suppressing its singular-neighbourhood warnings.
args <- commandArgs(trailingOnly=TRUE)
input <- read.csv(args[[1]], header=FALSE, col.names=c("x", "y"))
queries <- scan(args[[2]], quiet=TRUE)
cat("version\t", as.character(getRversion()), "\n", sep="")
result <- tryCatch(withCallingHandlers({
    model <- stats::loess(y ~ x, data=input, span=as.numeric(args[[3]]),
                          degree=2, control=stats::loess.control(cell=0.2))
    predict(model, data.frame(x=queries))
}, warning=function(w) {
    cat("warning\t", gsub("[\t\r\n]", " ", conditionMessage(w)), "\n", sep="")
    invokeRestart("muffleWarning")
}), error=function(e) {
    cat("error\t", gsub("[\t\r\n]", " ", conditionMessage(e)), "\n", sep="")
    NULL
})
if (!is.null(result)) {
    for (value in result) cat("prediction\t", sprintf("%.17g", value), "\n", sep="")
}
