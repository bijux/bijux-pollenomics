import Pollenomics.Data.HydeScenarioSupport

open Pollenomics.HydeScenarioSupport

def examplePoints : List Point := [⟨1, 0, 0⟩, ⟨0, 1, 0⟩, ⟨0, 0, 0⟩]
example : check examplePoints 3 2 2 3 2 1 = true := by decide
example : check examplePoints 3 2 2 2 2 1 = false := by decide
example : check examplePoints 3 2 2 3 1 1 = false := by decide
#print axioms Pollenomics.HydeScenarioSupport.check_sound
