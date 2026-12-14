import Pollenomics.Statistics.PairwiseCovariance

open Pollenomics.PairwiseCovariance

example (rows : List Draw) (d : Int)
    (valid : ∀ r ∈ rows, 0 ≤ r.weight ∧ 0 ≤ r.x ∧ 0 ≤ r.y ∧ r.x+r.y ≤ d)
    (hs : 0 < sumX rows+sumY rows) (hw : 0 ≤ sumWeight rows) :
    -(sumX rows*sumY rows) ≤ sumWeight rows*sumXY rows-sumX rows*sumY rows ∧
    (sumX rows+sumY rows)*(sumWeight rows*sumXY rows-sumX rows*sumY rows) ≤
      sumX rows*sumY rows*(sumWeight rows*d-(sumX rows+sumY rows)) :=
  covariance_envelope rows d valid hs hw

#print axioms Pollenomics.PairwiseCovariance.covariance_envelope
