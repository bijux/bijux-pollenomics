import Pollenomics.Statistics.AngularMassAffine
open Pollenomics.AngularMask Pollenomics.AngularMassAffine
example (xs : List Sector) (retained threshold : Int)
    (accepted : check xs retained threshold = true) :
    score xs = threshold * retained + premium xs threshold :=
  checked_score_affine xs retained threshold accepted
#print axioms Pollenomics.AngularMassAffine.checked_score_affine
