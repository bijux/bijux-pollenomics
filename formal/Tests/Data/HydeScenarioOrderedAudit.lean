import Pollenomics.Data.HydeScenarioSupport

open Pollenomics.HydeScenarioSupport

def orderedExample : OrderedPoint Nat := ⟨1, 0, 0⟩
example : supportViolation (orderedMask orderedExample) = true := by decide
example : orderedViolation orderedExample = true := by decide
#print axioms Pollenomics.HydeScenarioSupport.ordered_numeric_bound
