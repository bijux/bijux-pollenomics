import Pollenomics.Time.NativeCalendarOrder
open Pollenomics

example (system scale : Nat) (first last : Int) (reported : String)
    (accepted : nativeCalendarOrderCheck system scale first last reported = true) :
    0 < scale ∧ system ≤ 2 ∧
      (if system = 2 then 0 ≤ first ∧ 0 ≤ last else 0 < first ∧ 0 < last) ∧
      reported = nativeDirection system first last := by
  exact nativeCalendarOrderCheck_sound system scale first last reported accepted

example : nativeCalendarOrderCheck 0 1 1801 1805 "older_to_younger" = true := by decide
example : nativeCalendarOrderCheck 0 1 1801 1805 "younger_to_older" = false := by decide
example : nativeCalendarOrderCheck 1 1 1801 1805 "younger_to_older" = true := by decide
example : nativeCalendarOrderCheck 2 1 0 0 "point" = true := by decide
example : nativeCalendarOrderCheck 0 0 1801 1805 "older_to_younger" = false := by decide

#print axioms Pollenomics.nativeCalendarOrderCheck_sound
