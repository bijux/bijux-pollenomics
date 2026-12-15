import Pollenomics.Statistics.RadialAnchorGeometry

namespace Pollenomics.RadialFieldOrder

/-- Numerator of the conditional angular-mean formula with a represented root. -/
def numerator (sumSq delta u rootNum rootDen : Int) : Int :=
  sumSq*rootNum + delta*(rootNum-u*rootDen)

/-- The cross-product gap factors into the coordinate contrast and ratio gap. -/
theorem numerator_gap (sumSq delta u1 u2 n1 d1 n2 d2 : Int) :
    numerator sumSq delta u1 n1 d1*n2 - numerator sumSq delta u2 n2 d2*n1 =
      delta*((u2*d2)*n1 - (u1*d1)*n2) := by
  simp only [numerator]
  simp only [Int.add_mul, Int.sub_mul, Int.mul_sub]
  simp only [Int.mul_comm, Int.mul_left_comm]
  omega

/-- Equality of rational representations preserves strict cross-product order. -/
theorem compare_representations (a b c d x y p q : Int)
    (b0 : 0 < b) (d0 : 0 < d) (p0 : 0 < p) (q0 : 0 < q)
    (left : x*b = p*a) (right : y*d = q*c) (order : a*d < c*b) :
    x*q < y*p := by
  have compared := Int.mul_lt_mul_of_pos_left order (Int.mul_pos p0 q0)
  have lhs : (p*q)*(a*d) = (x*q)*(b*d) := by
    calc
      _ = (q*d)*(p*a) := by ac_rfl
      _ = (q*d)*(x*b) := by rw [left]
      _ = (x*q)*(b*d) := by ac_rfl
  have rhs : (p*q)*(c*b) = (y*p)*(b*d) := by
    calc
      _ = (p*b)*(q*c) := by ac_rfl
      _ = (p*b)*(y*d) := by rw [right]
      _ = (y*p)*(b*d) := by ac_rfl
  rw [lhs, rhs] at compared
  exact Int.lt_of_mul_lt_mul_right compared (by have h := Int.mul_pos b0 d0; omega)

/-- Positive common-denominator representations preserve non-strict bounds. -/
theorem ratio_le_represented (a b c d x y : Int)
    (d0 : 0 < d) (y0 : 0 < y)
    (bound : a*d ≤ c*b) (represented : x*d = y*c) : a*y ≤ x*b := by
  have multiplied := Int.mul_le_mul_of_nonneg_left bound (show 0 ≤ y by omega)
  have lhs : y*(a*d) = (a*y)*d := by ac_rfl
  have rhs : y*(c*b) = (x*b)*d := by
    calc
      _ = b*(y*c) := by ac_rfl
      _ = b*(x*d) := by rw [represented]
      _ = (x*b)*d := by ac_rfl
  rw [lhs, rhs] at multiplied
  by_cases h : a*y ≤ x*b
  · exact h
  · have reversed := Int.mul_lt_mul_of_pos_right (show x*b < a*y by omega) d0
    omega

/-- The first returned ratio upper bound covers any rational inside the root bracket. -/
theorem candidate_upper_covers (u1 u2 k scale lo1 hi1 lo2 hi2 un ud ln ld n d : Int)
    (accepted : RadialRootEnclosure.checkComparisonCandidate u1 u2 k scale lo1 hi1 lo2 hi2 un ud ln ld = true)
    (bounds : lo1*d ≤ n*scale ∧ n*scale < hi1*d) :
    (u1*d)*ud ≤ un*n := by
  simp only [RadialRootEnclosure.checkComparisonCandidate, RadialRootEnclosure.checkComparison, Bool.and_eq_true, decide_eq_true_eq] at accepted
  rcases accepted with ⟨⟨⟨first, second⟩, separated⟩, ud0, ld0, bind, _, _⟩
  have lower0 := RadialRootEnclosure.lower_positive u1 k scale lo1 hi1 first
  have hiDef := (RadialRootEnclosure.check_sound u1 k scale lo1 hi1 first).2.2.2.1
  have upperDen0 : 0 < RadialRootEnclosure.upperDenominator u1 lo1 hi1 := by
    unfold RadialRootEnclosure.upperDenominator
    split <;> omega
  exact ratio_le_represented _ _ _ _ un ud upperDen0 ud0 (RadialRootEnclosure.bracket_upper_bound u1 scale lo1 hi1 n d bounds) bind

/-- Positive common-denominator representations preserve reverse bounds. -/
theorem represented_le_ratio (a b c d x y : Int)
    (d0 : 0 < d) (y0 : 0 < y)
    (bound : c*b ≤ a*d) (represented : x*d = y*c) : x*b ≤ a*y := by
  have multiplied := Int.mul_le_mul_of_nonneg_left bound (show 0 ≤ y by omega)
  have lhs : y*(c*b) = (x*b)*d := by
    calc
      _ = b*(y*c) := by ac_rfl
      _ = b*(x*d) := by rw [represented]
      _ = (x*b)*d := by ac_rfl
  have rhs : y*(a*d) = (a*y)*d := by ac_rfl
  rw [lhs, rhs] at multiplied
  by_cases h : x*b ≤ a*y
  · exact h
  · have reversed := Int.mul_lt_mul_of_pos_right (show a*y < x*b by omega) d0
    omega

