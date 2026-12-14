import Pollenomics.Statistics.PairwiseCovariance

open Pollenomics.PairwiseCovariance

example (a b d : Int) :
    sumWeight (lowerLaw a b d)*sumXY (lowerLaw a b d) -
      sumX (lowerLaw a b d)*sumY (lowerLaw a b d) =
      -(sumX (lowerLaw a b d)*sumY (lowerLaw a b d)) ∧
    (sumX (upperLaw a b d)+sumY (upperLaw a b d)) *
      (sumWeight (upperLaw a b d)*sumXY (upperLaw a b d)-
        sumX (upperLaw a b d)*sumY (upperLaw a b d)) =
      sumX (upperLaw a b d)*sumY (upperLaw a b d)*
        (sumWeight (upperLaw a b d)*(a+b) -
          (sumX (upperLaw a b d)+sumY (upperLaw a b d))) :=
  endpoints_attain a b d

#print axioms Pollenomics.PairwiseCovariance.endpoints_attain
