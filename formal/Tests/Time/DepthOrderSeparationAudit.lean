import Pollenomics.Time.DepthOrder

open Pollenomics

example (a b : ChronBand) (aValid : a.lower ≤ a.upper) (bValid : b.lower ≤ b.upper) :
    ChronSeparate a b ↔ (∀ x y : Int, ChronHit a x → ChronHit b y → x < y) :=
  chron_separation_iff_all_choices a b aValid bValid

#print axioms Pollenomics.chron_separation_iff_all_choices
