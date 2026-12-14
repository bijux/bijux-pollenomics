import Pollenomics.Statistics.RadialRootEnclosure

namespace Pollenomics.RadialRootEnclosure

/-- A positive-offset enclosure cannot have a zero lower endpoint. -/
theorem lower_positive (u k scale lower upper : Int)
    (accepted : check u k scale lower upper = true) : 0 < lower := by
  have valid := check_sound u k scale lower upper accepted
  rcases valid with ⟨k0, scale0, lower0, upper_def, _, upper_square⟩
  have square_nonneg : 0 ≤ u*u := by
    by_cases sign : 0 ≤ u
    · exact Int.mul_nonneg sign sign
    · exact Int.mul_nonneg_of_nonpos_of_nonpos (by omega) (by omega)
  have radicand_positive : 0 < u*u+k := by omega
  have scaled_positive := Int.mul_pos (Int.mul_pos radicand_positive scale0) scale0
  by_cases positive : 0 < lower
  · exact positive
  · have upper_one : upper = 1 := by omega
    rw [upper_one] at upper_square
    simp only [Int.one_mul] at upper_square
    omega

/-- Denominators providing upper and lower bounds for a signed ratio. -/
def upperDenominator (u lower upper : Int) : Int := if 0 ≤ u then lower else upper
def lowerDenominator (u lower upper : Int) : Int := if 0 ≤ u then upper else lower

/-- Every positive rational inside a bracket respects the signed upper ratio bound. -/
theorem bracket_upper_bound (u scale lower upper num den : Int)
    (bounds : lower*den ≤ num*scale ∧ num*scale < upper*den) :
    (u*den)*upperDenominator u lower upper ≤ (u*scale)*num := by
  by_cases sign : 0 ≤ u
  · simp only [upperDenominator, if_pos sign]
    calc
      (u*den)*lower = u*(lower*den) := by ac_rfl
      _ ≤ u*(num*scale) := Int.mul_le_mul_of_nonneg_left bounds.1 sign
      _ = (u*scale)*num := by ac_rfl
  · simp only [upperDenominator, if_neg sign]
    have factor := Int.mul_le_mul_of_nonpos_left (show u ≤ 0 by omega) (show num*scale ≤ upper*den by omega)
    calc
      (u*den)*upper = u*(upper*den) := by ac_rfl
      _ ≤ u*(num*scale) := factor
      _ = (u*scale)*num := by ac_rfl

/-- Every positive rational inside a bracket respects the signed lower ratio bound. -/
theorem bracket_lower_bound (u scale lower upper num den : Int)
    (bounds : lower*den ≤ num*scale ∧ num*scale < upper*den) :
    (u*scale)*num ≤ (u*den)*lowerDenominator u lower upper := by
  by_cases sign : 0 ≤ u
  · simp only [lowerDenominator, if_pos sign]
    have factor := Int.mul_le_mul_of_nonneg_left (show num*scale ≤ upper*den by omega) sign
    calc
      (u*scale)*num = u*(num*scale) := by ac_rfl
      _ ≤ u*(upper*den) := factor
      _ = (u*den)*upper := by ac_rfl
  · simp only [lowerDenominator, if_neg sign]
    have factor := Int.mul_le_mul_of_nonpos_left (show u ≤ 0 by omega) bounds.1
    calc
      (u*scale)*num = u*(num*scale) := by ac_rfl
      _ ≤ u*(lower*den) := factor
      _ = (u*den)*lower := by ac_rfl

/-- Every represented rational root respects the signed upper ratio bound. -/
theorem upper_ratio_bound (u k scale lower upper num den : Int)
    (accepted : check u k scale lower upper = true) (num0 : 0 ≤ num) (den0 : 0 < den)
    (root_square : num*num = (u*u+k)*(den*den)) :
    (u*den)*upperDenominator u lower upper ≤ (u*scale)*num := by
  exact bracket_upper_bound u scale lower upper num den
    (rational_root_in_bracket u k scale lower upper num den accepted num0 den0 root_square)

