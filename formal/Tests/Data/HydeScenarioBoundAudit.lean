import Pollenomics.Data.HydeScenarioSupport

open Pollenomics.HydeScenarioSupport

example : zeroBound 2772 2908 2931 = 159 := by decide
example : zeroBound 4201 4203 4201 = 2 := by decide
example : zeroBound 3 2 1 = 0 := by decide
#print axioms Pollenomics.HydeScenarioSupport.numeric_bound
