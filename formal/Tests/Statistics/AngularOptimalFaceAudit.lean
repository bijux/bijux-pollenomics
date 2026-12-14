import Pollenomics.Statistics.AngularOptimalFace
open Pollenomics.AngularMask Pollenomics.AngularOptimalFace
example (sectors : List Sector) (mass threshold : Int) (xs : List Choice)
    (accepted : check sectors mass threshold = true)
    (same : xs.map Choice.sector = sectors)
    (bounds : ∀ x ∈ xs, 0 ≤ x.other ∧ x.other ≤ x.sector.capacity)
    (massEqual : otherMass xs = mass) :
    otherScore xs = selectedScore xs ↔ ∀ x ∈ xs, competitorFace x threshold :=
  checked_optimal_face sectors mass threshold xs accepted same bounds massEqual
#print axioms Pollenomics.AngularOptimalFace.checked_optimal_face