/-- Every represented rational root respects the signed lower ratio bound. -/
theorem lower_ratio_bound (u k scale lower upper num den : Int)
    (accepted : check u k scale lower upper = true) (num0 : 0 ≤ num) (den0 : 0 < den)
    (root_square : num*num = (u*u+k)*(den*den)) :
    (u*scale)*num ≤ (u*den)*lowerDenominator u lower upper := by
  exact bracket_lower_bound u scale lower upper num den
    (rational_root_in_bracket u k scale lower upper num den accepted num0 den0 root_square)

/-- Cross-product comparison is transitive across positive denominators. -/
theorem ratio_le_lt_trans (a b c d e f : Int) (b0 : 0 < b) (d0 : 0 < d) (f0 : 0 < f)
    (left : a*d ≤ c*b) (right : c*f < e*d) : a*f < e*b := by
  have first := Int.mul_le_mul_of_nonneg_left left (show 0 ≤ f by omega)
  have second := Int.mul_lt_mul_of_pos_left right b0
  have lhs : f*(a*d) = (a*f)*d := by ac_rfl
  have mid1 : f*(c*b) = (c*f)*b := by ac_rfl
  have mid2 : b*(c*f) = (c*f)*b := by ac_rfl
  have rhs : b*(e*d) = (e*b)*d := by ac_rfl
  rw [lhs, mid1] at first
  rw [mid2, rhs] at second
  have compared : (a*f)*d < (e*b)*d := by omega
  exact Int.lt_of_mul_lt_mul_right compared (by omega)

/-- Strict comparison remains strict through a non-strict upper bound. -/
theorem ratio_lt_le_trans (a b c d e f : Int) (b0 : 0 < b) (d0 : 0 < d) (f0 : 0 < f)
    (left : a*d < c*b) (right : c*f ≤ e*d) : a*f < e*b := by
  have first := Int.mul_lt_mul_of_pos_left left f0
  have second := Int.mul_le_mul_of_nonneg_left right (show 0 ≤ b by omega)
  have lhs : f*(a*d) = (a*f)*d := by ac_rfl
  have mid1 : f*(c*b) = (c*f)*b := by ac_rfl
  have mid2 : b*(c*f) = (c*f)*b := by ac_rfl
  have rhs : b*(e*d) = (e*b)*d := by ac_rfl
  rw [lhs, mid1] at first
  rw [mid2, rhs] at second
  have compared : (a*f)*d < (e*b)*d := by omega
  exact Int.lt_of_mul_lt_mul_right compared (by omega)

/-- Separated checked intervals order bracketed integer representations with positive numerators. -/
theorem separated_bracket_order (u1 u2 k scale lo1 hi1 lo2 hi2 n1 d1 n2 d2 : Int)
    (first : check u1 k scale lo1 hi1 = true) (second : check u2 k scale lo2 hi2 = true)
    (n10 : 0 < n1) (n20 : 0 < n2)
    (bounds1 : lo1*d1 ≤ n1*scale ∧ n1*scale < hi1*d1)
    (bounds2 : lo2*d2 ≤ n2*scale ∧ n2*scale < hi2*d2)
    (separated : u1*lowerDenominator u2 lo2 hi2 < u2*upperDenominator u1 lo1 hi1) :
    (u1*d1)*n2 < (u2*d2)*n1 := by
  have scale0 := (check_sound u1 k scale lo1 hi1 first).2.1
  have lo10 := lower_positive u1 k scale lo1 hi1 first
  have lo20 := lower_positive u2 k scale lo2 hi2 second
  have hi1def := (check_sound u1 k scale lo1 hi1 first).2.2.2.1
  have hi2def := (check_sound u2 k scale lo2 hi2 second).2.2.2.1
  have upper0 : 0 < upperDenominator u1 lo1 hi1 := by
    by_cases sign : 0 ≤ u1 <;> simp only [upperDenominator, sign, if_true, if_false] <;> omega
  have lower0 : 0 < lowerDenominator u2 lo2 hi2 := by
    by_cases sign : 0 ≤ u2 <;> simp only [lowerDenominator, sign, if_true, if_false] <;> omega
  have upper := bracket_upper_bound u1 scale lo1 hi1 n1 d1 bounds1
  have lower := bracket_lower_bound u2 scale lo2 hi2 n2 d2 bounds2
  have separated_scaled := Int.mul_lt_mul_of_pos_left separated scale0
  have sep : (u1*scale)*lowerDenominator u2 lo2 hi2 <
      (u2*scale)*upperDenominator u1 lo1 hi1 := by
    calc
      _ = scale*(u1*lowerDenominator u2 lo2 hi2) := by ac_rfl
      _ < scale*(u2*upperDenominator u1 lo1 hi1) := separated_scaled
      _ = (u2*scale)*upperDenominator u1 lo1 hi1 := by ac_rfl
  have middle := ratio_le_lt_trans (u1*d1) n1 (u1*scale) (upperDenominator u1 lo1 hi1)
    (u2*scale) (lowerDenominator u2 lo2 hi2) n10 upper0 lower0 upper sep
  exact ratio_lt_le_trans (u1*d1) n1 (u2*scale) (lowerDenominator u2 lo2 hi2)
    (u2*d2) n2 n10 lower0 n20 middle lower

