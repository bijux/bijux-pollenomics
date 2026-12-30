import Pollenomics.Methods.REVEALS.FinitePanelNormalization

open Pollenomics.FinitePanelNormalization

example : panelCheck [⟨"a", 2, 1, 1, 1, 1, 2, 2, 3⟩,
                      ⟨"b", 1, 1, 1, 1, 1, 1, 1, 3⟩] 1 3 = true := by decide
example : panelCheck [⟨"a", 2, 1, 1, 1, 1, 2, 2, 3⟩,
                      ⟨"a", 1, 1, 1, 1, 1, 1, 1, 3⟩] 1 3 = false := by decide
example : panelCheck [⟨"a", 0, 1, 1, 1, 1, 0, 0, 1⟩] 1 0 = false := by decide
example : panelCheck [⟨"a", 2, 1, 1, 0, 1, 2, 1, 1⟩] 1 2 = false := by decide

#print axioms Pollenomics.FinitePanelNormalization.panelCheck_sound

example (entries : List Entry) (scale total num den : Nat)
    (hn : 0 < num) (hd : 0 < den) (accepted : panelCheck entries scale total = true) :
    panelCheck (entries.map (fun e => productivityScaledEntry e num den))
      (num * scale) (den * total) = true :=
  panelCheck_productivityScaled entries scale total num den hn hd accepted

#print axioms Pollenomics.FinitePanelNormalization.panelCheck_productivityScaled
