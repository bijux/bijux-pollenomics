import Pollenomics.Methods.LOVE.RegionalCorrection

open Pollenomics

private def sourceFactors : List RegionalCorrectionFactor :=
  [⟨"Betula", 2, 4, 3, 8, 8⟩, ⟨"Ulmus", 1, 2, 2, 2, 8⟩]

example : regionalCorrectionFactorsCheck ["Betula", "Ulmus"] sourceFactors 8 = true := by decide
example : regionalCorrectionFactorsCheck ["Ulmus", "Betula"] sourceFactors 8 = false := by decide
example : regionalCorrectionFactorsCheck ["Betula", "Ulmus"] (sourceFactors.take 1) 8 = false := by decide
example : regionalCorrectionFactorsCheck ["Betula", "Ulmus"] sourceFactors 6 = false := by decide
example : regionalCorrectionFactorsCheck ["Betula"]
    [⟨"Betula", 2, 4, 0, 0, 1⟩] 0 = false := by decide
example : regionalCorrectionFactorsCheck [""]
    [⟨"", 2, 4, 3, 8, 6⟩] 6 = false := by decide

#print axioms Pollenomics.regionalCorrectionFactors_sound
