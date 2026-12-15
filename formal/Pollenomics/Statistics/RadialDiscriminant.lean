import Pollenomics.Statistics.RadialAnchorGeometry

namespace Pollenomics.RadialDiscriminant

open Pollenomics.RadialRootEnclosure

/-- The radial root radicand is the cosine-integral discriminant. -/
theorem radial_discriminant (ax ay bx bY r : Int) :
    let dot := anchorDot ax ay bx bY
    let sumSq := anchorSumSquared ax ay bx bY
    let diffSq := anchorDifferenceSquared ax ay bx bY
    let normSq := ax*ax + ay*ay + bx*bx + bY*bY
    (2*(r*r-dot))*(2*(r*r-dot)) + sumSq*diffSq =
      (2*r*r+normSq)*(2*r*r+normSq) - 4*r*r*sumSq := by
  simp only [anchorDot, anchorSumSquared, anchorDifferenceSquared]
  simp only [show (2 : Int) = 1+1 by decide, show (4 : Int) = 1+1+1+1 by decide]
  simp only [Int.add_mul, Int.sub_mul, Int.mul_add, Int.mul_sub, Int.one_mul]
  simp only [Int.mul_comm, Int.mul_left_comm]
  omega

/-- Distinct planar anchors make the sum of squared distances positive. -/
theorem field_denominator_positive (ax ay bx bY x y scale : Int)
    (distinct : ax ≠ bx ∨ ay ≠ bY) (scaleNonzero : scale ≠ 0) :
    0 < (x-ax*scale)*(x-ax*scale) + (y-ay*scale)*(y-ay*scale) +
      (x-bx*scale)*(x-bx*scale) + (y-bY*scale)*(y-bY*scale) := by
  have x1 := square_nonnegative (x-ax*scale)
  have y1 := square_nonnegative (y-ay*scale)
  have x2 := square_nonnegative (x-bx*scale)
  have y2 := square_nonnegative (y-bY*scale)
  rcases distinct with distinctX | distinctY
  · by_cases first : x = ax*scale
    · have second : x-bx*scale ≠ 0 := by
        intro zero
        have difference : (ax-bx)*scale ≠ 0 := Int.mul_ne_zero (by omega) scaleNonzero
        have identity : (ax-bx)*scale = ax*scale-bx*scale := by simp only [Int.sub_mul]
        rw [identity] at difference
        exact difference (by omega)
      have pos := square_positive (x-bx*scale) second; omega
    · have pos := square_positive (x-ax*scale) (by omega); omega
  · by_cases first : y = ay*scale
    · have second : y-bY*scale ≠ 0 := by
        intro zero
        have difference : (ay-bY)*scale ≠ 0 := Int.mul_ne_zero (by omega) scaleNonzero
        have identity : (ay-bY)*scale = ay*scale-bY*scale := by simp only [Int.sub_mul]
        rw [identity] at difference
        exact difference (by omega)
      have pos := square_positive (y-bY*scale) second; omega
    · have pos := square_positive (y-ay*scale) (by omega); omega

/-- Squared distance from a represented target to an integer anchor. -/
def squaredDistance (ax ay x y scale : Int) : Int :=
  (x-ax*scale)*(x-ax*scale) + (y-ay*scale)*(y-ay*scale)

/-- Check a returned first-anchor inverse-square field fraction. -/
def checkFieldCandidate (ax ay bx bY x y scale p q : Int) : Bool := decide
  ((ax ≠ bx ∨ ay ≠ bY) ∧ scale ≠ 0 ∧ 0 < q ∧
    p*(squaredDistance ax ay x y scale+squaredDistance bx bY x y scale) =
      q*squaredDistance bx bY x y scale)

/-- Accepted field fractions have positive denominator and lie in the unit interval. -/
theorem checkFieldCandidate_sound (ax ay bx bY x y scale p q : Int)
    (accepted : checkFieldCandidate ax ay bx bY x y scale p q = true) :
    0 < q ∧ 0 ≤ p ∧ p ≤ q ∧
    0 < squaredDistance ax ay x y scale+squaredDistance bx bY x y scale := by
  simp only [checkFieldCandidate, decide_eq_true_eq] at accepted
  rcases accepted with ⟨distinct, scale0, q0, binding⟩
  have positive : 0 < squaredDistance ax ay x y scale+squaredDistance bx bY x y scale := by
    have h := field_denominator_positive ax ay bx bY x y scale distinct scale0
    simp only [squaredDistance]
    omega
  have firstNonneg : 0 ≤ squaredDistance ax ay x y scale := by
    unfold squaredDistance
    have h1 := square_nonnegative (x-ax*scale)
    have h2 := square_nonnegative (y-ay*scale)
    omega
  have secondNonneg : 0 ≤ squaredDistance bx bY x y scale := by
    unfold squaredDistance
    have h1 := square_nonnegative (x-bx*scale)
    have h2 := square_nonnegative (y-bY*scale)
    omega
  have lower : 0 ≤ p*(squaredDistance ax ay x y scale+squaredDistance bx bY x y scale) := by
    rw [binding]
    exact Int.mul_nonneg (by omega) secondNonneg
  have upper : p*(squaredDistance ax ay x y scale+squaredDistance bx bY x y scale) ≤
      q*(squaredDistance ax ay x y scale+squaredDistance bx bY x y scale) := by
    rw [binding]
    exact Int.mul_le_mul_of_nonneg_left (by omega) (by omega)
  have p0 : 0 ≤ p := by
    apply Int.le_of_mul_le_mul_right (a := squaredDistance ax ay x y scale+squaredDistance bx bY x y scale) _ positive
    simpa only [Int.zero_mul] using lower
  have pq := Int.le_of_mul_le_mul_right upper positive
  exact ⟨q0, p0, pq, positive⟩

/-- At either distinct anchor, the first-anchor numerator is an endpoint. -/
theorem field_anchor_endpoints (ax ay bx bY scale : Int) :
    squaredDistance ax ay (ax*scale) (ay*scale) scale = 0 ∧
    squaredDistance bx bY (bx*scale) (bY*scale) scale = 0 := by
  simp [squaredDistance]




end Pollenomics.RadialDiscriminant
