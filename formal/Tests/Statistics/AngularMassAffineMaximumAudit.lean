import Pollenomics.Statistics.AngularMassAffine
open Pollenomics.AngularMask Pollenomics.AngularMassAffine
example (choices : List Choice) (firstMass secondMass threshold : Int)
    (first : check (choices.map Choice.sector) firstMass threshold = true)
    (second : check (choices.map otherSector) secondMass threshold = true) :
    score (choices.map otherSector) - score (choices.map Choice.sector) =
      threshold * (secondMass - firstMass) :=
  checked_shared_cutoff_affine choices firstMass secondMass threshold first second
#print axioms Pollenomics.AngularMassAffine.checked_shared_cutoff_affine