/-- The second returned ratio lower bound covers any rational inside its root bracket. -/
theorem candidate_lower_covers (u1 u2 k scale lo1 hi1 lo2 hi2 un ud ln ld n d : Int)
    (accepted : RadialRootEnclosure.checkComparisonCandidate u1 u2 k scale lo1 hi1 lo2 hi2 un ud ln ld = true)
    (bounds : lo2*d ≤ n*scale ∧ n*scale < hi2*d) :
    ln*n ≤ (u2*d)*ld := by
  simp only [RadialRootEnclosure.checkComparisonCandidate, RadialRootEnclosure.checkComparison, Bool.and_eq_true, decide_eq_true_eq] at accepted
  rcases accepted with ⟨⟨⟨first, second⟩, separated⟩, ud0, ld0, _, bind, _⟩
  have lower0 := RadialRootEnclosure.lower_positive u2 k scale lo2 hi2 second
  have hiDef := (RadialRootEnclosure.check_sound u2 k scale lo2 hi2 second).2.2.2.1
  have lowerDen0 : 0 < RadialRootEnclosure.lowerDenominator u2 lo2 hi2 := by
    unfold RadialRootEnclosure.lowerDenominator
    split <;> omega
  exact represented_le_ratio _ _ _ _ ln ld lowerDen0 ld0 (RadialRootEnclosure.bracket_lower_bound u2 scale lo2 hi2 n d bounds) bind

/-- A ratio upper bound yields a signed bound on the conditional field mean. -/
theorem upper_ratio_mean_bound (sumSq delta u n d upperNum upperDen : Int)
    (upper : (u*d)*upperDen ≤ upperNum*n) :
    (0 ≤ delta → numerator sumSq delta upperNum upperDen 1*n ≤ numerator sumSq delta u n d*upperDen) ∧
    (delta ≤ 0 → numerator sumSq delta u n d*upperDen ≤ numerator sumSq delta upperNum upperDen 1*n) := by
  have gap : 0 ≤ upperNum*n - (u*d)*upperDen := by omega
  have identity := numerator_gap sumSq delta u upperNum n d upperDen 1
  simp only [Int.mul_one] at identity
  constructor
  · intro d0; have product := Int.mul_nonneg d0 gap; omega
  · intro d0; have product := Int.mul_nonpos_of_nonpos_of_nonneg d0 gap; omega

/-- A ratio lower bound yields the opposite signed field-mean bound. -/
theorem lower_ratio_mean_bound (sumSq delta u n d lowerNum lowerDen : Int)
    (lower : lowerNum*n ≤ (u*d)*lowerDen) :
    (0 ≤ delta → numerator sumSq delta u n d*lowerDen ≤ numerator sumSq delta lowerNum lowerDen 1*n) ∧
    (delta ≤ 0 → numerator sumSq delta lowerNum lowerDen 1*n ≤ numerator sumSq delta u n d*lowerDen) := by
  have gap : 0 ≤ (u*d)*lowerDen - lowerNum*n := by omega
  have identity := numerator_gap sumSq delta lowerNum u lowerDen 1 n d
  simp only [Int.mul_one] at identity
  constructor
  · intro d0; have product := Int.mul_nonneg d0 gap; omega
  · intro d0; have product := Int.mul_nonpos_of_nonpos_of_nonneg d0 gap; omega

/-- Ordered ratio bounds induce separated conditional mean bounds. -/
theorem separated_mean_bounds (sumSq delta un ud ln ld : Int)
    (order : un*ld < ln*ud) :
    (0 < delta → numerator sumSq delta ln ld 1*ud < numerator sumSq delta un ud 1*ld) ∧
    (delta < 0 → numerator sumSq delta un ud 1*ld < numerator sumSq delta ln ld 1*ud) := by
  have gap : 0 < ln*ud - un*ld := by omega
  have identity := numerator_gap sumSq delta un ln ud 1 ld 1
  simp only [Int.mul_one] at identity
  constructor
  · intro d; have h := Int.mul_pos d gap; omega
  · intro d; have h := Int.mul_neg_of_neg_of_pos d gap; omega

/-- Bind returned field-bound fractions to the checked planar ratio bounds. -/
def checkMeanBounds (ax ay bx bY r1 r2 scale lo1 hi1 lo2 hi2 un ud ln ld p1 q1 p2 q2 : Int) : Bool :=
  let sumSq := RadialRootEnclosure.anchorSumSquared ax ay bx bY
  let delta := (bx*bx+bY*bY) - (ax*ax+ay*ay)
  RadialRootEnclosure.checkPlanarBounds ax ay bx bY r1 r2 scale lo1 hi1 lo2 hi2 un ud ln ld && decide
    (0 < sumSq ∧ 0 < q1 ∧ 0 < q2 ∧
     p1*(2*sumSq*ud) = q1*numerator sumSq delta un ud 1 ∧
     p2*(2*sumSq*ld) = q2*numerator sumSq delta ln ld 1)

