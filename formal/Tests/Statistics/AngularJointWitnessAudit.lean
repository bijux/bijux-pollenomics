import Pollenomics.Statistics.AngularJoint
open Pollenomics.AngularJoint
example : primalCheck twoSectorContrast twoSectorChoices twoAxisAchieved 5 = true := feasible_allocation_accepted
#print axioms Pollenomics.AngularJoint.feasible_allocation_accepted
