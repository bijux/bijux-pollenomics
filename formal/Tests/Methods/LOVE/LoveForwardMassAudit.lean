import Pollenomics.Methods.LOVE.ForwardMass
open Pollenomics

example (c p k : Nat) : c * p * (0 * k) = 0 := forward_zero_fraction c p k
example (c p f : Nat) : c * p * (f * 0) = 0 := forward_zero_kernel c p f
example : forwardMassCheck [] [] [] 0 = false := by decide
example (rings : List ForwardRing) (taxa : List ForwardTaxon) (masses : List Nat)
    (denominator : Nat) (accepted : forwardMassCheck rings taxa masses denominator = true) :
    masses.length = taxa.length ∧ masses.sum = denominator ∧ 0 < denominator :=
  forwardMassCheck_closure rings taxa masses denominator accepted
#print axioms Pollenomics.forwardMassCheck_closure
