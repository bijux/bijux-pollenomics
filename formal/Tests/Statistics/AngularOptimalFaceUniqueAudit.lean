import Pollenomics.Statistics.AngularOptimalFace
open Pollenomics.AngularMask Pollenomics.AngularOptimalFace
example (sectors : List Sector) (mass threshold : Int) (xs : List Choice)
    (accepted : check sectors mass threshold = true)
    (same : xs.map Choice.sector = sectors)
    (bounds : ∀ x ∈ xs, 0 ≤ x.other ∧ x.other ≤ x.sector.capacity)
    (massEqual : otherMass xs = mass)
    (tiesEmpty : ∀ x ∈ xs, x.sector.coefficient = threshold → x.sector.capacity = 0)
    (equal : otherScore xs = selectedScore xs) :
    ∀ x ∈ xs, x.other = x.sector.selected :=
  zero_cutoff_capacity_unique sectors mass threshold xs accepted same bounds massEqual tiesEmpty equal
#print axioms Pollenomics.AngularOptimalFace.zero_cutoff_capacity_unique
