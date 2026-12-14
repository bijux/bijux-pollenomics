import Pollenomics.Statistics.AngularJoint
open Pollenomics.AngularJoint
example (weights : List (Nat × Int)) (xs : List ResponseChoice)
    (target : Nat → Int) (mass : Int) (accepted : primalCheck weights xs target mass = true) :
    primalCertificate weights xs target mass := primal_check_sound weights xs target mass accepted
#print axioms Pollenomics.AngularJoint.primal_check_sound
