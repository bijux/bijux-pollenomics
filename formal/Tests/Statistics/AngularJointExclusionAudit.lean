import Pollenomics.Statistics.AngularJoint
open Pollenomics.AngularJoint
example (first second : Int) (hf : 0 ≤ first ∧ first ≤ 5) (hs : 0 ≤ second ∧ second ≤ 5)
    (mass : first+second = 5) :
    ¬ (∀ w ∈ twoSectorContrast, twoAxisTarget w.1 = response (twoSectorAllocation first second) w.1) :=
  marginal_box_excludes_all first second hf hs mass
#print axioms Pollenomics.AngularJoint.marginal_box_excludes_all
