// Read-only observer of separately supplied rbacon source. No fitting occurs.
#include <Rcpp.h>
#include "Matrix.cpp"
#include "gauss.cpp"
#include "ranfun.cpp"
#include "cal.h"

// [[Rcpp::export]]
Rcpp::NumericMatrix observe_intcal20(std::string curve_dir, Rcpp::NumericVector ages) {
  IntCal20 curve(0, curve_dir);
  char name[] = "Poz-4514";
  Det determination(name, 8000, 35, 880.5, 0, 0, 3, 4, &curve);
  Rcpp::NumericMatrix result(ages.size(), 3);
  for (int i = 0; i < ages.size(); ++i) {
    result(i, 0) = curve.cal(ages[i]);
    result(i, 1) = curve.GetSig();
    result(i, 2) = determination.Ut(ages[i]);
  }
  return result;
}
