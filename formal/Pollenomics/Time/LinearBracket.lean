import Lean

namespace Pollenomics

/-- Cross-multiplied linear interpolation for one already-decoded common scale. -/
def LinearBracketValid (lower upper point meanLower meanUpper meanOut sigmaLower sigmaUpper sigmaOut : Int) : Prop :=
  lower < upper ∧ lower ≤ point ∧ point ≤ upper ∧
  (upper - lower) * meanOut = (upper - point) * meanLower + (point - lower) * meanUpper ∧
  (upper - lower) * sigmaOut = (upper - point) * sigmaLower + (point - lower) * sigmaUpper

instance (l u x ml mu m sl su s : Int) : Decidable (LinearBracketValid l u x ml mu m sl su s) := by
  unfold LinearBracketValid
  infer_instance

def linearBracketCheck (l u x ml mu m sl su s : Int) : Bool :=
  decide (LinearBracketValid l u x ml mu m sl su s)

/-- Acceptance establishes ordering and both exact interpolation equations. -/
theorem linearBracketCheck_sound (l u x ml mu m sl su s : Int)
    (accepted : linearBracketCheck l u x ml mu m sl su s = true) :
    LinearBracketValid l u x ml mu m sl su s := by
  change decide (LinearBracketValid l u x ml mu m sl su s) = true at accepted
  exact of_decide_eq_true accepted

theorem linearBracket_unique (l u x ml mu m₁ m₂ sl su s₁ s₂ : Int)
    (first : LinearBracketValid l u x ml mu m₁ sl su s₁)
    (second : LinearBracketValid l u x ml mu m₂ sl su s₂) :
    m₁ = m₂ ∧ s₁ = s₂ := by
  have ordered := first.1
  have nonzero : u - l ≠ 0 := by omega
  constructor
  · exact Int.eq_of_mul_eq_mul_left nonzero (first.2.2.2.1.trans second.2.2.2.1.symm)
  · exact Int.eq_of_mul_eq_mul_left nonzero (first.2.2.2.2.trans second.2.2.2.2.symm)

theorem linearBracket_uncertainty_nonnegative (l u x ml mu m sl su s : Int)
    (valid : LinearBracketValid l u x ml mu m sl su s)
    (lower_nonnegative : 0 ≤ sl) (upper_nonnegative : 0 ≤ su) : 0 ≤ s := by
  have ordered := valid.1
  have lo := valid.2.1
  have hi := valid.2.2.1
  have equation := valid.2.2.2.2
  have width : 0 < u - l := by omega
  have left : 0 ≤ u - x := by omega
  have right : 0 ≤ x - l := by omega
  have total : 0 ≤ (u - x) * sl + (x - l) * su :=
    Int.add_nonneg (Int.mul_nonneg left lower_nonnegative) (Int.mul_nonneg right upper_nonnegative)
  by_cases nonnegative : 0 ≤ s
  · exact nonnegative
  · have negative : s < 0 := by omega
    have product_negative : (u - l) * s < 0 := Int.mul_neg_of_pos_of_neg width negative
    omega

theorem weighted_interpolation_between (wl wr a b out : Int)
    (left_nonnegative : 0 ≤ wl) (right_nonnegative : 0 ≤ wr)
    (positive : 0 < wl + wr) (ordered : a ≤ b)
    (equation : (wl + wr) * out = wl * a + wr * b) :
    a ≤ out ∧ out ≤ b := by
  have right_bound : wr * a ≤ wr * b := Int.mul_le_mul_of_nonneg_left ordered right_nonnegative
  have left_bound : wl * a ≤ wl * b := Int.mul_le_mul_of_nonneg_left ordered left_nonnegative
  constructor
  · apply Int.le_of_mul_le_mul_left (a := wl + wr) ?_ positive
    rw [Int.add_mul, equation]
    omega
  · apply Int.le_of_mul_le_mul_left (a := wl + wr) ?_ positive
    rw [equation, Int.add_mul]
    omega

theorem linearBracket_between (l u x a b out : Int)
    (ordered_axis : l < u) (lower_point : l ≤ x) (upper_point : x ≤ u)
    (equation : (u - l) * out = (u - x) * a + (x - l) * b) :
    min a b ≤ out ∧ out ≤ max a b := by
  have left : 0 ≤ u - x := by omega
  have right : 0 ≤ x - l := by omega
  have sum : (u - x) + (x - l) = u - l := by omega
  have positive : 0 < (u - x) + (x - l) := by omega
  by_cases order : a ≤ b
  · have result := weighted_interpolation_between (u - x) (x - l) a b out left right positive order (by rw [sum]; exact equation)
    simpa [Int.min_eq_left order, Int.max_eq_right order] using result
  · have reverse : b ≤ a := by omega
    have sum_reverse : x - l + (u - x) = u - l := by omega
    have swapped : (x - l + (u - x)) * out = (x - l) * b + (u - x) * a := by
      rw [sum_reverse, Int.add_comm ((x - l) * b)]
      exact equation
    have result := weighted_interpolation_between (x - l) (u - x) b a out right left (by omega) reverse swapped
    simpa [Int.min_eq_right reverse, Int.max_eq_left reverse] using result

theorem linearBracket_values_between (l u x ml mu m sl su s : Int)
    (valid : LinearBracketValid l u x ml mu m sl su s) :
    (min ml mu ≤ m ∧ m ≤ max ml mu) ∧ (min sl su ≤ s ∧ s ≤ max sl su) := by
  exact ⟨linearBracket_between l u x ml mu m valid.1 valid.2.1 valid.2.2.1 valid.2.2.2.1,
    linearBracket_between l u x sl su s valid.1 valid.2.1 valid.2.2.1 valid.2.2.2.2⟩

theorem linearBracket_lower_endpoint (l u ml mu m sl su s : Int)
    (valid : LinearBracketValid l u l ml mu m sl su s) : m = ml ∧ s = sl := by
  have nonzero : u - l ≠ 0 := by
    have order := valid.1
    omega
  have mean_eq := valid.2.2.2.1
  have sigma_eq := valid.2.2.2.2
  simp only [Int.sub_self, Int.zero_mul, Int.add_zero] at mean_eq sigma_eq
  exact ⟨Int.eq_of_mul_eq_mul_left nonzero mean_eq, Int.eq_of_mul_eq_mul_left nonzero sigma_eq⟩

theorem linearBracket_upper_endpoint (l u ml mu m sl su s : Int)
    (valid : LinearBracketValid l u u ml mu m sl su s) : m = mu ∧ s = su := by
  have nonzero : u - l ≠ 0 := by
    have order := valid.1
    omega
  have mean_eq := valid.2.2.2.1
  have sigma_eq := valid.2.2.2.2
  simp only [Int.sub_self, Int.zero_mul, Int.zero_add] at mean_eq sigma_eq
  exact ⟨Int.eq_of_mul_eq_mul_left nonzero mean_eq, Int.eq_of_mul_eq_mul_left nonzero sigma_eq⟩

end Pollenomics
