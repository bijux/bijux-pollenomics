import Pollenomics.Time.DepthAffine

open Pollenomics

example (lower upper offset : Nat → Int) (limit : Nat) :
    DepthAffineFeasible lower upper offset limit ↔ DepthAffinePairs lower upper offset limit :=
  depthAffine_feasible_iff_pairs lower upper offset limit

#print axioms Pollenomics.depthAffine_feasible_iff_pairs
