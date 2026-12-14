import Pollenomics.Statistics.AngularMassSegment
open Pollenomics.AngularMask Pollenomics.AngularMassSegment
example (high : List Column) (ties : List Nat) (low : List Column)
    (threshold : Int) (residual : Nat)
    (above : ∀ x ∈ high, threshold < x.coefficient)
    (below : ∀ x ∈ low, x.coefficient < threshold)
    (fit : residual ≤ ties.sum)
    (positive : 0 < highMass high + residual) :
    Pollenomics.AngularMassAffine.score (segment high ties low threshold residual) =
      threshold * ((highMass high + residual : Nat) : Int) + highPremium high threshold :=
  checked_segment_formula high ties low threshold residual above below fit positive
#print axioms Pollenomics.AngularMassSegment.checked_segment_formula
