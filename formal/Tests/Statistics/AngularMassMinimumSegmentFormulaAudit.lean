import Pollenomics.Statistics.AngularMassMinimumSegment
open Pollenomics.AngularMask Pollenomics.AngularMassAffine Pollenomics.AngularMassSegment Pollenomics.AngularMassMinimumSegment
example (low : List Column) (ties : List Nat) (high : List Column)
    (threshold : Int) (residual : Nat)
    (below : ∀ x ∈ low, x.coefficient < threshold)
    (above : ∀ x ∈ high, threshold < x.coefficient)
    (fit : residual ≤ ties.sum)
    (positive : 0 < highMass low + residual) :
    score (minimumSegment low ties high threshold residual) =
      threshold * ((highMass low + residual : Nat) : Int) + lowPremium low threshold :=
  checked_minimum_segment_formula low ties high threshold residual below above fit positive
#print axioms Pollenomics.AngularMassMinimumSegment.checked_minimum_segment_formula
