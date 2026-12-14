import Pollenomics.Statistics.AngularMassAffine
open Pollenomics.AngularMask Pollenomics.AngularMassAffine
example
    (choices : List Choice) (firstMass secondMass threshold : Int)
    (first : check ((choices.map Choice.sector).map reverseSector) firstMass threshold = true)
    (second : check ((choices.map otherSector).map reverseSector) secondMass threshold = true) :
    score (choices.map otherSector) - score (choices.map Choice.sector) =
      -threshold * (secondMass - firstMass) :=
  checked_minimum_shared_cutoff_affine choices firstMass secondMass threshold first second
#print axioms Pollenomics.AngularMassAffine.checked_minimum_shared_cutoff_affine
