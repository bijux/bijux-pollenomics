import Pollenomics.Statistics.AngularMassEnvelope
open Pollenomics.AngularMask Pollenomics.AngularMassEnvelope
example (xs : List Sector) (small large threshold : Int) (choices : List Choice)
    (accepted : check (xs.map reverseSector) small threshold = true)
    (massOrder : small ≤ large)
    (same : choices.map Choice.sector = xs)
    (bounds : ∀ x ∈ choices, 0 ≤ x.other ∧ x.other ≤ x.sector.capacity)
    (largeMass : otherMass choices = large) :
    selectedScore choices * large ≤ otherScore choices * small :=
  normalized_min_nondecreasing xs small large threshold choices accepted massOrder same bounds largeMass
#print axioms Pollenomics.AngularMassEnvelope.normalized_min_nondecreasing
