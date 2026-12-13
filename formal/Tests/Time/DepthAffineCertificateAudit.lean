import Pollenomics.Time.DepthAffine

open Pollenomics

example (bands : List DepthAffineBand) (offsets : List Int) (scale : Nat)
    (slopeNum : Int) (slopeDen : Nat) (intercept : Int)
    (accepted : depthAffineCheck bands offsets scale slopeNum slopeDen intercept = true) :
    DepthAffineCertificate bands offsets scale slopeNum slopeDen intercept ∧
    DepthAffinePairs (affineLower bands scale) (affineUpper bands scale)
      (affineOffset offsets) bands.length :=
  depthAffineCheck_sound bands offsets scale slopeNum slopeDen intercept accepted

#print axioms Pollenomics.depthAffineCheck_sound
