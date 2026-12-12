import Lean

namespace Pollenomics

/-- System 0 is CE; 1 is BCE; 2 is calibrated BP. -/
def nativeDirection (system : Nat) (first last : Int) : String :=
  if first = last then "point"
  else if (system = 0 ∧ first < last) ∨ (system ≠ 0 ∧ first > last) then
    "older_to_younger"
  else "younger_to_older"

/-- All endpoints share the positive scale supplied by the caller. -/
def nativeCalendarOrderCheck (system scale : Nat) (first last : Int)
    (reported : String) : Bool :=
  decide (0 < scale ∧ system ≤ 2 ∧
    (if system = 2 then 0 ≤ first ∧ 0 ≤ last else 0 < first ∧ 0 < last) ∧
    reported = nativeDirection system first last)

/-- A passing finite record agrees with the declared native endpoint order. -/
theorem nativeCalendarOrderCheck_sound (system scale : Nat) (first last : Int)
    (reported : String)
    (accepted : nativeCalendarOrderCheck system scale first last reported = true) :
    0 < scale ∧ system ≤ 2 ∧
      (if system = 2 then 0 ≤ first ∧ 0 ≤ last else 0 < first ∧ 0 < last) ∧
      reported = nativeDirection system first last := by
  exact of_decide_eq_true accepted

/-- CE-to-BP conversion reverses order at every exact common scale. -/
theorem ce_calendar_order (scale : Nat) (first last : Int) :
    first < last ↔ 1950 * (scale : Int) - last < 1950 * (scale : Int) - first := by
  simp only [Int.sub_eq_add_neg, Int.add_lt_add_iff_left, Int.neg_lt_neg_iff]

/-- BCE-to-BP conversion preserves order at every exact common scale. -/
theorem bce_calendar_order (scale : Nat) (first last : Int) :
    first < last ↔ 1949 * (scale : Int) + first < 1949 * (scale : Int) + last := by
  simp only [Int.add_lt_add_iff_left]

end Pollenomics
