import Pollenomics.Methods.REVEALS.FinitePanelNormalization

open Pollenomics.FinitePanelNormalization

example (entries : List Entry) (scale total num den : Nat)
    (hn : 0 < num) (hd : 0 < den) (accepted : panelCheck entries scale total = true) :
    panelCheck (entries.map (fun e => productivityScaledEntry e num den))
      (num * scale) (den * total) = true :=
  panelCheck_productivityScaled entries scale total num den hn hd accepted

#print axioms Pollenomics.FinitePanelNormalization.panelCheck_productivityScaled
