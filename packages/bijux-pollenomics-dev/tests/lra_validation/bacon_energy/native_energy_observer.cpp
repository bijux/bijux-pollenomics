// Observe an explicitly supplied pinned native source; do not run a sampler.
#include <Rcpp.h>
#include "Matrix.cpp"
#include "gauss.cpp"
#include "ranfun.cpp"
#include "cal.h"

// [[Rcpp::export]]
Rcpp::NumericVector observe_calendar_energy(Rcpp::NumericVector ages, double observed,
                                            double error, double a, double b) {
  ConstCal curve;
  char name[] = "declared-calendar-anchor";
  Det determination(name, observed, error, 648, 0, 0, a, b, &curve);
  Rcpp::NumericVector result(ages.size());
  for (int i = 0; i < ages.size(); ++i) result[i] = determination.Ut(ages[i]);
  return result;
}

// [[Rcpp::export]]
Rcpp::NumericMatrix observe_intcal_energy(std::string directory, Rcpp::NumericVector ages) {
  IntCal20 curve(0, directory);
  char name[] = "declared-radiocarbon-control";
  Det determination(name, 8000, 35, 880.5, 0, 0, 3, 4, &curve);
  Rcpp::NumericMatrix result(ages.size(), 3);
  for (int i = 0; i < ages.size(); ++i) {
    result(i, 0) = curve.cal(ages[i]);
    result(i, 1) = curve.GetSig();
    result(i, 2) = determination.Ut(ages[i]);
  }
  return result;
}