/-- Accepted returned mean bounds are strictly separated in the contrast direction. -/
theorem checkMeanBounds_sound (ax ay bx bY r1 r2 scale lo1 hi1 lo2 hi2 un ud ln ld p1 q1 p2 q2 : Int)
    (accepted : checkMeanBounds ax ay bx bY r1 r2 scale lo1 hi1 lo2 hi2 un ud ln ld p1 q1 p2 q2 = true) :
    let delta := (bx*bx+bY*bY) - (ax*ax+ay*ay)
    (0 < delta → p2*q1 < p1*q2) ∧ (delta < 0 → p1*q2 < p2*q1) := by
  simp only [checkMeanBounds, Bool.and_eq_true, decide_eq_true_eq] at accepted
  rcases accepted with ⟨valid, s0, q10, q20, e1, e2⟩
  simp only [RadialRootEnclosure.checkPlanarBounds, Bool.and_eq_true, decide_eq_true_eq] at valid
  have outs := RadialRootEnclosure.checkComparisonCandidate_outputs _ _ _ _ _ _ _ _ _ _ _ _ valid.2
  have ud0 := outs.1
  have ld0 := outs.2.1
  have order := separated_mean_bounds (RadialRootEnclosure.anchorSumSquared ax ay bx bY) ((bx*bx+bY*bY) - (ax*ax+ay*ay)) un ud ln ld outs.2.2.2.2
  have factor : 0 < 2*RadialRootEnclosure.anchorSumSquared ax ay bx bY := Int.mul_pos (by omega) s0
  have den1 : 0 < 2*RadialRootEnclosure.anchorSumSquared ax ay bx bY*ud := Int.mul_pos factor ud0
  have den2 : 0 < 2*RadialRootEnclosure.anchorSumSquared ax ay bx bY*ld := Int.mul_pos factor ld0
  constructor
  · intro positive
    have strict := Int.mul_lt_mul_of_pos_left (order.1 positive) factor
    apply compare_representations _ _ _ _ p2 p1 q2 q1 den2 den1 q20 q10 e2 e1
    simpa only [Int.mul_assoc, Int.mul_comm, Int.mul_left_comm] using strict
  · intro negative
    have strict := Int.mul_lt_mul_of_pos_left (order.2 negative) factor
    apply compare_representations _ _ _ _ p1 p2 q1 q2 den1 den2 q10 q20 e1 e2
    simpa only [Int.mul_assoc, Int.mul_comm, Int.mul_left_comm] using strict

/-- The planar ratio endpoints enclose every represented conditional mean. -/
theorem checked_planar_mean_enclosure
    (ax ay bx bY r1 r2 scale lo1 hi1 lo2 hi2 un ud ln ld n1 d1 n2 d2 : Int)
    (accepted : RadialRootEnclosure.checkPlanarBounds ax ay bx bY r1 r2 scale lo1 hi1 lo2 hi2 un ud ln ld = true)
    (bounds1 : lo1*d1 ≤ n1*scale ∧ n1*scale < hi1*d1)
    (bounds2 : lo2*d2 ≤ n2*scale ∧ n2*scale < hi2*d2) :
    let sumSq := RadialRootEnclosure.anchorSumSquared ax ay bx bY
    let delta := (bx*bx+bY*bY) - (ax*ax+ay*ay)
    let u1 := 2*(r1*r1-RadialRootEnclosure.anchorDot ax ay bx bY)
    let u2 := 2*(r2*r2-RadialRootEnclosure.anchorDot ax ay bx bY)
    (0 ≤ delta → numerator sumSq delta un ud 1*n1 ≤ numerator sumSq delta u1 n1 d1*ud ∧
      numerator sumSq delta u2 n2 d2*ld ≤ numerator sumSq delta ln ld 1*n2) ∧
    (delta ≤ 0 → numerator sumSq delta u1 n1 d1*ud ≤ numerator sumSq delta un ud 1*n1 ∧
      numerator sumSq delta ln ld 1*n2 ≤ numerator sumSq delta u2 n2 d2*ld) := by
  simp only [RadialRootEnclosure.checkPlanarBounds, Bool.and_eq_true, decide_eq_true_eq] at accepted
  have upper := candidate_upper_covers _ _ _ _ _ _ _ _ _ _ _ _ _ _ accepted.2 bounds1
  have lower := candidate_lower_covers _ _ _ _ _ _ _ _ _ _ _ _ _ _ accepted.2 bounds2
  have first := upper_ratio_mean_bound (RadialRootEnclosure.anchorSumSquared ax ay bx bY)
    ((bx*bx+bY*bY) - (ax*ax+ay*ay)) _ _ _ un ud upper
  have second := lower_ratio_mean_bound (RadialRootEnclosure.anchorSumSquared ax ay bx bY)
    ((bx*bx+bY*bY) - (ax*ax+ay*ay)) _ _ _ ln ld lower
  exact ⟨fun h => ⟨first.1 h, second.1 h⟩, fun h => ⟨first.2 h, second.2 h⟩⟩



end Pollenomics.RadialFieldOrder
