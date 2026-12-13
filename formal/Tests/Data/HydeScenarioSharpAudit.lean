import Pollenomics.Data.HydeScenarioSupport

open Pollenomics.HydeScenarioSupport

example : lowerZeros (nestedSupport 5 1 3 2) = 1 := by decide
example : violations (nestedSupport 5 1 3 2) = 2 := by decide
#print axioms Pollenomics.HydeScenarioSupport.sharp
