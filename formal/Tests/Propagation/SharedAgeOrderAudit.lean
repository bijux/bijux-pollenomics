import Pollenomics.Propagation.SharedAge

open Pollenomics

example (scale : Nat) (points : List SharedAgePoint) (first last : SharedAgePoint)
    (middle : Int) (hfirst : first ∈ points) (hlast : last ∈ points)
    (accepted : sharedAgeCheck scale points = true)
    (observation : first.observation = last.observation) (claim : first.claim = last.claim)
    (older : first.age > middle) (younger : middle > last.age) : False := by
  exact sharedAgeCheck_no_strict_cycle scale points first last middle hfirst hlast accepted
    observation claim older younger

#print axioms Pollenomics.sharedAgeCheck_no_strict_cycle