/-- Separated interval bounds order every pair of represented positive rational roots. -/
theorem separated_ratio_order (u1 u2 k scale lo1 hi1 lo2 hi2 n1 d1 n2 d2 : Int)
    (first : check u1 k scale lo1 hi1 = true) (second : check u2 k scale lo2 hi2 = true)
    (n10 : 0 < n1) (d10 : 0 < d1) (n20 : 0 < n2) (d20 : 0 < d2)
    (root1 : n1*n1 = (u1*u1+k)*(d1*d1))
    (root2 : n2*n2 = (u2*u2+k)*(d2*d2))
    (separated : u1*lowerDenominator u2 lo2 hi2 < u2*upperDenominator u1 lo1 hi1) :
    (u1*d1)*n2 < (u2*d2)*n1 := by
  exact separated_bracket_order u1 u2 k scale lo1 hi1 lo2 hi2 n1 d1 n2 d2 first second n10 n20
    (rational_root_in_bracket u1 k scale lo1 hi1 n1 d1 first (by omega) d10 root1)
    (rational_root_in_bracket u2 k scale lo2 hi2 n2 d2 second (by omega) d20 root2) separated

/-- Verify two same-scale brackets and strict separation of their ratio bounds. -/
def checkComparison (u1 u2 k scale lo1 hi1 lo2 hi2 : Int) : Bool :=
  check u1 k scale lo1 hi1 && check u2 k scale lo2 hi2 && decide
    (u1*lowerDenominator u2 lo2 hi2 < u2*upperDenominator u1 lo1 hi1)

/-- Accepted separated brackets order every represented positive rational root pair. -/
theorem checkComparison_sound (u1 u2 k scale lo1 hi1 lo2 hi2 n1 d1 n2 d2 : Int)
    (accepted : checkComparison u1 u2 k scale lo1 hi1 lo2 hi2 = true)
    (n10 : 0 < n1) (d10 : 0 < d1) (n20 : 0 < n2) (d20 : 0 < d2)
    (root1 : n1*n1 = (u1*u1+k)*(d1*d1))
    (root2 : n2*n2 = (u2*u2+k)*(d2*d2)) :
    (u1*d1)*n2 < (u2*d2)*n1 := by
  simp only [checkComparison, Bool.and_eq_true, decide_eq_true_eq] at accepted
  rcases accepted with ⟨⟨first, second⟩, separated⟩
  exact separated_ratio_order u1 u2 k scale lo1 hi1 lo2 hi2 n1 d1 n2 d2
    first second n10 d10 n20 d20 root1 root2 separated

/-- Bind the returned upper and lower rational bounds to the checked brackets. -/
def checkComparisonCandidate (u1 u2 k scale lo1 hi1 lo2 hi2 un ud ln ld : Int) : Bool :=
  checkComparison u1 u2 k scale lo1 hi1 lo2 hi2 && decide
    (0 < ud ∧ 0 < ld ∧
      un*upperDenominator u1 lo1 hi1 = ud*(u1*scale) ∧
      ln*lowerDenominator u2 lo2 hi2 = ld*(u2*scale) ∧ un*ld < ln*ud)

