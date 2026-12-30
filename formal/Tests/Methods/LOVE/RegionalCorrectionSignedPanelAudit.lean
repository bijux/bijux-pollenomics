import Pollenomics.Methods.LOVE.RegionalCorrection

open Pollenomics

private def sourceFactors : List RegionalCorrectionFactor :=
  [⟨"Betula", 2, 4, 3, 8, 8⟩, ⟨"Ulmus", 1, 2, 2, 2, 8⟩]

private def signedFactors : List LoveSignedPanel.Entry :=
  [⟨"Betula", 1, 8, -14⟩, ⟨"Ulmus", 3, 2, 46⟩]

example : regionalCorrectionSignedPanelCheck ["Betula", "Ulmus"]
    sourceFactors 8 signedFactors 4 10 8 = true := by decide
example : regionalCorrectionSignedPanelCheck ["Betula", "Ulmus"]
    sourceFactors 8 signedFactors.reverse 4 10 8 = false := by decide
example : regionalCorrectionSignedPanelCheck ["Betula", "Ulmus"] sourceFactors 8
    [⟨"Betula", 1, 7, -10⟩, ⟨"Ulmus", 3, 3, 42⟩] 4 10 8 = false := by decide

#print axioms Pollenomics.regionalCorrectionSignedPanel_closes
