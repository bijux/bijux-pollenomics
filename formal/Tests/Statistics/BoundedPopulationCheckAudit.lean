import Pollenomics.Statistics.BoundedPopulationVariance
open Pollenomics.BoundedPopulationVariance
example : check 50 50 1 = true := by decide
example : check 50 51 1 = false := by decide
example : check 0 0 1 = true := by decide
example : check 100 0 1 = true := by decide
#print axioms Pollenomics.BoundedPopulationVariance.check_sound

-- An equal two-point law at the endpoints attains the population bound.
example : weightSum [(1, 0), (1, 100)] = 2 := by decide
example : valueSum [(1, 0), (1, 100)] = 100 := by decide
example : 100 * 100 = weightSum [(1, 0), (1, 100)] * squareSum [(1, 0), (1, 100)] - valueSum [(1, 0), (1, 100)] * valueSum [(1, 0), (1, 100)] := by decide
example : check 100 100 2 = true := by decide
