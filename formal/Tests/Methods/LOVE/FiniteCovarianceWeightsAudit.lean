import Pollenomics.Methods.LOVE.FiniteCovarianceWeights

open Pollenomics.FiniteCovarianceWeights

example : (align [(-1, 2), (2, 3)]).1 = 6 := by decide
example : ((align [(-1, 2), (2, 3)]).2.map Weight.scaled) = [-3, 4] := by decide

#print axioms Pollenomics.FiniteCovarianceWeights.checked_scaled_quadratic