/-- The returned bounds are separated, and every represented positive root pair is ordered. -/
theorem checkComparisonCandidate_sound
    (u1 u2 k scale lo1 hi1 lo2 hi2 un ud ln ld n1 d1 n2 d2 : Int)
    (accepted : checkComparisonCandidate u1 u2 k scale lo1 hi1 lo2 hi2 un ud ln ld = true)
    (n10 : 0 < n1) (d10 : 0 < d1) (n20 : 0 < n2) (d20 : 0 < d2)
    (root1 : n1*n1 = (u1*u1+k)*(d1*d1))
    (root2 : n2*n2 = (u2*u2+k)*(d2*d2)) :
    un*ld < ln*ud ∧ (u1*d1)*n2 < (u2*d2)*n1 := by
  simp only [checkComparisonCandidate, Bool.and_eq_true, decide_eq_true_eq] at accepted
  rcases accepted with ⟨valid, _, _, _, _, output_order⟩
  exact ⟨output_order, checkComparison_sound u1 u2 k scale lo1 hi1 lo2 hi2 n1 d1 n2 d2
    valid n10 d10 n20 d20 root1 root2⟩

/-- Accepted output fractions equal the interval endpoints and are separated. -/
theorem checkComparisonCandidate_outputs (u1 u2 k scale lo1 hi1 lo2 hi2 un ud ln ld : Int)
    (accepted : checkComparisonCandidate u1 u2 k scale lo1 hi1 lo2 hi2 un ud ln ld = true) :
    0 < ud ∧ 0 < ld ∧
    un*upperDenominator u1 lo1 hi1 = ud*(u1*scale) ∧
    ln*lowerDenominator u2 lo2 hi2 = ld*(u2*scale) ∧ un*ld < ln*ud := by
  simp only [checkComparisonCandidate, Bool.and_eq_true, decide_eq_true_eq] at accepted
  exact accepted.2

/-- Accepted separated bounds order every positive rational pair inside the brackets. -/
theorem checkComparisonCandidate_bracket_order
    (u1 u2 k scale lo1 hi1 lo2 hi2 un ud ln ld n1 d1 n2 d2 : Int)
    (accepted : checkComparisonCandidate u1 u2 k scale lo1 hi1 lo2 hi2 un ud ln ld = true)
    (n10 : 0 < n1) (n20 : 0 < n2)
    (bounds1 : lo1*d1 ≤ n1*scale ∧ n1*scale < hi1*d1)
    (bounds2 : lo2*d2 ≤ n2*scale ∧ n2*scale < hi2*d2) :
    0 < d1 ∧ 0 < d2 ∧ (u1*d1)*n2 < (u2*d2)*n1 := by
  simp only [checkComparisonCandidate, checkComparison, Bool.and_eq_true, decide_eq_true_eq] at accepted
  rcases accepted with ⟨⟨⟨first, second⟩, separated⟩, _, _, _, _, _⟩
  have scale0 := (check_sound u1 k scale lo1 hi1 first).2.1
  have hi1def := (check_sound u1 k scale lo1 hi1 first).2.2.2.1
  have hi2def := (check_sound u2 k scale lo2 hi2 second).2.2.2.1
  have hi10 : 0 < hi1 := by have h := lower_positive u1 k scale lo1 hi1 first; omega
  have hi20 : 0 < hi2 := by have h := lower_positive u2 k scale lo2 hi2 second; omega
  have d10 : 0 < d1 := by
    by_cases positive : 0 < d1
    · exact positive
    · have product := Int.mul_nonpos_of_nonneg_of_nonpos (show 0 ≤ hi1 by omega) (show d1 ≤ 0 by omega)
      have left := Int.mul_pos n10 scale0
      omega
  have d20 : 0 < d2 := by
    by_cases positive : 0 < d2
    · exact positive
    · have product := Int.mul_nonpos_of_nonneg_of_nonpos (show 0 ≤ hi2 by omega) (show d2 ≤ 0 by omega)
      have left := Int.mul_pos n20 scale0
      omega
  exact ⟨d10, d20, separated_bracket_order u1 u2 k scale lo1 hi1 lo2 hi2 n1 d1 n2 d2
    first second n10 n20 bounds1 bounds2 separated⟩

end Pollenomics.RadialRootEnclosure
