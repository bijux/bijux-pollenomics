import Pollenomics.Methods.REVEALS.SharedPPEDirection

namespace Pollenomics.TwoTaxonResponseRatio

/-- Cross multiplication gives the direction of two inverse-response shares. -/
theorem share_direction (a b c d younger older denominator : Nat)
    (positive : 0 < denominator) :
    (a * denominator) * (c * denominator + d * older) <
      (c * denominator) * (a * denominator + b * younger) ↔
      (a * d) * older < (c * b) * younger := by
  rw [Pollenomics.twoTaxonShareDirection (a * denominator) (b * younger)
    (c * denominator) (d * older)]
  have left : (a * denominator) * (d * older) = denominator * ((a * d) * older) := by
    simp [Nat.mul_left_comm, Nat.mul_comm]
  have right : (c * denominator) * (b * younger) = denominator * ((c * b) * younger) := by
    simp [Nat.mul_left_comm, Nat.mul_comm]
  rw [left, right]
  constructor
  · intro h
    by_cases smaller : (a * d) * older < (c * b) * younger
    · exact smaller
    · have ordering : (c * b) * younger ≤ (a * d) * older := Nat.le_of_not_gt smaller
      have reversed := Nat.mul_le_mul_left denominator ordering
      exact False.elim (Nat.not_lt_of_ge reversed h)
  · intro h
    exact Nat.mul_lt_mul_of_pos_left h positive

/-- An endpoint margin implies strict ordering throughout the represented box.

The integer ratios share a positive denominator, omitted because it cancels.
`ad` and `cb` are the two count cross-products. The assumptions bound each
window's positive effective response ratio between nine and eleven tenths of
one positive common baseline. -/
theorem robust_direction (ad cb younger older base : Nat)
    (basePos : 0 < base)
    (oldLower : 9 * base ≤ 10 * older)
    (youngUpper : 10 * younger ≤ 11 * base)
    (margin : 11 * cb < 9 * ad) :
    cb * younger < ad * older := by
  have p : 9 * (ad * base) ≤ 10 * (ad * older) := by
    simpa [Nat.mul_assoc, Nat.mul_left_comm, Nat.mul_comm] using Nat.mul_le_mul_left ad oldLower
  have q : 10 * (cb * younger) ≤ 11 * (cb * base) := by
    simpa [Nat.mul_assoc, Nat.mul_left_comm, Nat.mul_comm] using Nat.mul_le_mul_left cb youngUpper
  have s : 11 * (cb * base) < 9 * (ad * base) := by
    simpa [Nat.mul_assoc, Nat.mul_left_comm, Nat.mul_comm] using Nat.mul_lt_mul_of_pos_right margin basePos
  omega

/-- Classify a strict robust direction, reversible extremes, or a boundary. -/
def classify (ad cb : Nat) : Nat :=
  if 11 * cb < 9 * ad then 1
  else if 11 * ad < 9 * cb then 2
  else if 9 * ad < 11 * cb ∧ 9 * cb < 11 * ad then 3
  else 0

/-- Bind each classification to its explicit strict margin. -/
def classification (ad cb expected : Nat) : Prop :=
  expected = classify ad cb ∧
    (expected = 1 → 11 * cb < 9 * ad) ∧
    (expected = 2 → 11 * ad < 9 * cb) ∧
    (expected = 3 → 9 * ad < 11 * cb ∧ 9 * cb < 11 * ad)

instance (ad cb expected : Nat) : Decidable (classification ad cb expected) := by
  unfold classification
  infer_instance

/-- Check nonempty panels, a positive represented baseline and classification. -/
def check (a b c d base denominator expected : Nat) : Bool :=
  decide (0 < a + b ∧ 0 < c + d ∧ 0 < base ∧ 0 < denominator ∧
    classification (a * d) (c * b) expected)

/-- Accepted classification applies to the supplied count cross-products. -/
theorem check_sound (a b c d base denominator expected : Nat)
    (accepted : check a b c d base denominator expected = true) :
    0 < a + b ∧ 0 < c + d ∧ 0 < base ∧ 0 < denominator ∧
      classification (a * d) (c * b) expected := by
  exact of_decide_eq_true accepted

/-- A reversible classification exhibits opposite strict endpoint orderings. -/
theorem reversible_endpoints (ad cb base : Nat) (basePos : 0 < base)
    (first : 9 * ad < 11 * cb) (second : 9 * cb < 11 * ad) :
    ad * (9 * base) < cb * (11 * base) ∧
      cb * (9 * base) < ad * (11 * base) := by
  constructor
  · simpa [Nat.mul_assoc, Nat.mul_left_comm, Nat.mul_comm] using
      Nat.mul_lt_mul_of_pos_right first basePos
  · simpa [Nat.mul_assoc, Nat.mul_left_comm, Nat.mul_comm] using
      Nat.mul_lt_mul_of_pos_right second basePos

/-- A checked positive class holds throughout the represented ratio box. -/
theorem checked_up (a b c d base den younger older : Nat)
    (accepted : check a b c d base den 1 = true)
    (oldLower : 9 * base ≤ 10 * older)
    (youngUpper : 10 * younger ≤ 11 * base) :
    (c * b) * younger < (a * d) * older := by
  obtain ⟨_, _, basePos, _, checked⟩ := check_sound a b c d base den 1 accepted
  have margin := checked.2.1 rfl
  exact robust_direction (a*d) (c*b) younger older base basePos oldLower youngUpper margin

/-- A checked negative class holds throughout the represented ratio box. -/
theorem checked_down (a b c d base den younger older : Nat)
    (accepted : check a b c d base den 2 = true)
    (youngLower : 9 * base ≤ 10 * younger)
    (oldUpper : 10 * older ≤ 11 * base) :
    (a * d) * older < (c * b) * younger := by
  obtain ⟨_, _, basePos, _, checked⟩ := check_sound a b c d base den 2 accepted
  have margin := checked.2.2.1 rfl
  exact robust_direction (c*b) (a*d) older younger base basePos youngLower oldUpper margin

/-- A checked reversible class has opposite strict endpoint orderings. -/
theorem checked_crossing (a b c d base den : Nat)
    (accepted : check a b c d base den 3 = true) :
    (a*d) * (9*base) < (c*b) * (11*base) ∧
      (c*b) * (9*base) < (a*d) * (11*base) := by
  obtain ⟨_, _, basePos, _, checked⟩ := check_sound a b c d base den 3 accepted
  have margins := checked.2.2.2 rfl
  exact reversible_endpoints (a*d) (c*b) base basePos margins.1 margins.2

end Pollenomics.TwoTaxonResponseRatio
