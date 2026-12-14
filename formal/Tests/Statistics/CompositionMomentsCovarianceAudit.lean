import Pollenomics.Statistics.CompositionMoments

open Pollenomics.CompositionMoments

example (a b c d e : Int) : 0 ≤ quadratic covarianceNumerator [a,b,c,d,e] :=
  covariance_matrix_nonnegative a b c d e

example : secondMomentNumerator.map List.sum = [11,11,11,11,11] :=
  five_taxon_matrix_identities.1

example : covarianceNumerator.map List.sum = [0,0,0,0,0] :=
  five_taxon_matrix_identities.2.1

#print axioms Pollenomics.CompositionMoments.covariance_matrix_nonnegative
