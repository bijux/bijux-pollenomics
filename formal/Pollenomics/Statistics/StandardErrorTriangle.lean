import Lean

namespace Pollenomics

/-- Exact scaled tolerances for nonnegative three-component standard errors. -/
theorem triangle_envelope_iff (a b c e : Int)
    (ha : 0 ≤ a) (hb : 0 ≤ b) (hc : 0 ≤ c) (he : 0 ≤ e) :
    (a ≤ b + c + 3 * e ∧ b ≤ a + c + 3 * e ∧ c ≤ a + b + 3 * e) ↔
    ∃ x y z : Int,
      0 ≤ x ∧ 0 ≤ y ∧ 0 ≤ z ∧
      3*a - 3*e ≤ x ∧ x ≤ 3*a + 3*e ∧
      3*b - 3*e ≤ y ∧ y ≤ 3*b + 3*e ∧
      3*c - 3*e ≤ z ∧ z ≤ 3*c + 3*e ∧
      x ≤ y + z ∧ y ≤ x + z ∧ z ≤ x + y := by
  constructor
  · rintro ⟨ab, ba, ca⟩
    have maxima : a ≥ b ∧ a ≥ c ∨ b ≥ a ∧ b ≥ c ∨ c ≥ a ∧ c ≥ b := by
      rcases Int.le_total a b with hab | hba
      · rcases Int.le_total b c with hbc | hcb
        · exact Or.inr (Or.inr ⟨Int.le_trans hab hbc, hbc⟩)
        · exact Or.inr (Or.inl ⟨hab, hcb⟩)
      · rcases Int.le_total a c with hac | hca
        · exact Or.inr (Or.inr ⟨hac, Int.le_trans hba hac⟩)
        · exact Or.inl ⟨hba, hca⟩
    rcases maxima with hat | hbt | hct
    · by_cases h : a ≤ b + c
      · exact ⟨3*a, 3*b, 3*c, by omega, by omega, by omega, by omega,
        by omega, by omega, by omega, by omega,
        by omega, by omega, by omega, by omega⟩
      · exact ⟨2*a+b+c, a+2*b-c, a-b+2*c, by omega, by omega, by omega, by omega,
        by omega, by omega, by omega, by omega,
        by omega, by omega, by omega, by omega⟩
    · by_cases h : b ≤ a + c
      · exact ⟨3*a, 3*b, 3*c, by omega, by omega, by omega, by omega,
        by omega, by omega, by omega, by omega,
        by omega, by omega, by omega, by omega⟩
      · exact ⟨2*a+b-c, a+2*b+c, -a+b+2*c, by omega, by omega, by omega, by omega,
        by omega, by omega, by omega, by omega,
        by omega, by omega, by omega, by omega⟩
    · by_cases h : c ≤ a + b
      · exact ⟨3*a, 3*b, 3*c, by omega, by omega, by omega, by omega,
        by omega, by omega, by omega, by omega,
        by omega, by omega, by omega, by omega⟩
      · exact ⟨2*a-b+c, -a+2*b+c, a+b+2*c, by omega, by omega, by omega, by omega,
        by omega, by omega, by omega, by omega,
        by omega, by omega, by omega, by omega⟩
  · rintro ⟨x,y,z,h⟩
    exact ⟨by omega, by omega, by omega⟩


/-- Check the finite decimal triangle envelope under a caller-supplied decision. -/
def triangleEnvelopeCheck (a b c e : Int) (notExcluded : Bool) : Bool :=
  decide (0 ≤ a ∧ 0 ≤ b ∧ 0 ≤ c ∧ 0 ≤ e ∧
    notExcluded = decide (a ≤ b+c+3*e ∧ b ≤ a+c+3*e ∧ c ≤ a+b+3*e))

/-- Accepted decisions match the exact non-exclusion inequalities. -/
theorem triangleEnvelopeCheck_disposition (a b c e : Int) (notExcluded : Bool)
    (accepted : triangleEnvelopeCheck a b c e notExcluded = true) :
    0 ≤ a ∧ 0 ≤ b ∧ 0 ≤ c ∧ 0 ≤ e ∧
      (notExcluded = true ↔ a ≤ b+c+3*e ∧ b ≤ a+c+3*e ∧ c ≤ a+b+3*e) := by
  change decide (0 ≤ a ∧ 0 ≤ b ∧ 0 ≤ c ∧ 0 ≤ e ∧
    notExcluded = decide (a ≤ b+c+3*e ∧ b ≤ a+c+3*e ∧ c ≤ a+b+3*e)) = true at accepted
  obtain ⟨ha,hb,hc,he,h⟩ := of_decide_eq_true accepted
  refine ⟨ha,hb,hc,he,?_⟩
  rw [h]
  simp

/-- Accepted positive decisions admit exact nonnegative third-scaled witnesses. -/
theorem triangleEnvelopeCheck_sound (a b c e : Int)
    (accepted : triangleEnvelopeCheck a b c e true = true) :
    ∃ x y z : Int,
      0 ≤ x ∧ 0 ≤ y ∧ 0 ≤ z ∧
      3*a - 3*e ≤ x ∧ x ≤ 3*a + 3*e ∧
      3*b - 3*e ≤ y ∧ y ≤ 3*b + 3*e ∧
      3*c - 3*e ≤ z ∧ z ≤ 3*c + 3*e ∧
      x ≤ y + z ∧ y ≤ x + z ∧ z ≤ x + y := by
  change decide (0 ≤ a ∧ 0 ≤ b ∧ 0 ≤ c ∧ 0 ≤ e ∧
    true = decide (a ≤ b+c+3*e ∧ b ≤ a+c+3*e ∧ c ≤ a+b+3*e)) = true at accepted
  obtain ⟨ha,hb,hc,he,h⟩ := of_decide_eq_true accepted
  have valid : a ≤ b+c+3*e ∧ b ≤ a+c+3*e ∧ c ≤ a+b+3*e := by
    apply of_decide_eq_true
    exact h.symm
  exact (triangle_envelope_iff a b c e ha hb hc he).mp valid

end Pollenomics
