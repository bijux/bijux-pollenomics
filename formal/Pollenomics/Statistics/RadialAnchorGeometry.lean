import Pollenomics.Statistics.RadialRootSeparation

namespace Pollenomics.RadialRootEnclosure

/-- Exact planar anchor dot product and squared sum/difference norms. -/
def anchorDot (ax ay bx bY : Int) : Int := ax*bx + ay*bY
def anchorSumSquared (ax ay bx bY : Int) : Int := (ax+bx)*(ax+bx) + (ay+bY)*(ay+bY)
def anchorDifferenceSquared (ax ay bx bY : Int) : Int := (ax-bx)*(ax-bx) + (ay-bY)*(ay-bY)

theorem square_nonnegative (value : Int) : 0 ≤ value*value := by
  by_cases sign : 0 ≤ value
  · exact Int.mul_nonneg sign sign
  · exact Int.mul_nonneg_of_nonpos_of_nonpos (by omega) (by omega)

theorem square_positive (value : Int) (nonzero : value ≠ 0) : 0 < value*value := by
  by_cases sign : 0 < value
  · exact Int.mul_pos sign sign
  · exact Int.mul_pos_of_neg_of_neg (by omega) (by omega)

/-- Distinct integer anchors have a positive squared separation. -/
theorem distinct_separation_positive (ax ay bx bY : Int)
    (distinct : ax ≠ bx ∨ ay ≠ bY) : 0 < anchorDifferenceSquared ax ay bx bY := by
  unfold anchorDifferenceSquared
  rcases distinct with x | y
  · have pos := square_positive (ax-bx) (by omega)
    have other := square_nonnegative (ay-bY)
    omega
  · have pos := square_positive (ay-bY) (by omega)
    have other := square_nonnegative (ax-bx)
    omega

/-- Non-opposite anchors have a positive squared sum. -/
theorem nonopposite_sum_positive (ax ay bx bY : Int)
    (nonopposite : ax+bx ≠ 0 ∨ ay+bY ≠ 0) : 0 < anchorSumSquared ax ay bx bY := by
  unfold anchorSumSquared
  rcases nonopposite with x | y
  · have pos := square_positive (ax+bx) x
    have other := square_nonnegative (ay+bY)
    omega
  · have pos := square_positive (ay+bY) y
    have other := square_nonnegative (ax+bx)
    omega

/-- Distinct non-opposite anchors give the positive common offset. -/
theorem anchor_offset_positive (ax ay bx bY : Int)
    (distinct : ax ≠ bx ∨ ay ≠ bY) (nonopposite : ax+bx ≠ 0 ∨ ay+bY ≠ 0) :
    0 < anchorSumSquared ax ay bx bY * anchorDifferenceSquared ax ay bx bY := by
  exact Int.mul_pos (nonopposite_sum_positive ax ay bx bY nonopposite)
    (distinct_separation_positive ax ay bx bY distinct)

/-- Check ordered planar radii and bounds with both radial parameters and the
offset computed from the supplied integer-scaled anchor coordinates. -/
def checkPlanarBounds (ax ay bx bY r1 r2 scale lo1 hi1 lo2 hi2 un ud ln ld : Int) : Bool :=
  let dot := anchorDot ax ay bx bY
  let offset := anchorSumSquared ax ay bx bY * anchorDifferenceSquared ax ay bx bY
  decide (0 ≤ r1 ∧ r1 < r2) &&
    checkComparisonCandidate (2*(r1*r1-dot)) (2*(r2*r2-dot)) offset scale
      lo1 hi1 lo2 hi2 un ud ln ld

/-- Accepted coordinate bounds order every positive rational pair inside them. -/
theorem checkPlanarBounds_sound
    (ax ay bx bY r1 r2 scale lo1 hi1 lo2 hi2 un ud ln ld n1 d1 n2 d2 : Int)
    (accepted : checkPlanarBounds ax ay bx bY r1 r2 scale lo1 hi1 lo2 hi2 un ud ln ld = true)
    (n10 : 0 < n1) (n20 : 0 < n2)
    (bounds1 : lo1*d1 ≤ n1*scale ∧ n1*scale < hi1*d1)
    (bounds2 : lo2*d2 ≤ n2*scale ∧ n2*scale < hi2*d2) :
    0 ≤ r1 ∧ r1 < r2 ∧ 0 < d1 ∧ 0 < d2 ∧
    ((2*(r1*r1-anchorDot ax ay bx bY))*d1)*n2 <
      ((2*(r2*r2-anchorDot ax ay bx bY))*d2)*n1 := by
  simp only [checkPlanarBounds, Bool.and_eq_true, decide_eq_true_eq] at accepted
  rcases accepted with ⟨⟨r0, order⟩, valid⟩
  exact ⟨r0, order, checkComparisonCandidate_bracket_order _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _
    valid n10 n20 bounds1 bounds2⟩

/-- The coordinate-derived contrast fixes the sign of the checked ratio gap. -/
theorem checkPlanarDirection
    (ax ay bx bY r1 r2 scale lo1 hi1 lo2 hi2 un ud ln ld n1 d1 n2 d2 : Int)
    (accepted : checkPlanarBounds ax ay bx bY r1 r2 scale lo1 hi1 lo2 hi2 un ud ln ld = true)
    (n10 : 0 < n1) (n20 : 0 < n2)
    (bounds1 : lo1*d1 ≤ n1*scale ∧ n1*scale < hi1*d1)
    (bounds2 : lo2*d2 ≤ n2*scale ∧ n2*scale < hi2*d2) :
    let delta := (bx*bx+bY*bY) - (ax*ax+ay*ay)
    let gap := ((2*(r2*r2-anchorDot ax ay bx bY))*d2)*n1 -
      ((2*(r1*r1-anchorDot ax ay bx bY))*d1)*n2
    (0 < delta → 0 < delta*gap) ∧ (delta < 0 → delta*gap < 0) ∧ (delta = 0 → delta*gap = 0) := by
  have compared := (checkPlanarBounds_sound ax ay bx bY r1 r2 scale lo1 hi1 lo2 hi2 un ud ln ld n1 d1 n2 d2
    accepted n10 n20 bounds1 bounds2).2.2.2.2
  have gap0 : 0 < ((2*(r2*r2-anchorDot ax ay bx bY))*d2)*n1 -
      ((2*(r1*r1-anchorDot ax ay bx bY))*d1)*n2 := by omega
  constructor
  · intro delta0
    exact Int.mul_pos delta0 gap0
  · constructor
    · intro delta0
      exact Int.mul_neg_of_neg_of_pos delta0 gap0
    · intro zero
      rw [zero]
      simp

/-- Opposite anchors have equal squared distance from the target. -/
theorem opposite_delta_zero (ax ay : Int) :
    ((-ax)*(-ax)+(-ay)*(-ay)) - (ax*ax+ay*ay) = 0 := by
  simp only [Int.neg_mul_neg, Int.sub_self]

end Pollenomics.RadialRootEnclosure
