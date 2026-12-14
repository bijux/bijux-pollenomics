import Pollenomics.Statistics.AngularJoint
open Pollenomics.AngularJoint
example (weights : List (Nat × Int)) (xs : List ResponseChoice) (target : Nat → Int) (mass threshold : Int)
    (accepted : Pollenomics.AngularMask.check ((xs.map (projectedChoice weights)).map Pollenomics.AngularMask.Choice.sector) mass threshold = true)
    (bounds : ∀ x ∈ xs, 0 ≤ x.other ∧ x.other ≤ x.capacity)
    (massEqual : Pollenomics.AngularMask.otherMass (xs.map (projectedChoice weights)) = mass)
    (separates : Pollenomics.AngularMask.selectedScore (xs.map (projectedChoice weights)) < dot weights target) :
    ¬ (∀ w ∈ weights, target w.1 = response xs w.1) :=
  separation_excludes weights xs target mass threshold accepted bounds massEqual separates
#print axioms Pollenomics.AngularJoint.separation_excludes
