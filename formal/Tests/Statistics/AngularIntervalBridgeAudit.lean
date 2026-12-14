import Pollenomics.Statistics.AngularInterval
open Pollenomics.AngularInterval
example (pieces : List Piece) :
    Pollenomics.AngularMask.selectedMass (pieces.map angularChoice) = totalMass pieces ∧
      Pollenomics.AngularMask.selectedScore (pieces.map angularChoice) = totalScore pieces :=
  angular_mass_and_score pieces
#print axioms Pollenomics.AngularInterval.angular_mass_and_score
