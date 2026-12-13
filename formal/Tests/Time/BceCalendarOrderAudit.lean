import Pollenomics.Time.NativeCalendarOrder
open Pollenomics
example (scale : Nat) (first last : Int) :
    first < last ↔ 1949 * (scale : Int) + first < 1949 * (scale : Int) + last := by
  exact bce_calendar_order scale first last
#print axioms Pollenomics.bce_calendar_order
