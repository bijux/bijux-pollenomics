import Pollenomics.Statistics.AngularJoint
open Pollenomics.AngularJoint
example (weights : List (Nat × Int)) (xs : List ResponseChoice) (target : Nat → Int) (mass threshold : Int)
    (primal : primalCheck weights xs target mass = true)
    (dual : Pollenomics.AngularMask.check ((xs.map (projectedChoice weights)).map Pollenomics.AngularMask.Choice.sector) mass threshold = true)
    (separates : Pollenomics.AngularMask.selectedScore (xs.map (projectedChoice weights)) < dot weights target) : False :=
  primal_dual_exclusive weights xs target mass threshold primal dual separates
#print axioms Pollenomics.AngularJoint.primal_dual_exclusive
