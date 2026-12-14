import Pollenomics.Statistics.AngularMassSegment
open Pollenomics.AngularMask Pollenomics.AngularMassSegment
example (high : List Column) (ties : List Nat) (low : List Column)
    (threshold : Int) (residual : Nat)
    (above : ∀ x ∈ high, threshold < x.coefficient)
    (below : ∀ x ∈ low, x.coefficient < threshold)
    (fit : residual ≤ ties.sum)
    (positive : 0 < highMass high + residual) :
    check (segment high ties low threshold residual) (highMass high + residual : Nat) threshold = true :=
  checked_segment_witness high ties low threshold residual above below fit positive
#print axioms Pollenomics.AngularMassSegment.checked_segment_witness
