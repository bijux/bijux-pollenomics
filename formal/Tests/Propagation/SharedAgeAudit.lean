import Pollenomics.Propagation.SharedAge

open Pollenomics

example (scale : Nat) (points : List SharedAgePoint) (a b : SharedAgePoint)
    (ha : a ∈ points) (hb : b ∈ points) (accepted : sharedAgeCheck scale points = true)
    (observation : a.observation = b.observation) (claim : a.claim = b.claim) :
    0 < scale ∧ a.age = b.age := by
  exact sharedAgeCheck_sound scale points a b ha hb accepted observation claim

example : sharedAgeCheck 4 [⟨"sample", "claim", 22401⟩, ⟨"sample", "claim", 22000⟩] = false := by decide
example : sharedAgeCheck 4 [⟨"sample", "claim", 22401⟩, ⟨"other", "claim", 22000⟩] = true := by decide
example : sharedAgeCheck 0 [⟨"sample", "claim", 1⟩] = false := by decide

#print axioms Pollenomics.sharedAgeCheck_sound
