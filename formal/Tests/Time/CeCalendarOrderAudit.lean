import Pollenomics.Time.NativeCalendarOrder
open Pollenomics
example (scale : Nat) (first last : Int) :
    first < last ↔ 1950 * (scale : Int) - last < 1950 * (scale : Int) - first := by
  exact ce_calendar_order scale first last
#print axioms Pollenomics.ce_calendar_order
