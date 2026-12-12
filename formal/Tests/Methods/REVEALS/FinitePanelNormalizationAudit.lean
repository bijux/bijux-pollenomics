import Pollenomics.Methods.REVEALS.FinitePanelNormalization

open Pollenomics.FinitePanelNormalization

example : panelCheck [⟨"a", 2, 1, 1, 1, 1, 2, 2, 3⟩,
                      ⟨"b", 1, 1, 1, 1, 1, 1, 1, 3⟩] 1 3 = true := by decide
example : panelCheck [⟨"a", 2, 1, 1, 1, 1, 2, 2, 3⟩,
                      ⟨"a", 1, 1, 1, 1, 1, 1, 1, 3⟩] 1 3 = false := by decide
example : panelCheck [⟨"a", 0, 1, 1, 1, 1, 0, 0, 1⟩] 1 0 = false := by decide
example : panelCheck [⟨"a", 2, 1, 1, 0, 1, 2, 1, 1⟩] 1 2 = false := by decide

#print axioms Pollenomics.FinitePanelNormalization.panelCheck_sound
