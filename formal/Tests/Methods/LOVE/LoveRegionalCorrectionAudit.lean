import Pollenomics.Methods.LOVE.RegionalCorrection
open Pollenomics

example (terms : List Nat) (n d r u : Nat)
    (accepted : regionalCorrectionCheck terms n d r u = true) :
    terms ≠ [] ∧ d = terms.sum ∧ 0 < d ∧ 0 < u ∧ r * d = n * u := by
  exact regionalCorrectionCheck_sound terms n d r u accepted

example : regionalCorrectionCheck [1, 2] 2 3 2 3 = true := by decide
example : regionalCorrectionCheck [1, 2] 2 2 2 3 = false := by decide
example : regionalCorrectionCheck [] 0 0 0 1 = false := by decide
#print axioms Pollenomics.regionalCorrectionCheck_sound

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

example : FiniteCovariance.total [0, 1] (fun i =>
    ([1, 3][i]?.getD 0 : Int) * 18 - ([8, 2][i]?.getD 0 : Int) * 4) = 32 := by decide
example : (1 : Int) * 18 - 8 * 4 < 0 := by decide

#print axioms Pollenomics.regionalCorrectionFactors_sound
#print axioms Pollenomics.regionalCorrection_signedClosure
