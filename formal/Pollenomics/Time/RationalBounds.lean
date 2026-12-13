import Lean
namespace Pollenomics.RationalBounds

/-- A finite family of scaled integer lower bounds has a maximum after adjoining zero. -/
theorem max_lower (xs : List Int) :
    ∃ candidate : Int, 0 ≤ candidate ∧ (∀ x ∈ xs, x ≤ candidate) ∧
      (candidate = 0 ∨ candidate ∈ xs) := by
  induction xs with
  | nil => exact ⟨0, by omega, by simp, Or.inl rfl⟩
  | cons head tail ih =>
    obtain ⟨candidate, nonnegative, lower, source⟩ := ih
    by_cases before : head ≤ candidate
    · refine ⟨candidate, nonnegative, ?_, ?_⟩
      · intro x hx
        rcases List.mem_cons.mp hx with eq | inTail
        · subst x; exact before
        · exact lower x inTail
      · rcases source with zero | member
        · exact Or.inl zero
        · exact Or.inr (by simp [member])
    · have after : candidate ≤ head := by omega
      refine ⟨head, by omega, ?_, Or.inr (by simp)⟩
      intro x hx
      rcases List.mem_cons.mp hx with eq | inTail
      · subst x; exact Int.le_refl _
      · have h := lower x inTail; omega

/-- Integer-scaled bounds admit a nonnegative point iff no lower and upper cross. -/
theorem exists_scaled (lowers uppers : List Int) :
    (∃ slope : Int, 0 ≤ slope ∧ (∀ low ∈ lowers, low ≤ slope) ∧
      (∀ high ∈ uppers, slope ≤ high)) ↔
    (∀ high ∈ uppers, 0 ≤ high ∧ ∀ low ∈ lowers, low ≤ high) := by
  constructor
  · rintro ⟨slope, nonnegative, lower, upper⟩ high member
    constructor
    · have h := upper high member; omega
    · intro low hl
      have h1 := lower low hl
      have h2 := upper high member
      omega
  · intro bounds
    obtain ⟨candidate, nonnegative, lower, source⟩ := max_lower lowers
    refine ⟨candidate, nonnegative, lower, ?_⟩
    intro high member
    rcases source with zero | selected
    · rw [zero]
      exact (bounds high member).1
    · exact (bounds high member).2 candidate selected

/-- Positive common scaling preserves existence over all nonnegative rational slopes. -/
theorem exists_rational (lowers uppers : List Int) (scale : Int) (positive : 0 < scale) :
    (∃ p q : Int, 0 ≤ p ∧ 0 < q ∧
      (∀ low ∈ lowers, low * q ≤ p * scale) ∧
      (∀ high ∈ uppers, p * scale ≤ high * q)) ↔
    (∀ high ∈ uppers, 0 ≤ high ∧ ∀ low ∈ lowers, low ≤ high) := by
  constructor
  · rintro ⟨p, q, nonnegative, qPositive, lower, upper⟩ high member
    have pscale : 0 ≤ p * scale := Int.mul_nonneg nonnegative (Int.le_of_lt positive)
    have up := upper high member
    have zero : (0 : Int) * q ≤ high * q := by simp; omega
    have highNonnegative := Int.le_of_mul_le_mul_right zero qPositive
    constructor
    · simpa using highNonnegative
    · intro low hl
      exact Int.le_of_mul_le_mul_right (Int.le_trans (lower low hl) up) qPositive
  · intro bounds
    obtain ⟨slope, nonnegative, lower, upper⟩ := (exists_scaled lowers uppers).mpr bounds
    refine ⟨slope, scale, nonnegative, positive, ?_, ?_⟩
    · intro low member
      exact Int.mul_le_mul_of_nonneg_right (lower low member) (Int.le_of_lt positive)
    · intro high member
      exact Int.mul_le_mul_of_nonneg_right (upper high member) (Int.le_of_lt positive)
/-- A finite extrema certificate chooses a lower bound or zero and a present upper bound. -/
def certificate (lowers uppers : List Int) (scale maximum minimum : Int) (compatible : Bool) : Prop :=
  0 < scale ∧ 0 ≤ maximum ∧ (maximum = 0 ∨ maximum ∈ lowers) ∧
  (∀ x ∈ lowers, x ≤ maximum) ∧ minimum ∈ uppers ∧
  (∀ x ∈ uppers, minimum ≤ x) ∧ compatible = decide (maximum ≤ minimum)

instance (lowers uppers : List Int) (scale maximum minimum : Int) (compatible : Bool) :
    Decidable (certificate lowers uppers scale maximum minimum compatible) := by
  unfold certificate
  infer_instance

def check (lowers uppers : List Int) (scale maximum minimum : Int) (compatible : Bool) : Bool :=
  decide (certificate lowers uppers scale maximum minimum compatible)

/-- Accepted extrema decide existence of a nonnegative rational in every interval. -/
theorem check_sound (lowers uppers : List Int) (scale maximum minimum : Int) (compatible : Bool)
    (accepted : check lowers uppers scale maximum minimum compatible = true) :
    compatible = true ↔ ∃ p q : Int, 0 ≤ p ∧ 0 < q ∧
      (∀ low ∈ lowers, low*q ≤ p*scale) ∧ (∀ high ∈ uppers, p*scale ≤ high*q) := by
  have valid : certificate lowers uppers scale maximum minimum compatible := of_decide_eq_true accepted
  rcases valid with ⟨positive, nonnegative, selected, lower, minMember, upper, flag⟩
  rw [exists_rational lowers uppers scale positive]
  rw [flag, decide_eq_true_eq]
  constructor
  · intro bound high hhigh
    have hmin := upper high hhigh
    constructor
    · omega
    · intro low hlow
      have hl := lower low hlow
      omega
  · intro allBounds
    have h := allBounds minimum minMember
    rcases selected with zero | member
    · rw [zero]; exact h.1
    · exact h.2 maximum member

end Pollenomics.RationalBounds
