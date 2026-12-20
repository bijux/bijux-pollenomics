import Lean

namespace Pollenomics.PairedRadius

/-- An exact finite covariance numerator in one common represented scale. -/
def varianceNumerator (n sum squareSum : Int) : Int := n * squareSum - sum * sum

/-- The cross-product numerator uses the same ordered repeat population. -/
def covarianceNumerator (n leftSum rightSum crossSum : Int) : Int :=
  n * crossSum - leftSum * rightSum

/-- The paired contrast variance uses both cross terms, not two marginals alone. -/
theorem contrast_identity (n a b aa bb ab : Int) :
    varianceNumerator n (b - a) (bb + aa - 2 * ab) =
      varianceNumerator n a aa + varianceNumerator n b bb -
        2 * covarianceNumerator n a b ab := by
  simp only [varianceNumerator, covarianceNumerator, Int.mul_add, Int.mul_sub,
    Int.sub_mul]
  have cross : b * a = a * b := Int.mul_comm _ _
  have scaled : n * (2 * ab) = 2 * (n * ab) := Int.mul_left_comm _ _ _
  omega

/-- Total shift separates paired change from each ring's selection shift. -/
theorem selection_identity (leftAll rightAll leftCommon rightCommon : Int) :
    rightAll - leftAll = (rightCommon - leftCommon) +
      (rightAll - rightCommon) - (leftAll - leftCommon) := by
  omega

end Pollenomics.PairedRadius
